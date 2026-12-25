"""Keep the Pillow ImageMath advisory's vulnerable code path unreachable."""
from pathlib import Path
import re

APP_ROOT = Path(__file__).resolve().parents[1] / "app"
FORBIDDEN = re.compile(r"\bImageMath\b|_imagingmath|\blambda_eval\b")


def test_application_source_does_not_reference_pillow_imagemath():
    offenders = []
    for source in sorted(APP_ROOT.rglob("*.py")):
        for line_number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN.search(line):
                offenders.append(f"{source.relative_to(APP_ROOT)}:{line_number}: {line.strip()}")
    assert offenders == [], (
        "Do not use Pillow ImageMath on uploaded or untrusted images while "
        "CVE-2026-137940 has no patched release: " + "; ".join(offenders)
    )
