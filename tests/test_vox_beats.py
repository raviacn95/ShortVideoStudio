import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runs" / "vox"))

from beats import batch_blocks, check_narration, split_beats  # noqa: E402


def words(n: int, end: str = ".") -> str:
    return " ".join(["word"] * n) + end


def test_commas_digits_and_dashes_are_rejected():
    problems = check_narration("In 1974, it began - slowly.", duration_s=2)

    joined = " ".join(problems)
    assert "','" in joined and "digit" in joined and "'-'" in joined


def test_hindi_full_stop_and_matras_are_allowed():
    assert check_narration("यह कहानी बहुत पुरानी है। क्या आप जानते हैं?", duration_s=3.6) == []


def test_word_count_outside_five_percent_is_reported():
    assert any("words" in p for p in check_narration(words(40), duration_s=30))


def test_generic_opener_and_call_to_action_are_reported():
    problems = " ".join(check_narration("Welcome back friends. Please subscribe now.", duration_s=2.4))

    assert "opener" in problems and "subscribe" in problems


def test_short_sentences_share_a_beat_up_to_eleven_words():
    beats = split_beats(f"{words(5)} {words(5)} {words(7)}")

    assert [b["words"] for b in beats] == [10, 7]


def test_long_sentence_is_split_and_nothing_is_lost():
    text = "one two three four five six seven eight nine ten but eleven twelve thirteen fourteen fifteen sixteen."

    beats = split_beats(text)

    assert " ".join(b["text"] for b in beats) == text
    assert all(b["words"] <= 11 for b in beats)


def test_beat_codes_and_start_times_follow_the_word_count():
    beats = split_beats(f"{words(10)} {words(10)} {words(10)}")

    assert [(b["code"], b["start"]) for b in beats] == [("B001", 0.0), ("B002", 4.0), ("B003", 8.0)]


def test_prompts_come_in_batches_of_forty_one_line_each():
    blocks = batch_blocks([f"a phone number {i}" for i in range(41)])

    assert len(blocks) == 2
    assert blocks[0].startswith("BATCH 1 OF 2 : BEATS B001 TO B040")
    assert "STYLE LOCK" in blocks[0] and "NEGATIVE" in blocks[0]
    assert blocks[1].rstrip().endswith("[B041] a phone number 40")
