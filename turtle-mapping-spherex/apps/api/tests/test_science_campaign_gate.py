import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
API = ROOT / "apps" / "api"
SCRIPT = ROOT / "scripts" / "validate_live_science_campaign.py"
sys.path.insert(0, str(API))
SPEC = importlib.util.spec_from_file_location("validate_live_science_campaign_gate", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_six_detector_core_gate_does_not_require_catalogue_sed_matches():
    measured = {f"D{i}": 1 for i in range(1, 7)}
    assert MODULE.core_campaign_checks_pass("PASS", "COMPARED", measured)


def test_six_detector_core_gate_rejects_missing_detector_fit():
    measured = {f"D{i}": 1 for i in range(1, 6)}
    assert not MODULE.core_campaign_checks_pass("PASS", "COMPARED", measured)


def test_six_detector_core_gate_rejects_unmatched_psf_reference():
    measured = {f"D{i}": 2 for i in range(1, 7)}
    assert not MODULE.core_campaign_checks_pass("PASS", "INCOMPLETE", measured)
