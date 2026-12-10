import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from story_lint import lint  # noqa: E402


def kinds(lines, **kw):
    return [msg for _, msg in lint(lines, kw.get("target"), kw.get("facts"), set())]


def test_digits_in_spoken_line_is_error():
    assert any("digits" in m for m in kinds(["तारीख़ 23 जुलाई थी।"]))


def test_unpaid_foreshadow_is_error_and_paid_is_clean():
    assert any("never paid off" in m for m in kinds(["एक पुरानी चाबी थी। [plant:key]", "अंत।"]))
    assert not any("paid" in m for m in kinds(["एक पुरानी चाबी थी। [plant:key]", "चाबी ने दरवाज़ा खोला। [pay:key]"]))


def test_payoff_without_plant_is_error():
    assert any("never planted" in m for m in kinds(["चाबी ने दरवाज़ा खोला। [pay:key]"]))


def test_stock_phrase_flagged():
    assert any("stock" in m for m in kinds(["क्या आप जानते हैं कि विमान उड़ता है।"]))


def test_cta_with_meta_keyword_warns():
    assert any("trigger" in m for m in kinds(["पहली पंक्ति।", "कमेंट में yes लिखिए।"]))


def test_fact_without_source_is_error():
    assert any("no source" in m for m in kinds(["ठीक है।"], facts=[["claim", "", "no"]]))


def test_hook_without_number_warns_and_number_word_passes():
    assert any("no number" in m for m in kinds(["विमान उड़ा।"]))
    assert not any("no number" in m for m in kinds(["इकतालीस हज़ार फ़ीट पर इंजन बंद हुए।"]))


def test_person_tag_needs_a_fact_and_missing_person_warns():
    assert any("cites no fact row" in m for m in kinds(["कैप्टन ने इंजन बंद किया। [person]", "अंत।"]))
    ok = kinds(["कैप्टन ने इंजन बंद किया। [f:1] [person]", "अंत।"])
    assert not any("cites no fact row" in m or "no line tagged [person]" in m for m in ok)
    assert any("no line tagged [person]" in m for m in kinds(["एक सीधी बात।", "अंत।"]))