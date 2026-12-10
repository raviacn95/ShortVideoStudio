from studio.visuals.credits import blocked, row
from studio.visuals.frame import contain_filter, encode
from studio.visuals.freestock import StockStill, parse_openverse, parse_pexels, pinned_still, rank_stills
from studio.visuals.motion import contrast_ratio, mix_levels, motion_for
from studio.visuals.route import hard_stop, scene_provider


def test_openverse_keeps_only_free_commercial() -> None:
    hits = parse_openverse({"results": [
        {"url": "https://a.example/a.jpg", "license": "cc0", "creator": "A", "foreign_landing_url": "https://a.example"},
        {"url": "https://b.example/b.jpg", "license": "by-nc", "creator": "B"},
        {"url": "http://c.example/c.jpg", "license": "cc0", "creator": "C"},
        {"url": "https://d.example/d.jpg", "license": "pdm", "creator": "D", "foreign_landing_url": "https://d.example"},
    ]})
    assert [h.license for h in hits] == ["cc0", "pdm"]
    assert hits[0].commercial_use is True


def test_rank_prefers_a_real_kite_over_a_lookalike() -> None:
    hits = rank_stills([
        StockStill("https://a.example/a.jpg", "openverse", "pdm", "", "https://a.example", "Golden eagle pursued by ravens"),
        StockStill("https://b.example/b.jpg", "openverse", "pdm", "", "https://b.example", "Free kite blue sky image"),
    ], "kite flying blue sky")
    assert hits[0].title.startswith("Free kite")


def test_pexels_photo_is_commercial() -> None:
    hits = parse_pexels({"photos": [{
        "src": {"large": "https://images.pexels.com/photos/1.jpg"},
        "photographer": "P",
        "url": "https://www.pexels.com/photo/1",
    }]})
    assert hits[0].source == "pexels"
    assert hits[0].license == "pexels"
    assert hits[0].credit()["commercial_use"] is True


def test_credit_flags_and_scene_choice() -> None:
    assert blocked([row(1, "kite", "openverse", "cc0")]) == []
    assert blocked([row(2, "kite", "template", "polyform-noncommercial")])
    assert scene_provider({"id": 2, "visual_provider": "kenburns"}, {}, "freestock") == "kenburns"
    assert scene_provider({"id": 2}, {"scene_providers": {"2": "stock"}}, "freestock") == "stock"
    assert "boxblur" in contain_filter(1080, 1920, 30)
    assert "fps=30" in contain_filter(1080, 1920, 30)
    assert encode("final")[encode("final").index("-crf") + 1] == "16"
    assert encode("final")[encode("final").index("-preset") + 1] == "veryfast"
    assert encode("draft")[encode("draft").index("-preset") + 1] == "fast"
    assert encode("draft")[encode("draft").index("-crf") + 1] == "23"
    assert hard_stop("Veo and Kling were not called. GEMINI_API_KEY is missing.")
    assert not hard_stop("Veo HTTP 429 quota exceeded")
    from studio.visuals.route import quota_exhausted

    assert quota_exhausted("limit: 0 input tokens per minute on Free Tier")
    assert quota_exhausted("Account balance not enough")
    assert not quota_exhausted("HTTP 429 try again shortly")


def test_scene_math_is_a_bezier_and_a_sine() -> None:
    import math

    from studio.visuals.simulate import bezier, sway

    assert bezier(0.0, 0.0, 10.0, 30.0) == 0.0
    assert bezier(1.0, 0.0, 10.0, 30.0) == 30.0
    assert abs(sway(math.pi / 2, 70, 1) - 70) < 1e-6
    from studio.visuals.simulate import layer_shift

    assert layer_shift(100, "back") < layer_shift(100, "mid") < layer_shift(100, "fore")
    from studio.visuals.lift import lift_filter

    video, frames = lift_filter(3.6, 1080, 1920, 30, 1.15, insert_kite=True, wind=True)
    assert frames == 108
    assert "zoompan" in video and "s=1080x1920" in video and "overlay" in video and "-1.15*on" in video


def test_kite_clip_queries_require_1080p_and_the_named_object() -> None:
    from studio.visuals.stockvideo import StockClip, clip_query, matches_object, parse_pexels_videos, pick_clip

    bedroom = clip_query({"line": "a tiny red kite lay folded in a boy's room.", "visual_prompt": "kite in bedroom"})
    birds = clip_query({"line": "Birds flew beside it.", "visual_prompt": "birds in sky"})
    assert bedroom == "kite in bedroom"
    assert birds == "birds in sky"
    low = parse_pexels_videos({"videos": [{"duration": 8, "url": "https://www.pexels.com/video/3", "user": {"name": "A"}, "video_files": [{"width": 720, "height": 1280, "link": "https://cdn.example/low.mp4"}]}]})
    assert low[0].commercial_use is False
    kite = StockClip("https://cdn.example/kite.mp4", "pexels", "pexels", "A", "https://www.pexels.com/video/4", "red kite in a bedroom", 1080, 1920, 8)
    other = StockClip("https://cdn.example/office.mp4", "pexels", "pexels", "A", "https://www.pexels.com/video/5", "empty office", 1080, 1920, 8)
    assert matches_object(kite.title, bedroom)
    assert pick_clip([other, kite], bedroom) is kite


def test_v2_stock_scaffold() -> None:
    from studio.qa.gate import review
    from studio.story.storyboard import PLACEHOLDER, cut_points, prompt_for, storyboard, validate_board
    from studio.visuals.stockvideo import parse_pexels_videos, parse_pixabay_videos
    from studio.voice.align import word_times

    board = storyboard(PLACEHOLDER)
    validate_board(board)
    assert "verbatim" in prompt_for(PLACEHOLDER)
    words = word_times(" ".join(beat["line"] for beat in PLACEHOLDER["beats"]), 15.8, None)
    assert cut_points(board, words)[-1] == words[-1]["end"]
    assert review(board, 15.8, -14.2) == []
    assert "loudness" in review(board, 15.8, -18)
    tall = parse_pexels_videos({"videos": [{"duration": 8, "url": "https://www.pexels.com/video/1", "user": {"name": "A"}, "video_files": [{"width": 1080, "height": 1920, "link": "https://cdn.example/tall.mp4"}]}]})
    wide = parse_pexels_videos({"videos": [{"duration": 8, "url": "https://www.pexels.com/video/2", "user": {"name": "A"}, "video_files": [{"width": 1920, "height": 1080, "link": "https://cdn.example/wide.mp4"}]}]})
    short = parse_pixabay_videos({"hits": [{"duration": 2, "pageURL": "https://pixabay.com/v", "user": "A", "tags": "office", "videos": {"large": {"url": "https://cdn.example/p.mp4", "width": 1080, "height": 1920}}}]})
    assert tall[0].commercial_use is True
    assert wide == []
    assert short[0].commercial_use is False


def test_storyboard_keeps_spoken_lines() -> None:
    from studio.story.storyboard import storyboard

    script = {"topic": "The Little Kite's First Flight", "beats": [
        {"id": 0, "role": "hook", "line": "Once upon a time, a tiny red kite lay folded in a boy's room.", "visual_prompt": "child bedroom", "motion": "room", "still": {"url": "https://example.com/a.jpg"}},
        {"id": 7, "role": "cta", "line": "From that day, whenever the wind blew, the little kite danced freely above the world.", "visual_prompt": "kite above trees", "motion": "world"},
    ]}
    board = storyboard(script)
    assert board["visuals"] == "stock"
    assert board["scenes"][0]["narration"] == script["beats"][0]["line"]
    assert board["scenes"][0]["hook"] is True
    assert board["scenes"][0]["pinned"] is True
    assert board["scenes"][1]["cta"] is True
    assert board["scenes"][1]["emphasize"] == ["world"]


def test_sync_trace_replays() -> None:
    from studio.assemble.ass import build_ass, reveal_times
    from studio.visuals.frame import _land
    from studio.visuals.motion import word_offset

    trace = [("room", 4.49), ("sky", 2.55), ("park", 3.70), ("trees", 3.91), ("soared", 2.86), ("Birds", 0.0), ("joy", 1.71), ("danced", 3.83)]
    for word, hit in trace:
        found = word_offset([{"word": word, "start": hit}], 0.0, hit + 1, word)
        assert found == hit
        if hit > 1.2:
            assert _land(hit - 1.2, hit) == 0.0
        assert _land(hit, hit) == 1.0
    spoken = [{"word": "soared", "start": 2.86, "end": 3.2}]
    brand = {"captions": {"size": 72, "color": "#FFFFFF", "highlight": "#FFD400", "stroke": "#0F0F14", "stroke_width": 8, "fade_ms": 160, "words_min": 3, "words_max": 5, "max_lines": 2}, "safe_zone": {"top": 150, "bottom": 150, "sides": 60}}
    ass = build_ass(spoken, 1080, 1920, brand, "Arial")
    assert "\\fad(0,160)" in ass
    assert abs(reveal_times(ass)[0][1] - 2.86) < 0.02


def test_motion_lands_on_the_spoken_word() -> None:
    from studio.visuals.frame import _land, _pulse
    from studio.visuals.motion import word_offset

    words = [{"word": "soared", "start": 2.86}, {"word": "higher.", "start": 3.27}]
    assert word_offset(words, 0.0, 5.0, "soared") == 2.86
    assert _land(1.7, 2.86) == 0.0
    assert _land(2.86, 2.86) == 1.0
    assert _pulse(1.7, 2.86) < 0.01
    assert _pulse(2.86, 2.86) == 1.0


def test_pinned_still_stays_on_the_story_line() -> None:
    assert pinned_still({"url": "https://a.example/room.jpg", "license": "by-nc", "title": "room"}) is None
    hit = pinned_still({"url": "https://a.example/room.jpg", "license": "cc0", "title": "Child Bedroom", "page": "https://a.example"})
    assert hit is not None and hit.title == "Child Bedroom" and hit.commercial_use is True


def test_scene_motion_and_mix_come_from_config() -> None:
    options = {
        "default_motion": "drift",
        "role_motion": {"escalation": "soar"},
        "motion_presets": {"soar": {"zoom": 0.08, "sway": 6, "sky_shift": 26, "ground_shift": 8}},
        "mix": {"narration_lufs": -14, "music_lufs": -20, "effects_lufs": -18, "duck_db": -22, "effects_floor_db": -24, "duck": True},
    }
    motion = motion_for({"role": "escalation"}, options)
    assert motion["name"] == "soar" and motion["zoom"] == 0.08
    assert motion_for({"motion": "hold", "role": "escalation"}, options)["name"] == "hold"
    levels = mix_levels(options)
    assert levels["narration_lufs"] == -14
    assert levels["music_db"] == -22
    assert levels["effects_db"] == -24
    assert contrast_ratio("#FFFFFF", "#0F0F14") > 4.5


def test_ai_still_returns_none_when_free_service_fails(tmp_path, monkeypatch):
    import adapters.pollinations as pol
    from adapters.freestock import _ai_still

    def boom(*_a, **_k):
        raise OSError("down")
    monkeypatch.setattr(pol, "fetch_still", boom)
    assert _ai_still({"ai_prompt": "blue blood"}, tmp_path / "a.jpg", 1) is None


def test_ai_still_labels_source_and_terms(tmp_path, monkeypatch):
    import adapters.pollinations as pol
    from adapters.freestock import _ai_still
    import adapters.freestock as fs
    seen = []

    def fake(prompt, seed, dest, attempts):
        seen.append((prompt, attempts))
        dest.write_bytes(b"jpg")
    monkeypatch.setattr(pol, "fetch_still", fake)
    monkeypatch.setattr(fs, "AI_CACHE", tmp_path / "cache")
    hit = _ai_still({"ai_prompt": "blue blood in a vial"}, tmp_path / "a.jpg", 7)
    again = _ai_still({"ai_prompt": "blue blood in a vial"}, tmp_path / "b.jpg", 7)
    assert hit.source == "pollinations-flux" and hit.license == "provider-terms" and again is not None
    assert len(seen) == 1 and "blue blood in a vial" in seen[0][0] and seen[0][1] == 3  # second call came from the cache
    assert (tmp_path / "b.jpg").read_bytes() == b"jpg"


def test_crisp_clip_fills_frame_and_punches_in(tmp_path):
    import cv2
    import numpy as np
    from studio.visuals.frame import PUNCH_SCALE, cover_crop, crisp_clip, crisp_frame_scale

    wide = np.full((100, 300, 3), 90, dtype=np.uint8)
    assert cover_crop(wide, 54, 96).shape == (96, 54, 3)  # landscape stock fills 9:16, no bands
    assert crisp_frame_scale(0.5, 3.0, 0.06) < 1.1
    assert crisp_frame_scale(1.6, 3.0, 0.06) > PUNCH_SCALE  # jump cut halfway
    assert crisp_frame_scale(1.6, 1.8, 0.06) < 1.1          # short beats get no punch
    still = tmp_path / "s.jpg"
    cv2.imwrite(str(still), wide)
    crisp_clip(still, tmp_path / "c.mp4", 1.0, 54, 96, 10, "draft")
    assert (tmp_path / "c.mp4").stat().st_size > 0
