from __future__ import annotations

from studio.assemble.soundscape import plan_cues
from studio.lang import espeak_lang, is_hindi, whisper_lang


def test_devanagari_text_is_hindi() -> None:
    assert is_hindi("गाँव का सबसे खतरनाक डॉन")
    assert not is_hindi("An octopus has three hearts")
    assert whisper_lang("बकरा भाई") == "hi" and whisper_lang("goat") == "en"
    assert espeak_lang("बकरा भाई") == "hi" and espeak_lang("goat") == "en-us"


def test_hindi_words_trigger_drama_stings() -> None:
    lines = ["गाँव का सबसे खतरनाक डॉन", "पूरा बाज़ार चुप", "माला खा गए", "कुछ नहीं"]
    cues = plan_cues(lines, [2.0, 2.0, 2.0, 2.0])
    assert [c[0] for c in cues] == ["boom", "riser", "comic"]
    assert cues[1][1] == 2.0


def test_drama_bed_and_new_cues_render(tmp_path) -> None:
    from studio.assemble.soundscape import write_soundscape

    meta = write_soundscape(tmp_path / "s.wav", 3.0, "drama", [("boom", 0.0, 1.0), ("whoosh", 1.0, 1.0), ("riser", 1.5, 1.0), ("comic", 2.0, 1.0)])
    assert (tmp_path / "s.wav").stat().st_size > 1000 and meta["bed"] == "drama"


def test_hindi_cer_ignores_punctuation_and_nukta() -> None:
    from studio.lang import hindi_cer

    assert hindi_cer("बाज़ार में, डॉन।", "बाजार में डॉन") == 0.0
    assert hindi_cer("बकरा भाई", "बक्रा भाई") < 0.2
    assert hindi_cer("बकरा", "") == 1.0


def test_hits_start_in_the_pause_before_their_line() -> None:
    cues = plan_cues(["कुछ नहीं", "गाँव का डॉन", "पूरा बाज़ार चुप"], [2.0, 2.0, 2.0], [0.0, 0.6, 0.6])
    assert cues[0] == ("boom", 1.5, 2.5)  # 0.5 s early (capped), heard in the silence
    assert cues[1][0] == "riser" and cues[1][1] == 4.0  # risers build under their own line


def test_writer_pauses_are_clamped_and_skip_line_zero() -> None:
    from studio.story.ollama_lines import _pauses

    assert _pauses({"0": 0.5, "3": 2, "4": 0.05, "5": "x", "9": 0.4}, 6) == {3: 0.7, 4: 0.15}
