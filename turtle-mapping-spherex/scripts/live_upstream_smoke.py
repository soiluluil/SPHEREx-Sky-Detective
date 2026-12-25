#!/usr/bin/env python3
"""Live, read-only smoke checks for public astronomy catalog services.

This is an availability/contract check, not a scientific validation.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from app.catalogs import query_catalog, resolve_object

RA, DEC, RADIUS = 10.6847083, 41.26875, 0.15  # M31 field


async def measured(label, operation):
    started = time.monotonic()
    try:
        result = await operation()
        detail = {"status": "pass", "latency_seconds": round(time.monotonic() - started, 3)}
        if isinstance(result, dict):
            if "rows" in result:
                detail["rows_returned"] = result["count"]
                detail["catalog"] = result.get("catalog")
            else:
                detail["resolved_name"] = result.get("name")
                detail["ra_deg"] = result.get("ra")
                detail["dec_deg"] = result.get("dec")
        return label, detail
    except Exception as exc:  # upstream outages are recorded, never disguised as passes
        return label, {
            "status": "unavailable",
            "latency_seconds": round(time.monotonic() - started, 3),
            "error_type": type(exc).__name__,
            "message": str(exc)[:300],
        }


async def main():
    checks = await asyncio.gather(
        measured("gaia_dr3", lambda: query_catalog("gaia", RA, DEC, RADIUS, epoch="2025-05-01T00:00:00")),
        measured("allwise", lambda: query_catalog("wise", RA, DEC, RADIUS)),
        measured("simbad", lambda: query_catalog("simbad", RA, DEC, RADIUS)),
        measured("cds_sesame", lambda: resolve_object("M31")),
    )
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target": {"name": "M31", "ra_deg": RA, "dec_deg": DEC, "radius_deg": RADIUS},
        "purpose": "Live upstream availability and response-contract smoke test only; not scientific validation.",
        "checks": dict(checks),
    }
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/upstream-smoke.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, item in checks:
        print(f"{name}: {item['status']} ({item['latency_seconds']}s)")
        if item["status"] != "pass":
            print(f"  {item.get('error_type')}: {item.get('message')}")
    passed = sum(item["status"] == "pass" for _, item in checks)
    print(f"Live upstream checks: {passed}/{len(checks)} passed. Full report: {output}")
    # Preserve an auditable report even when a public provider is temporarily unavailable.
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
