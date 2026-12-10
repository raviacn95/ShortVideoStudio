from __future__ import annotations

import subprocess

from studio.assemble.ass import build_ass
from studio.ffmpeg import ffmpeg_bin
from studio.qa.viral_checks import hook_motion, safe_zone
from studio.story.viral_rules import lint, word_tone

BOX = {"x0": 80, "x1": 920, "y0": 260, "y1": 1420}


def test_branded_opener_and_jargon_are_hard_failures() -> None:
    issues = lint(["Welcome back! Today we look at dams.", "The penstock feeds the turbine.", "So you build it.", "Done."])
    hard = {(i.rule, i.line) for i in issues if i.hard}
    assert ("zero_intro", 0) in hard and ("jargon", 1) in hard


def test_pivot_and_second_person_are_soft() -> None:
    lines = ["A dam holds water.", "It is big.", "It is old.", "It is grey.", "It is tall.", "It is wide.", "The end."]
    rules = {i.rule for i in lint(lines)}
    assert {"pivot", "second_person"} <= rules
    assert not any(i.hard for i in lint(lines))
    good = ["You stack stones across a stream.", "But the water slips through.", "So you add mud.", "But it floods.", "Done."]
    assert not lint(good)


def test_caption_words_get_failure_and_payoff_tones() -> None:
    assert word_tone("CRACKS!") == "fail" and word_tone("गायब!") == "fail"
    assert word_tone("works.") == "fix" and word_tone("water") is None


def _words(*pairs: tuple[str, float]) -> list[dict]:
    return [{"word": w, "start": s, "end": s + 0.3} for w, s in pairs]


def test_captions_sit_inside_the_safe_box_with_tone_colours() -> None:
    brand = {
        "captions": {"position": 0.64, "words_min": 2, "words_max": 3, "pop": 108, "fail_color": "#FF3B30", "fix_color": "#34C759"},
        "safe_zone": {"sides": 60}, "caption_box": BOX,
    }
    ass = build_ass(_words(("the", 0.0), ("dam", 0.3), ("cracks", 0.6)), 1080, 1920, brand, "Arial")
    assert "\\pos(500," in ass  # centre of 80..920, not 540
    assert "\\fscx108\\fscy108" in ass
    assert "&H00303BFF&" in ass  # #FF3B30 in ASS BGR
    style = next(line for line in ass.splitlines() if line.startswith("Style: Caption,"))
    assert style.split(",")[19:21] == ["80", "160"]


def test_safe_zone_gate_reads_the_ass(tmp_path) -> None:
    brand = {"captions": {"position": 0.64}, "safe_zone": {"sides": 60}, "caption_box": BOX}
    good = tmp_path / "good.ass"
    good.write_text(build_ass(_words(("a", 0.0), ("b", 0.3)), 1080, 1920, brand, "Arial"), encoding="utf-8")
    assert safe_zone(good, BOX, "assemble")["pass"]
    bad = tmp_path / "bad.ass"
    bad.write_text(build_ass(_words(("a", 0.0), ("b", 0.3)), 1080, 1920, {"captions": {"position": 0.95}, "safe_zone": {"sides": 60}}, "Arial"), encoding="utf-8")
    assert not safe_zone(bad, BOX, "assemble")["pass"]


def _clip(tmp_path, name: str, source: str) -> object:
    out = tmp_path / name
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", source, "-t", "2.5", "-pix_fmt", "yuv420p", str(out)], check=True)
    return out


def test_hook_motion_tells_a_still_from_motion(tmp_path) -> None:
    still = _clip(tmp_path, "still.mp4", "color=c=gray:s=270x480:r=30")
    moving = _clip(tmp_path, "moving.mp4", "testsrc2=s=270x480:r=30")
    assert not hook_motion(still, 1.0, "visuals")["pass"]
    assert hook_motion(moving, 1.0, "visuals")["pass"]
