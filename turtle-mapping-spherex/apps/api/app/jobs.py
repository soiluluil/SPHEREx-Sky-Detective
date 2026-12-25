"""Persistent job ledger and product/report writers."""
from __future__ import annotations

import json
import os
import hashlib
import importlib.metadata
import platform
import subprocess
import sqlite3
import uuid
import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from .science import CACHE_DIR
from .db import connect as connect_database

DATA_DIR = Path(os.getenv("TURTLE_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
JOB_DB = DATA_DIR / "jobs.sqlite3"
INPUT_DIR = DATA_DIR / "job-inputs"
INPUT_DIR.mkdir(parents=True, exist_ok=True)


def _connect():
    db=connect_database(JOB_DB)
    db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,kind TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,result TEXT,error TEXT)")
    return db


def create_job(kind: str, sources: list[dict[str, Any]], params: dict[str, Any]):
    job_id=uuid.uuid4().hex
    paths=[]
    try:
        for i,source in enumerate(sources):
            path=INPUT_DIR/f"{job_id}-{i}.fits"; path.write_bytes(source["bytes"]); paths.append(str(path))
        db=_connect(); now=datetime.now(timezone.utc).isoformat()
        db.execute("INSERT INTO jobs(id,kind,status,created_at,updated_at,result,error) VALUES(?,?,?,?,?,?,?)",(job_id,kind,"queued",now,now,json.dumps({"paths":paths,"metadata":[x["metadata"] for x in sources],"params":params}),None)); db.commit(); db.close()
    except Exception:
        for path in paths:Path(path).unlink(missing_ok=True)
        raise
    return job_id


def get_job(job_id: str):
    db=_connect(); row=db.execute("SELECT * FROM jobs WHERE id=?",(job_id,)).fetchone(); db.close()
    if not row: return None
    return {"job_id":row["id"],"kind":row["kind"],"status":row["status"],"created_at":row["created_at"],"updated_at":row["updated_at"],"result":json.loads(row["result"]) if row["status"]=="complete" and row["result"] else None,"error":row["error"]}


def _pdf_report(kind: str, result: dict[str, Any], params: dict[str, Any]):
    filename=f"{uuid.uuid4().hex}.pdf"; path=CACHE_DIR/filename
    doc=canvas.Canvas(str(path),pagesize=letter); width,height=letter
    doc.setTitle(f"Turtle Mapping {kind.title()} Report")
    doc.setFont("Helvetica-Bold",18); doc.drawString(48,height-56,"Turtle Mapping · Scientific Review")
    doc.setFont("Helvetica",11); y=height-88
    lines=[f"Product: {kind}",f"Generated UTC: {datetime.now(timezone.utc).isoformat()}","", "Processing parameters:"]
    lines.extend(f"  {key}: {value}" for key,value in params.items())
    lines.extend(["", "Result summary:"])
    for key,value in result.items():
        if key in {"fits_bytes","report_url"}: continue
        value_text=json.dumps(value,ensure_ascii=True) if isinstance(value,(dict,list)) else str(value)
        lines.append(f"  {key}: {value_text[:220]}")
    lines.extend(["", "Scientific limitations:","Exploratory derived products require review of raw FITS, calibration, WCS registration, quality flags, and instrument-specific PSF before publication.","This report is not a scientific discovery claim. Verify source archive links and processing assumptions."])
    doc.setFont("Helvetica",9)
    for line in lines:
        if y<50: doc.showPage(); doc.setFont("Helvetica",9); y=height-50
        doc.drawString(48,y,line[:115]); y-=14
    doc.save(); return f"/api/v1/reports/{filename}"


def _analysis_manifest(job_id, kind, frames, params, outputs):
    """Build immutable provenance metadata for a completed interactive job."""
    def digest(data):
        return hashlib.sha256(data).hexdigest()
    try:
        commit = os.getenv("GITHUB_SHA") or subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True, cwd=Path(__file__).resolve().parents[3]).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    versions = {}
    for package in ("astropy", "numpy", "scipy", "Pillow"):
        try: versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: versions[package] = None
    return {
        "schema_version": 1, "job_id": job_id, "operation": kind,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": commit, "runtime": {"python": platform.python_version(), "platform": platform.platform()},
        "parameters": params,
        "inputs": [{"observation_id": meta.get("observation_id"), "archive_id": meta.get("archive_id"), "source_url": meta.get("source_url"), "release": meta.get("release"), "detector": meta.get("detector"), "observation_time_start": meta.get("observation_time_start"), "size_bytes": len(data), "sha256": digest(data)} for data, meta in frames],
        "outputs": [{"name": name, "size_bytes": path.stat().st_size, "sha256": digest(path.read_bytes())} for name, path in outputs if path.is_file()],
        "software_versions": versions,
        "limitations": ["Provenance does not establish calibration accuracy or scientific validity.", "Bitwise-identical output is not guaranteed across platforms or dependency builds."],
    }

def run_job(job_id: str):
    from .advanced_science import difference, stack, spectrum, detect_sources, tracklets
    db=_connect(); row=db.execute("SELECT * FROM jobs WHERE id=?",(job_id,)).fetchone()
    if not row: db.close(); return
    payload=json.loads(row["result"]); db.execute("UPDATE jobs SET status='running',updated_at=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),job_id)); db.commit(); db.close()
    paths=payload["paths"]; metadata=payload["metadata"]; params=payload["params"]
    try:
        frames=[(Path(p).read_bytes(),m) for p,m in zip(paths,metadata)]
        if row["kind"]=="difference": result=difference(frames[0][0],frames[1][0],metadata[0],metadata[1])
        elif row["kind"]=="stack": result=stack(frames)
        elif row["kind"]=="spectrum": result=spectrum(frames,float(params["ra"]),float(params["dec"]),float(params.get("aperture_px",3)))
        elif row["kind"]=="detect": result=detect_sources(frames[0][0],metadata[0],float(params.get("threshold_sigma",5)))
        elif row["kind"]=="tracklets": result=tracklets([detect_sources(data,meta,float(params.get("threshold_sigma",5))) for data,meta in frames],float(params.get("match_arcsec",30)))
        else: raise ValueError("Unknown processing job.")
        fits_bytes=result.pop("fits_bytes",None)
        output_files=[]
        if fits_bytes:
            product_name=f"{uuid.uuid4().hex}.fits"; product_path=CACHE_DIR/product_name
            product_path.write_bytes(fits_bytes); result["fits_url"]=f"/api/v1/products/{product_name}"
            output_files.append(("derived_fits",product_path))
        if row["kind"]=="spectrum" and result.get("points"):
            csv_name=f"{uuid.uuid4().hex}.csv"; csv_path=CACHE_DIR/csv_name
            with csv_path.open("w",newline="",encoding="utf-8") as stream:
                writer=csv.DictWriter(stream,fieldnames=list(result["points"][0]));writer.writeheader();writer.writerows(result["points"])
            result["csv_url"]=f"/api/v1/exports/{csv_name}"
            output_files.append(("spectrum_csv",csv_path))
        report_url=_pdf_report(row["kind"],result,params)
        result["report_url"]=report_url
        output_files.append(("scientific_report_pdf",CACHE_DIR/Path(report_url).name))
        manifest=_analysis_manifest(job_id,row["kind"],frames,params,output_files)
        manifest_name=f"{job_id}.json"
        (CACHE_DIR/manifest_name).write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\\n",encoding="utf-8")
        result["manifest_url"]=f"/api/v1/manifests/{manifest_name}"
        result["manifest_summary"]={"input_count":len(manifest["inputs"]),"output_count":len(manifest["outputs"]),"git_commit":manifest["git_commit"]}
        result["source_observations"]=[{k:m.get(k) for k in ("observation_id","archive_id","source_url","observation_time_start","detector","release","wavelength_min_um","wavelength_max_um")} for m in metadata]
        db=_connect(); db.execute("UPDATE jobs SET status='complete',updated_at=?,result=?,error=NULL WHERE id=?",(datetime.now(timezone.utc).isoformat(),json.dumps(result),job_id)); db.commit(); db.close()
    except Exception as exc:
        db=_connect(); db.execute("UPDATE jobs SET status='failed',updated_at=?,error=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),str(exc)[:500],job_id)); db.commit(); db.close()
    finally:
        for path in paths:
            try: Path(path).unlink(missing_ok=True)
            except OSError: pass
