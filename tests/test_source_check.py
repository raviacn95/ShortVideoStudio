import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import source_check as sc  # noqa: E402
from net_cache import FetchError  # noqa: E402

PAGE = b"<html><script>var x=1</script><body><p>Captain Pearson glided the Boeing 767 to Gimli in 1983, 69 aboard.</p></body></html>"


def getter(pages):
    def get(url):
        if url not in pages:
            raise FetchError(f"HTTP 404 for {url}")
        return pages[url]
    return get


def test_page_text_drops_scripts_and_tags():
    text = sc.page_text(PAGE)
    assert "var x" not in text and "<p>" not in text and "gimli" in text


def test_keywords_default_to_numbers_and_latin_words():
    assert sc.keywords_for("Pearson landed at Gimli in 1983", "") == ["pearson", "landed", "gimli", "1983"]
    assert sc.keywords_for("कुछ हिंदी", "") == []
    assert sc.keywords_for("ignored", "Pearson, Gimli") == ["pearson", "gimli"]


def test_pass_when_keywords_present():
    r = sc.check_row(["claim", "http://a.com/x", "no", "", "pearson, gimli, 1983"], getter({"http://a.com/x": PAGE}), 0.6)
    assert r["status"] == sc.PASS and r["cover"] == 1.0


def test_fail_when_page_unrelated_or_dead():
    unrelated = getter({"http://a.com/x": b"<p>cooking recipes</p>"})
    assert sc.check_row(["c", "http://a.com/x", "no", "", "pearson, gimli"], unrelated, 0.6)["status"] == sc.FAIL
    assert sc.check_row(["c", "http://a.com/dead", "no", "", "pearson"], getter({}), 0.6)["status"] == sc.FAIL


def test_weak_band_and_missing_url():
    get = getter({"http://a.com/x": PAGE})
    assert sc.check_row(["c", "http://a.com/x", "no", "", "pearson, zzz"], get, 0.8)["status"] == sc.WEAK
    assert sc.check_row(["c", "", "no"], get, 0.6)["why"] == "no usable URL"


def test_double_sourced_needs_two_sites_and_update_marks_yes(tmp_path):
    pages = {"http://a.com/1": PAGE, "http://b.org/2": PAGE, "http://a.com/3": PAGE}
    facts = tmp_path / "facts.tsv"
    facts.write_text("c1\thttp://a.com/1\tno\t\tpearson\nc1\thttp://b.org/2\tno\t\tpearson\nc2\thttp://a.com/3\tno\t\tpearson\n", "utf-8")
    results = [sc.check_row(r, getter(pages), 0.6) for r in sc.read_facts(facts)]
    good = sc.double_sourced(results)
    assert good == {"c1"}
    assert sc.update_checked(facts, good) == 2
    rows = sc.read_facts(facts)
    assert [r[2] for r in rows] == ["yes", "yes", "no"]
