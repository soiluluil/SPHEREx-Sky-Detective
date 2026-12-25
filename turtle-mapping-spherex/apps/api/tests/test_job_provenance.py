from __future__ import annotations

import hashlib

from app.jobs import _analysis_manifest


def test_interactive_job_manifest_captures_input_output_hashes(tmp_path):
    output = tmp_path / "derived.fits"
    output.write_bytes(b"derived-product")
    source = b"source-fits"
    metadata = {"observation_id": "obs-123", "archive_id": "archive-123", "detector": "D2", "release": "dr1"}
    manifest = _analysis_manifest("a" * 32, "difference", [(source, metadata)], {"threshold": 5}, [("derived_fits", output)])

    assert manifest["operation"] == "difference"
    assert manifest["parameters"] == {"threshold": 5}
    assert manifest["inputs"][0]["observation_id"] == "obs-123"
    assert manifest["inputs"][0]["sha256"] == hashlib.sha256(source).hexdigest()
    assert manifest["outputs"][0]["sha256"] == hashlib.sha256(b"derived-product").hexdigest()
    assert manifest["outputs"][0]["size_bytes"] == len(b"derived-product")
    assert "calibration accuracy" in " ".join(manifest["limitations"])


def test_manifest_handles_missing_git_commit(tmp_path, monkeypatch):
    output = tmp_path / "report.pdf"
    output.write_bytes(b"report")
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setattr("app.jobs.subprocess.run", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("git unavailable")))
    manifest = _analysis_manifest("b" * 32, "detect", [], {}, [("report", output)])
    assert manifest["git_commit"] is None
    assert manifest["inputs"] == []
    assert manifest["outputs"][0]["name"] == "report"