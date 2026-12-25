#!/usr/bin/env python3
"""Check whether the Pillow ImageMath advisory has a published patched release."""
from __future__ import annotations

import json
import os
import sys
from urllib.request import Request, urlopen

ADVISORY_URL = "https://api.github.com/advisories/GHSA-rr9w-vmjp-9cg9"
PYPI_URL = "https://pypi.org/pypi/Pillow/json"


def _get_json(url: str) -> dict:
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "SPHEREx-Pillow-Advisory-Watcher/1.0",
    })
    with urlopen(request, timeout=20) as response:
        value = json.loads(response.read(4 * 1024 * 1024).decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object from {url}")
    return value


def evaluate(advisory: dict, pypi: dict) -> dict:
    vulnerabilities = advisory.get("vulnerabilities") or []
    patched = sorted({
        item.get("first_patched_version", {}).get("identifier")
        for item in vulnerabilities
        if isinstance(item, dict) and isinstance(item.get("first_patched_version"), dict)
        and item["first_patched_version"].get("identifier")
    })
    releases = pypi.get("releases") or {}
    available = [
        version for version in patched
        if version in releases and any(
            isinstance(file, dict) and not file.get("yanked", False)
            for file in releases[version]
        )
    ]
    if available:
        version = available[0]
        return {
            "status": "PATCHED_RELEASE_AVAILABLE",
            "patched_version": version,
            "pypi_version": pypi.get("info", {}).get("version"),
            "message": "The official advisory marks a release as patched and that version is published on PyPI.",
        }
    return {
        "status": "WAITING_FOR_CONFIRMED_PATCHED_RELEASE",
        "patched_version": "",
        "pypi_version": pypi.get("info", {}).get("version"),
        "advisory_patched_versions": patched,
        "message": "Do not upgrade or remove the VEX until the advisory lists a patched version and PyPI publishes it.",
    }


def main() -> int:
    try:
        result = evaluate(_get_json(ADVISORY_URL), _get_json(PYPI_URL))
    except Exception as exc:
        print(json.dumps({"status": "CHECK_FAILED", "error": f"{type(exc).__name__}: {exc}"}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as stream:
            for key in ("status", "patched_version", "pypi_version"):
                stream.write(f"{key}={result.get(key, '')}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
