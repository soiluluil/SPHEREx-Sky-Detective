from __future__ import annotations

import numpy as np

from app.science import quality_mask, summarize_spherex_flags


def test_quality_mask_uses_bitwise_source_only_policy():
    flags = np.array(
        [0, 1 << 21, 1 << 0, 1 << 21 | 1 << 19, 1 << 6],
        dtype=np.uint32,
    )

    assert quality_mask(flags).tolist() == [True, True, False, False, False]


def test_flag_summary_counts_documented_bits_and_unknown_bits():
    flags = np.array(
        [0, 1 << 21, 1 << 0, 1 << 21 | 1 << 19, 1 << 30],
        dtype=np.uint32,
    )

    summary = summarize_spherex_flags(flags)

    assert summary["SOURCE"] == 2
    assert summary["TRANSIENT"] == 1
    assert summary["OUTLIER"] == 1
    assert summary["UNKNOWN_BITS"] == 1
    assert summary["PIXELS_WITH_ANY_FLAG"] == 4


def test_quality_mask_rejects_unknown_bits_conservatively():
    flags = np.array([1 << 21, 1 << 21 | 1 << 30], dtype=np.uint64)

    assert quality_mask(flags).tolist() == [True, False]
