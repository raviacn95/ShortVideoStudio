"""Each beat gets an entry, a punch and a tick, and each has a sound without hiss."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runs" / "vox"))
sfx = pytest.importorskip("sfx")   # runs/ is not in git

RATE = 24000


@pytest.mark.parametrize("kind", ["whoosh", "punch", "tick"])
def test_motion_sound_is_short_and_free_of_hiss(kind: str) -> None:
    clip = sfx.sound(kind, "slip", RATE, np.random.default_rng(1))
    spectrum = np.abs(np.fft.rfft(clip)) ** 2
    high = spectrum[np.fft.rfftfreq(len(clip), 1 / RATE) > 2500].sum()
    assert 0.02 * RATE < len(clip) < 0.6 * RATE
    assert 0.05 < np.abs(clip).max() <= 1.0
    assert high / spectrum.sum() < 0.01
