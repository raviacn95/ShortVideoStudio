import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import character_bible as cb  # noqa: E402


def write_bible(tmp_path: Path, **overrides) -> Path:
    person = {"name": "Howard", "description": "a man with round glasses and short brown hair",
              "clothing": "a green apron", "age": "thirties", "expressions": {"worried": "brow furrowed"}}
    person.update(overrides)
    path = tmp_path / "bible.json"
    path.write_text(json.dumps({"style": "cartoon, cream background", "characters": {"howard": person}}), encoding="utf-8")
    return path


def test_valid_bible_loads_without_errors(tmp_path):
    bible, errors = cb.load(write_bible(tmp_path))
    assert errors == []
    assert bible.characters["howard"].look().startswith("Howard: a man with round glasses")


def test_missing_clothing_and_missing_reference_file_are_reported(tmp_path):
    _, errors = cb.load(write_bible(tmp_path, clothing="", refs=["nope.png"]))
    assert any("clothing is empty" in e for e in errors)
    assert any("reference picture not found" in e for e in errors)


def test_anchor_jobs_only_for_characters_without_a_picture(tmp_path):
    bible, _ = cb.load(write_bible(tmp_path))
    jobs = cb.anchor_jobs(bible, tmp_path)
    assert len(jobs) == 1 and jobs[0]["out"].endswith("howard_sheet.png") and "reference sheet" in jobs[0]["prompt"]
    (tmp_path / "sheet.png").write_bytes(b"x")
    anchored, _ = cb.load(write_bible(tmp_path, refs=["sheet.png"]))
    assert cb.anchor_jobs(anchored, tmp_path) == []


def test_scene_job_carries_description_refs_expression_and_a_stable_seed(tmp_path):
    (tmp_path / "sheet.png").write_bytes(b"x")
    bible, _ = cb.load(write_bible(tmp_path, refs=["sheet.png"]))
    scene = {"id": "s01", "characters": ["howard"], "action": "pours coffee", "setting": "a tiny shop",
             "expression": {"howard": "worried"}}
    first = cb.scene_jobs(bible, [scene], tmp_path, tmp_path)[0]
    again = cb.scene_jobs(bible, [scene], tmp_path, tmp_path)[0]
    assert "round glasses" in first["prompt"] and "brow furrowed" in first["prompt"] and "pours coffee" in first["prompt"]
    assert "only one Howard" in first["prompt"] and "no text" in first["prompt"]
    assert first["refs"] == [str(tmp_path / "sheet.png")]
    assert first["seed"] == again["seed"]


def test_scene_with_unknown_or_unanchored_character_is_refused(tmp_path):
    bible, _ = cb.load(write_bible(tmp_path))
    with pytest.raises(ValueError, match="unknown character"):
        cb.scene_jobs(bible, [{"id": "s1", "characters": ["ghost"]}], tmp_path)
    with pytest.raises(ValueError, match="no reference picture"):
        cb.scene_jobs(bible, [{"id": "s1", "characters": ["howard"]}], tmp_path)


def test_seed_is_deterministic_across_calls():
    assert cb.stable_seed("howard") == cb.stable_seed("howard") != cb.stable_seed("meena")
