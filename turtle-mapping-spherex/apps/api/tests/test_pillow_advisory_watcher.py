from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from check_pillow_advisory import evaluate


def test_watcher_waits_until_advisory_and_pypi_agree():
    advisory = {
        "vulnerabilities": [{
            "first_patched_version": None,
        }]
    }
    pypi = {"info": {"version": "13.0.0"}, "releases": {"13.0.0": [{}]}}
    result = evaluate(advisory, pypi)
    assert result["status"] == "WAITING_FOR_CONFIRMED_PATCHED_RELEASE"
    assert result["patched_version"] == ""


def test_watcher_only_notifies_for_advisory_confirmed_pypi_release():
    advisory = {
        "vulnerabilities": [{
            "first_patched_version": {"identifier": "13.1.0"},
        }]
    }
    pypi = {
        "info": {"version": "13.1.0"},
        "releases": {"13.0.0": [{}], "13.1.0": [{}]},
    }
    result = evaluate(advisory, pypi)
    assert result["status"] == "PATCHED_RELEASE_AVAILABLE"
    assert result["patched_version"] == "13.1.0"


def test_watcher_does_not_assume_pypi_release_is_patched_without_advisory():
    advisory = {"vulnerabilities": [{"first_patched_version": None}]}
    pypi = {"info": {"version": "13.1.0"}, "releases": {"13.1.0": [{}]}}
    result = evaluate(advisory, pypi)
    assert result["status"] == "WAITING_FOR_CONFIRMED_PATCHED_RELEASE"
