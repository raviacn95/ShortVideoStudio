import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fact_cover import cover  # noqa: E402

FACTS = [["c1", "http://a", "yes"], ["c2", "http://b", "no"], ["c3", "http://c", "yes"]]


def msgs(lines):
    issues, used = cover(lines, FACTS)
    return [m for _, m in issues], used


def test_cited_line_marks_fact_used():
    m, used = msgs(["विमान उड़ा। [f:1]"])
    assert used == {1} and not any("cites no fact" in x for x in m)


def test_uncited_line_is_error_but_marked_lines_pass():
    m, _ = msgs(["बिना स्रोत की बात।", "आपको कैसा लगा? [cta]", "मुझे डर लगा। [opinion]"])
    assert sum("cites no fact" in x for x in m) == 1


def test_bad_row_number_is_error():
    m, _ = msgs(["कुछ। [f:9]"])
    assert any("has 3 rows" in x for x in m)


def test_multi_ref_and_single_source_warning():
    m, used = msgs(["दो बातें। [f:1, 2]"])
    assert used == {1, 2}
    assert any("fact 2" in x and "single source" in x for x in m)
