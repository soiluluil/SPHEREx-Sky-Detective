from __future__ import annotations
import importlib.util
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[3] / 'scripts' / 'backup.py'
SPEC = importlib.util.spec_from_file_location('backup_script', SCRIPT)
BACKUP = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(BACKUP)

def test_age_encryption_removes_plaintext_only_after_output_exists(tmp_path, monkeypatch):
    archive = tmp_path / 'backup.tar.gz'
    archive.write_bytes(b'plain-backup')
    monkeypatch.setattr(BACKUP.shutil, 'which', lambda _: '/usr/bin/age')
    def fake_run(command, check):
        Path(command[command.index('--output') + 1]).write_bytes(b'encrypted-backup')
    monkeypatch.setattr(BACKUP.subprocess, 'run', fake_run)
    encrypted = BACKUP._encrypt_with_age(archive, 'age1example')
    assert encrypted.name == 'backup.tar.gz.age'
    assert encrypted.read_bytes() == b'encrypted-backup'
    assert not archive.exists()

def test_age_encryption_keeps_plaintext_if_encryption_fails(tmp_path, monkeypatch):
    archive = tmp_path / 'backup.tar.gz'
    archive.write_bytes(b'plain-backup')
    monkeypatch.setattr(BACKUP.shutil, 'which', lambda _: '/usr/bin/age')
    def fail_run(command, check):
        raise RuntimeError('encryption failed')
    monkeypatch.setattr(BACKUP.subprocess, 'run', fail_run)
    with pytest.raises(RuntimeError, match='encryption failed'):
        BACKUP._encrypt_with_age(archive, 'age1example')
    assert archive.exists()
    assert not (tmp_path / 'backup.tar.gz.age').exists()

def test_age_encryption_requires_installed_cli(tmp_path, monkeypatch):
    archive = tmp_path / 'backup.tar.gz'
    archive.write_bytes(b'plain-backup')
    monkeypatch.setattr(BACKUP.shutil, 'which', lambda _: None)
    with pytest.raises(RuntimeError, match='age CLI is required'):
        BACKUP._encrypt_with_age(archive, 'age1example')
    assert archive.exists()