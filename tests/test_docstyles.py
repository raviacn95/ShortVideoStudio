import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "docstyles"))
import foley  # noqa: E402
import spec as sp  # noqa: E402


def good_spec(tmp_path):
    (tmp_path / "p.jpg").write_bytes(b"x")
    (tmp_path / "facts.tsv").write_text("# claim\tsource\nBoth engines failed at 41,000 ft\turl\n", encoding="utf-8")
    return {"topic_id": "t", "facts": "facts.tsv", "assets": {"p": "p.jpg"}, "beats": [
        {"style": "doc_cinema", "start": 0, "dur": 4, "data": {"photo": "p", "title": "At 41,000 ft"}},
        {"style": "data_story", "start": 4, "dur": 3, "data": {"headline": "x", "items": [], "source": "Wikipedia"}}]}


def test_good_spec_has_no_errors(tmp_path):
    errors, warnings = sp.check(good_spec(tmp_path), tmp_path)
    assert errors == []


def test_unknown_style_and_missing_photo_are_errors(tmp_path):
    s = good_spec(tmp_path)
    s["beats"][0]["style"] = "nope"
    s["beats"][1]["data"] = {"headline": "x", "items": [], "source": "s", "photo": "ghost"}
    errors, _ = sp.check(s, tmp_path)
    assert any("unknown style" in e for e in errors) and any("'ghost'" in e for e in errors)


def test_data_story_requires_source(tmp_path):
    s = good_spec(tmp_path)
    del s["beats"][1]["data"]["source"]
    errors, _ = sp.check(s, tmp_path)
    assert any("data.source" in e for e in errors)


def test_photo_style_without_photo_is_error(tmp_path):
    s = good_spec(tmp_path)
    s["beats"][0]["data"] = {"title": "x"}
    assert any("needs data.photo" in e for e in sp.check(s, tmp_path)[0])


def test_number_not_in_facts_warns_but_known_number_does_not(tmp_path):
    s = good_spec(tmp_path)
    s["beats"][0]["data"]["title"] = "At 41,000 ft and 77 people"
    _, warnings = sp.check(s, tmp_path)
    assert any("'77'" in w for w in warnings) and not any("41,000" in w for w in warnings)


def test_overlap_is_error_and_gap_is_warning(tmp_path):
    s = good_spec(tmp_path)
    s["beats"][1]["start"] = 3
    assert any("before the previous beat" in e for e in sp.check(s, tmp_path)[0])
    s["beats"][1]["start"] = 6
    assert any("gap" in w for w in sp.check(s, tmp_path)[1])


def test_hash_changes_with_topic_or_beats(tmp_path):
    a = good_spec(tmp_path)
    b = copy.deepcopy(a); b["topic_id"] = "other"
    c = copy.deepcopy(a); c["beats"][0]["dur"] = 5
    assert len({sp.spec_hash(a), sp.spec_hash(b), sp.spec_hash(c)}) == 3
    assert sp.spec_hash(a) == sp.spec_hash(copy.deepcopy(a))


def test_real_media_share_warning(tmp_path):
    s = good_spec(tmp_path)
    s["beats"][0]["dur"] = 1
    s["beats"][1]["start"] = 1
    s["beats"][1]["dur"] = 9
    assert any("real media" in w for w in sp.check(s, tmp_path)[1])


def test_foley_renders_quiet_wav(tmp_path):
    s = good_spec(tmp_path)
    out = foley.render_foley(s, tmp_path / "f.wav")
    import wave
    with wave.open(str(out)) as w:
        assert w.getframerate() == 44100 and w.getnframes() > 44100 * 6
    import numpy as np
    data = np.frombuffer(out.read_bytes()[44:], dtype="<i2")
    assert 0 < np.abs(data).max() <= 32767 * 0.11
