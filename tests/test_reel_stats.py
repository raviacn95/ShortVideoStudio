import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import reel_stats as rs  # noqa: E402


def test_parse_count_variants():
    assert rs.parse_count("513") == 513
    assert rs.parse_count("1.2K") == 1200
    assert rs.parse_count("3,4M") == 3_400_000
    assert rs.parse_count("12,345") == 12345
    assert rs.parse_count("no digits") is None
    assert rs.parse_count("Reel\n 459 \n") == 459


def test_reel_code_and_tiles_to_rows_dedupes():
    tiles = [{"href": "/explainit60/reel/ABC123/", "text": "513", "hint": "Photo by x"},
             {"href": "/reel/ABC123/", "text": "999"},
             {"href": "/reel/XYZ/", "text": "no count"},
             {"href": "/p/other/", "text": "5"},
             {"href": "/reel/DEF-9_/", "text": "1.5K"}]
    rows = rs.tiles_to_rows(tiles, "2026-12-10")
    assert [(r["code"], r["views"]) for r in rows] == [("ABC123", 513), ("DEF-9_", 1500)]


def test_append_rows_is_idempotent_per_day(tmp_path):
    path = tmp_path / "s.csv"
    rows = [{"date": "d1", "code": "A", "views": 5, "hint": ""}]
    assert rs.append_rows(path, rows) == 1
    assert rs.append_rows(path, rows) == 0
    assert rs.append_rows(path, [{"date": "d2", "code": "A", "views": 9, "hint": ""}]) == 1
    assert len(rs.read_csv(path)) == 2


def test_latest_snapshot_uses_newest_row():
    rows = [{"date": "2026-12-01", "code": "A", "views": "5"}, {"date": "2026-12-09", "code": "A", "views": "50"}]
    assert rs.latest_snapshot(rows)["A"]["views"] == "50"


def test_summarize_prefers_tags_then_rules():
    stats = [{"date": "d", "code": "A", "views": "500", "hint": "apollo crew"},
             {"date": "d", "code": "B", "views": "100", "hint": "tata company"},
             {"date": "d", "code": "C", "views": "300", "hint": "nothing known"},
             {"date": "d", "code": "D", "views": "150", "hint": "tata company"}]
    table = rs.summarize(stats, {"C": "survival"}, rs.DEFAULT_RULES)
    by = {r["genre"]: r for r in table}
    assert by["survival"]["reels"] == 2 and by["survival"]["median"] == 400
    assert by["business"]["reels"] == 2 and by["business"]["best"] == 150
    assert table[0]["genre"] == "survival"
