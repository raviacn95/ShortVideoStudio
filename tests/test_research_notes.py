import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import research_notes as rn  # noqa: E402


@pytest.fixture()
def con(tmp_path):
    return rn.connect(tmp_path / "notes.db")


def test_add_search_and_duplicate_ignored(con):
    assert rn.add_note(con, "gimli", "Fuel was loaded in pounds not kilograms", "http://a", "units")
    assert not rn.add_note(con, "gimli", "Fuel was loaded in pounds not kilograms", "http://a", "units")
    rows = rn.search(con, "kilograms fuel")
    assert len(rows) == 1 and rows[0][1] == "gimli"


def test_prefix_and_story_filter(con):
    rn.add_note(con, "gimli", "Pearson flew gliders")
    rn.add_note(con, "apollo", "Astronauts used duct tape for the filter")
    assert [r[1] for r in rn.search(con, "glid")] == ["gimli"]
    assert rn.search(con, "duct", story="gimli") == []
    assert len(rn.search(con, "duct", story="apollo")) == 1


def test_hindi_text_is_searchable(con):
    rn.add_note(con, "gimli", "कैप्टन पियर्सन ग्लाइडर पायलट थे")
    assert len(rn.search(con, "ग्लाइडर")) == 1


def test_import_facts_marks_checked_and_is_idempotent(con, tmp_path):
    facts = tmp_path / "facts.tsv"
    facts.write_text("# header\nclaim one\thttp://a\tyes\t\nclaim two\thttp://b\tno\t\n", "utf-8")
    assert rn.import_facts(con, "s", facts) == (2, 0)
    assert rn.import_facts(con, "s", facts) == (0, 2)
    assert "checked" in rn.listing(con, "s")[0][4]


def test_empty_text_and_empty_query(con):
    with pytest.raises(ValueError):
        rn.add_note(con, "s", "  ")
    assert rn.search(con, "!!!") == []
