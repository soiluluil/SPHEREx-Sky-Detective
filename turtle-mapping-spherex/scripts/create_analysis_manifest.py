#!/usr/bin/env python3
"""Create a provenance manifest for a completed scientific analysis run."""
from __future__ import annotations
import argparse
import hashlib
import importlib.metadata
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def git_commit() -> str | None:
    if os.getenv('GITHUB_SHA'):
        return os.environ['GITHUB_SHA']
    try:
        return subprocess.run(['git', 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None

def file_record(value: str) -> dict:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    return {'path': str(path), 'size_bytes': path.stat().st_size, 'sha256': digest(path)}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parameters', type=Path, required=True, help='JSON file containing the exact analysis parameters')
    parser.add_argument('--input', action='append', required=True, help='Input file; repeat for each source product')
    parser.add_argument('--output-file', action='append', required=True, help='Produced file; repeat for each output')
    parser.add_argument('--observation-id', action='append', default=[], help='Archive observation/product identifier')
    parser.add_argument('--output', type=Path, default=Path('artifacts/analysis-run-manifest.json'))
    args = parser.parse_args()
    parameters_path = args.parameters.expanduser().resolve()
    parameters = json.loads(parameters_path.read_text(encoding='utf-8'))
    packages = {}
    for package in ('astropy', 'numpy', 'scipy', 'Pillow'):
        try:
            packages[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            packages[package] = None
    manifest = {
        'schema_version': 1,
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'application': 'Turtle Mapping / SPHEREx Sky Detective',
        'git_commit': git_commit(),
        'observation_ids': args.observation_id,
        'parameters': parameters,
        'parameters_file': file_record(str(parameters_path)),
        'inputs': [file_record(item) for item in args.input],
        'outputs': [file_record(item) for item in args.output_file],
        'software_versions': packages,
        'reproducibility_note': 'A manifest records provenance; it does not guarantee bitwise-identical output across platforms or validate scientific correctness.',
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f'Manifest written to: {args.output}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())