"""VOX collage mode: beat timing, paper cards and the no-hiss sound rule."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runs" / "vox"))
cv2 = pytest.importorskip("cv2")

from beats import split_beats  # noqa: E402
from cards import make_card  # noqa: E402
from sfx import sound_track  # noqa: E402


def test_split_sentence_beats_are_timed_inside_their_sentence():
    import make

    beats = split_beats("one two three four five six seven eight nine ten eleven twelve thirteen fourteen.")
    starts = make.beat_starts(beats, [(1.0, 8.0)])

    assert len(beats) == 2
    assert starts[0] == 1.0
    assert starts[1] == pytest.approx(1.0 + 7.0 * beats[0]["words"] / 14)


def test_object_card_is_cut_out_and_print_card_stays_rectangular(tmp_path):
    photo = np.full((400, 400, 3), 255, np.uint8)
    cv2.circle(photo, (200, 200), 90, (60, 60, 60), -1)
    cv2.imwrite(str(tmp_path / "in.png"), photo)

    make_card(tmp_path / "in.png", tmp_path / "object.png", "object")
    make_card(tmp_path / "in.png", tmp_path / "print.png", "print")
    cut = cv2.imread(str(tmp_path / "object.png"), cv2.IMREAD_UNCHANGED)
    flat = cv2.imread(str(tmp_path / "print.png"), cv2.IMREAD_UNCHANGED)

    h, w = cut.shape[:2]
    assert cut[h // 2, w // 2, 3] == 255 and cut[5, 5, 3] == 0
    assert w < flat.shape[1]


def test_object_card_without_a_white_background_says_so(tmp_path):
    cv2.imwrite(str(tmp_path / "white.png"), np.full((200, 200, 3), 255, np.uint8))

    with pytest.raises(ValueError, match="cut: print"):
        make_card(tmp_path / "white.png", tmp_path / "out.png", "object")


def test_sounds_carry_no_hiss():
    rate = 24000
    parts = {name: i * 0.5 for i, name in enumerate(("scraps", "hero", "support", "tape", "label", "thread", "marker"))}
    track = sound_track({"total": 4.0, "beats": [{"style": "stamp", "parts": parts}]}, rate)

    energy = np.abs(np.fft.rfft(track)) ** 2
    high = np.fft.rfftfreq(len(track), 1 / rate) > 2500
    assert energy.sum() > 0
    assert energy[high].sum() / energy.sum() < 0.01
