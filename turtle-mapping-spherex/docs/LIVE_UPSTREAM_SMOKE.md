# Live upstream smoke checks

Run locally from the repository root:

```bash
python -m pip install -e turtle-mapping-spherex/apps/api
python turtle-mapping-spherex/scripts/live_upstream_smoke.py
```

The scheduled/manual GitHub Actions workflow checks Gaia DR3 TAP, NASA/IPAC IRSA AllWISE TAP, SIMBAD TAP, and CDS Sesame using a small read-only M31 cone/name-resolution request. It writes a JSON artifact with status, latency, result count, and bounded error details.

A provider outage is recorded as `unavailable`; the workflow deliberately preserves the report rather than treating a transient third-party outage as an application-code failure. A passing check proves only that the public endpoint responded and the adapter parsed its response at that time. It does not validate catalog completeness, astrometric accuracy, photometry, or science correctness.

The app's IRSA SPHEREx SIA product retrieval remains covered by the separate live SPHEREx validation workflow.
