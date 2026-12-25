from __future__ import annotations
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / 'scripts' / 'create_analysis_manifest.py'
SPEC = importlib.util.spec_from_file_location('create_analysis_manifest', SCRIPT)
MANIFEST = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MANIFEST)

def test_file_record_contains_stable_integrity_metadata(tmp_path):
    source = tmp_path / 'source.fits'
    source.write_bytes(b'fixture-fits-bytes')
    record = MANIFEST.file_record(str(source))
    assert record['size_bytes'] == len(b'fixture-fits-bytes')
    assert len(record['sha256']) == 64
    assert record['path'] == str(source.resolve())