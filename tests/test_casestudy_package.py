import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("cs_package", Path(__file__).parents[1] / "runs" / "casestudy" / "package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)

GOOD = {
    "keywords": ["उधार", "मुनाफ़ा"],
    "titles": ["₹18,000 मुनाफ़ा, फिर भी क़र्ज़ क्यों?"],
    "thumbs": [{"shot": 1, "line1": "तिजोरी ख़ाली!", "line2": "पैसा ग़ायब?"}, {"shot": 3, "line1": "₹60,000", "line2": "कहाँ फँसा?"}],
    "pinned": "कमेंट में एक शब्द लिखिए: आपका पैसा कहाँ अटका है?",
}


def test_good_package_has_no_problems():
    assert package.problems(GOOD) == []


def test_long_title_and_late_keyword_are_reported():
    bad = {**GOOD, "titles": ["यह एक बहुत ही लंबी कहानी है जो आख़िर में जाकर बताती है कि उधार क्या होता है"]}
    found = " ".join(package.problems(bad))
    assert "over 60" in found
    assert "first 5 words" in found


def test_wordy_or_title_repeating_thumbnail_is_reported():
    bad = {**GOOD, "thumbs": [{"shot": 1, "line1": "मुनाफ़ा और क़र्ज़", "line2": "पैसा कहाँ गया"}]}
    found = " ".join(package.problems(bad))
    assert "more than 4 words" in found
    assert "repeats the title" in found
    assert "2 thumbnail" in found


def test_two_asks_in_pinned_comment_are_reported():
    bad = {**GOOD, "pinned": "कमेंट कीजिए और चैनल सब्सक्राइब कीजिए"}
    assert any("one ask" in p for p in package.problems(bad))
