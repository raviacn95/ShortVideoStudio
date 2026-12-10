import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from hook_variants import score  # noqa: E402


def test_number_and_list_beat_vague():
    strong, _ = score("321,860 km away: duct tape, a sock, one tank left")
    weak, _ = score("A very interesting story about a space mission that happened a long time ago")
    assert strong > weak


def test_stock_opener_penalised():
    plain, _ = score("41,000 feet, both engines stopped")
    stock, why = score("Did you know 41,000 feet, both engines stopped")
    assert stock < plain and any("stock opener" in w for w in why)


def test_long_hook_penalised_and_short_rewarded():
    _, short_why = score("Both engines stopped at 41,000 feet")
    _, long_why = score(" ".join(["word"] * 20))
    assert any("short and quick" in w for w in short_why)
    assert any("too long" in w for w in long_why)


def test_hindi_number_word_counts():
    points, why = score("इकतालीस हज़ार फ़ीट पर दोनों इंजन बंद")
    assert any("has a number" in w for w in why) and any("loss" in w for w in why)
