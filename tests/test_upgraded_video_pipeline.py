from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from short_video_pipeline.ag_ui_events import AgUIEmitter
from short_video_pipeline.design_system import (
    TOKENS,
    ensure_safe_currency,
    export_design_tokens_json,
    load_font,
    render_big_number_card,
    render_financial_comparison_chart,
    sanitize_ascii_tag,
)
from short_video_pipeline.fastapi_engine import (
    HybridAuditRequest,
    PlannotatorFeedbackRequest,
    VaultExportRequest,
    app,
    get_design_tokens,
    get_ffmpeg_contracts,
    render_plannotator_page,
    run_hybrid_qa_audit,
    save_plannotator_feedback,
)
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract
from short_video_pipeline.hd_media_enhancer import hd_enhancer
from short_video_pipeline.hybrid_qa_critic import hybrid_qa_critic
from short_video_pipeline.plannotator import plannotator
from short_video_pipeline.storyline_studio.trend_radar import trend_radar
from short_video_pipeline.vault_and_ledger import LedgerEntry, VaultAndLedger
from short_video_pipeline.viral_hook_studio import (
    allocate_hook_cut_durations,
    build_multi_photo_collage_board,
    render_split_screen_hook_unit,
)


def _make_sample_video(path: Path, dur_s: float = 2.5, w: int = 1280, h: int = 720) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc=size={w}x{h}:rate=30:duration={dur_s}",
            "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=44100:duration={dur_s}",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", str(path),
        ],
        check=True,
    )


def test_ffmpeg_contract_probe_edit_verify(tmp_path: Path):
    src = tmp_path / "sample_16x9.mp4"
    _make_sample_video(src, dur_s=2.4, w=1280, h=720)

    # Machine-readable schema contract check
    contracts = ffmpeg_contract.export_tool_contracts()
    assert contracts["tool_count"] >= 8
    assert "probe_media" in contracts["tools"]
    assert "export_platform_preset" in contracts["tools"]

    # Probe
    p = ffmpeg_contract.probe_media(src)
    assert p.exists and p.width == 1280 and p.height == 720 and p.has_audio

    # Cut
    cut_p = ffmpeg_contract.cut_clip(src, tmp_path / "cut.mp4", 0.2, 2.0, lossless=False)
    assert ffmpeg_contract.probe_media(cut_p).duration_s <= 2.1

    # Reframe 9:16
    vert_p = ffmpeg_contract.reframe_9x16(cut_p, tmp_path / "vert.mp4", blur_bg=True)
    vp = ffmpeg_contract.probe_media(vert_p)
    assert (vp.width, vp.height) == (1080, 1920)

    # Karaoke ASS generation & burn
    ass_p = ffmpeg_contract.generate_karaoke_ass(
        [{"start_s": 0.1, "end_s": 1.5, "text": "लातूर पुलिस ने खोला 1 करोड़ का राज़"}],
        tmp_path / "kar.ass",
    )
    assert ass_p.exists() and "\\kf" in ass_p.read_text(encoding="utf-8")
    sub_p = ffmpeg_contract.burn_ass_subtitles(vert_p, ass_p, tmp_path / "subbed.mp4")
    assert sub_p.exists()

    # Loudness normalize + platform export + contact sheet + verify
    export_p = ffmpeg_contract.export_platform_preset(sub_p, tmp_path / "reels.mp4", platform="instagram_reels")
    sheet_p = ffmpeg_contract.generate_contact_sheet(export_p, tmp_path / "proof.jpg", cols=2, rows=2)
    assert sheet_p.exists() and sheet_p.stat().st_size > 2000

    ver = ffmpeg_contract.verify_deliverable(export_p, max_duration_s=105.0, min_duration_s=0.5)
    assert ver.passed, f"Verification failed: {ver.issues}"


def test_design_system_and_financial_chart(tmp_path: Path):
    tokens = export_design_tokens_json()
    assert tokens["tokens"]["safe_x_max"] == 930
    assert tokens["tokens"]["safe_y_max"] == 1480

    assert sanitize_ascii_tag("🚨 ALERT 🔥") == "ALERT"
    f_impact = load_font("C:/Windows/Fonts/impact.ttf", 64)
    # Must substitute RS when font lacks U+20B9 so PIL never draws tofu box
    safe_txt = ensure_safe_currency("₹1 CRORE PLOT", f_impact)
    assert "₹" not in safe_txt or safe_txt == "₹1 CRORE PLOT"

    big_card = render_big_number_card(
        tmp_path / "big_num.jpg",
        metric_text="₹1 CRORE",
        headline="INSURANCE MURDER PLOT",
        subline="57 LAKH DEBT vs 1 CRORE PAYOUT",
        tone="amber",
    )
    assert big_card.exists() and big_card.stat().st_size > 5000

    chart = render_financial_comparison_chart(
        tmp_path / "chart.jpg",
        title="DEBT VS INSURANCE PAYOUT",
        unit="LAKH RUPEES",
        bars=[
            {"label": "Loan Debt", "value": 57, "display": "RS 57L", "tone": "amber"},
            {"label": "Insurance Claim", "value": 100, "display": "RS 100L", "tone": "danger"},
        ],
    )
    assert chart.exists() and chart.stat().st_size > 5000


def test_trend_radar_convergence_and_niche():
    items = [
        {
            "title": "Latur fake death Rs 1 crore insurance murder cracked by SMS",
            "platform": "google_news",
            "score": 240.0,
            "url": "https://example.com/news1",
            "take": "Loksatta: Accused sent SMS after staging car burn",
        },
        {
            "title": "Fake death Rs 1 crore insurance murder Latur police arrest",
            "platform": "reddit/r/india",
            "score": 450.0,
            "url": "https://reddit.com/r/india/123",
            "take": "r/india: Cyber trace caught accused in Vijaydurg",
        },
        {
            "title": "Will Polymarket event resolve YES this month?",
            "platform": "polymarket",
            "score": 300.0,
            "url": "https://polymarket.com/event/test",
            "take": "Polymarket ($180,000 24h vol, YES 68.0%): test",
            "polymarket_odds": "YES 68.0%",
        },
    ]
    clustered = trend_radar.cluster_and_score(items, limit=5)
    assert len(clustered) == 2
    top = clustered[0]
    assert top.convergence_flag is True
    assert len(top.platforms) == 2
    assert top.niche_hint == "investigative_crime_hindi"


def test_hybrid_qa_critic_detects_and_passes():
    good_beats = [
        {"beat_id": "b0", "act": "HOOK", "narration": "एक मैसेज ने खोल दी सौ करोड़ की साज़िश!", "caption": "एक गुप्त मैसेज से खुला राज़", "duration_s": 3.5},
        {"beat_id": "b1", "act": "SETUP", "narration": "लातूर पुलिस को जली हुई कार में कड़ा मिला।", "caption": "लातूर में जली कार", "duration_s": 4.0},
        {"beat_id": "b2", "act": "TENSION", "narration": "कर्ज़ सतावन लाख का था और प्लान एक करोड़ का।", "caption": "57 लाख का भारी कर्ज़", "duration_s": 4.2},
        {"beat_id": "b3", "act": "TURN", "narration": "साइबर सेल ने नया नंबर विजयदुर्ग में ट्रेस किया।", "caption": "विजयदुर्ग में मिली लोकेशन", "duration_s": 4.0},
        {"beat_id": "b4", "act": "PAYOFF_LOOP", "narration": "गिरफ्तारी के बाद साबित हुआ कि मुर्दा जिंदा था।", "caption": "गिरफ्तार हुआ आरोपी", "duration_s": 3.8},
    ]
    good_cuts = []
    for i in range(7):
        good_cuts.append({
            "cut_index": i, "beat_id": f"b{i % 5}", "type": "photo",
            "src": f"press_{i:02d}.jpg", "duration_s": 3.2,
            "license": "press_editorial", "attribution": "Loksatta",
            "confidence": 0.92, "pattern_interrupt": (i % 2 == 0),
        })
    for i in range(2):
        good_cuts.append({
            "cut_index": 7 + i, "beat_id": "b2", "type": "video_clip",
            "src": f"clip_{i}.mp4", "duration_s": 3.0,
            "license": "mixkit_free", "badge": "DRAMATIZATION • B-ROLL",
            "pattern_interrupt": True,
        })
    for i in range(4):
        good_cuts.append({
            "cut_index": 9 + i, "beat_id": f"b{i}", "type": "graphic",
            "src": f"gfx_{i}.png", "duration_s": 3.0,
            "license": "procedural", "pattern_interrupt": True,
        })

    ok_rep = hybrid_qa_critic.audit(good_beats, good_cuts, enforce_media_minimums=True)
    assert ok_rep.passed, f"Expected pass, got errors: {ok_rep.findings}"
    assert "DELEGATE SEMANTIC REVIEW" in ok_rep.delegate_prompt

    bad_beats = [{"beat_id": "b0", "act": "FLAT", "narration": "Welcome to episode 1. 🚨 CCTV SMS!", "overlay_text": "🚨 BAD", "bbox": [0, 0, 990, 1700], "duration_s": 3.0}]
    bad_cuts = [{"cut_index": 0, "beat_id": "b0", "type": "photo", "src": "p.jpg", "duration_s": 6.5, "license": "unknown", "confidence": 0.5}]
    bad_rep = hybrid_qa_critic.audit(bad_beats, bad_cuts, enforce_media_minimums=True)
    assert not bad_rep.passed
    rules = {f.rule_id for f in bad_rep.findings}
    assert {"RULE-01", "RULE-02", "RULE-05", "RULE-06", "RULE-07", "RULE-08", "RULE-11"}.issubset(rules)


def test_plannotator_agui_vault_and_fastapi(tmp_path: Path):
    # AG-UI emitter
    emitter = AgUIEmitter("test_job_01", runs_root=tmp_path / "runs")
    emitter.run_started("Latur Case")
    emitter.step_started("tts")
    emitter.step_finished("tts", duration_s=97.3)
    emitter.run_finished()
    events = AgUIEmitter.read_events("test_job_01", runs_root=tmp_path / "runs")
    assert [e["type"] for e in events] == ["RUN_STARTED", "STEP_STARTED", "STEP_FINISHED", "RUN_FINISHED"]

    # Plannotator HTML
    beats = [{"beat_id": "b0", "act": "HOOK", "narration": "Hook line", "caption": "HOOK CAP", "duration_s": 3.5}]
    html_file = plannotator.write_plannotator_html(tmp_path / "plan.html", "test_job_01", "Latur Case", beats)
    assert html_file.exists() and "Build Agent Feedback JSON" in html_file.read_text(encoding="utf-8")

    # Vault & Ledger
    vl = VaultAndLedger(vault_root=tmp_path / "vault")
    v_paths = vl.export_obsidian_case("latur_2025", "Latur 1Cr Case", "investigative_crime_hindi", beats, ["Loksatta", "NDTV"], {"mp4": "out.mp4"}, 96.5)
    canvas = json.loads(v_paths["canvas"].read_text(encoding="utf-8"))
    assert len(canvas["nodes"]) >= 3 and len(canvas["edges"]) >= 2
    led = vl.record_ledger_entry(LedgerEntry("latur_2025", "Latur 1Cr Case", "investigative_crime_hindi", 98.7, 26, 13, 4, 96.5, -14.0, 26.0, 0, 1012405, "Latur.mp4"))
    with led["ledger_csv"].open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1 and rows[0]["case_id"] == "latur_2025"

    # FastAPI route registration & direct handler verification
    routes = {getattr(r, "path", "") for r in app.routes}
    assert {
        "/api/v1/ffmpeg/contracts",
        "/api/v1/ffmpeg/probe",
        "/api/v1/design/tokens",
        "/api/v1/trends/live",
        "/api/v1/qa/hybrid-audit",
        "/api/v1/plannotator/render",
        "/api/v1/plannotator/feedback",
        "/api/v1/vault/export",
        "/api/v1/jobs/{job_id}/events",
    }.issubset(routes)

    assert get_design_tokens()["tokens"]["canvas_h"] == 1920
    assert get_ffmpeg_contracts()["tool_count"] >= 8
    qa_res = run_hybrid_qa_audit(HybridAuditRequest(beats=beats, cuts=[], enforce_media_minimums=False))
    assert "score" in qa_res
    pl_html = render_plannotator_page(HybridAuditRequest(beats=beats, cuts=[]))
    assert "PLANNOTATOR" in pl_html.body.decode("utf-8")
    fb_res = save_plannotator_feedback(
        PlannotatorFeedbackRequest(job_id="test_job_01", annotations=[{"beat_id": "b0", "action": "approve", "note": "sharp"}])
    )
    assert fb_res["status"] == "saved"
    Path(fb_res["feedback_path"]).unlink(missing_ok=True)


def test_viral_hook_studio_collage_and_split_screen(tmp_path: Path):
    from PIL import Image

    durs = allocate_hook_cut_durations(12.85, 5, front_target_s=1.65)
    assert len(durs) == 5
    assert abs(sum(durs) - 12.85) < 0.01
    assert sum(durs[:3]) <= 5.1

    p1 = tmp_path / "p1.jpg"
    p2 = tmp_path / "p2.jpg"
    p3 = tmp_path / "p3.jpg"
    Image.new("RGB", (640, 480), (180, 40, 40)).save(p1)
    Image.new("RGB", (640, 480), (40, 120, 180)).save(p2)
    Image.new("RGB", (640, 480), (200, 150, 40)).save(p3)

    collage = build_multi_photo_collage_board(
        tmp_path / "collage.jpg",
        photos=[
            {"path": p1, "label": "SCENE"},
            {"path": p2, "label": "ACCUSED"},
            {"path": p3, "label": "CLUE"},
        ],
    )
    assert collage.exists() and collage.stat().st_size > 5000

    src_clip = tmp_path / "fire.mp4"
    _make_sample_video(src_clip, dur_s=2.0, w=640, h=360)
    ov = tmp_path / "ov.png"
    Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)).save(ov)
    split_mp4 = render_split_screen_hook_unit(src_clip, p1, ov, tmp_path / "split.mp4", duration_s=1.5, seek_s=0.1)
    probe = ffmpeg_contract.probe_media(split_mp4)
    assert probe.exists and (probe.width, probe.height) == (1080, 1920)


def test_hd_media_enhancer_and_strict_qa_gate(tmp_path: Path):
    from PIL import Image

    # Sub-HD landscape image (640x360 -> 9:16 crop is only 202x360) must be blocked by QA RULE-13
    sub_img = tmp_path / "low_res.jpg"
    Image.new("RGB", (640, 360), (90, 120, 160)).save(sub_img, quality=75)
    chk_low = hd_enhancer.check_image_hd(sub_img)
    assert not chk_low.is_hd

    beats = [{"beat_id": "b0", "act": "HOOK", "narration": "Hook line", "caption": "HOOK", "duration_s": 3.0}]
    bad_rep = hybrid_qa_critic.audit(
        beats,
        cuts=[{"cut_index": 0, "beat_id": "b0", "type": "photo", "src": str(sub_img), "duration_s": 1.6, "license": "cc0", "confidence": 0.95}],
        enforce_media_minimums=False,
    )
    assert not bad_rep.passed
    assert any(f.rule_id == "RULE-13" for f in bad_rep.findings)

    # Restore via Real-ESRGAN compact + CAS -> must meet true 9:16 HD and pass RULE-13
    hd_img = hd_enhancer.ensure_hd_image(sub_img, out_path=tmp_path / "restored_hd.jpg", min_height=2000)
    chk_hi = hd_enhancer.check_image_hd(hd_img)
    assert chk_hi.is_hd and chk_hi.effective_9x16_w >= 1078 and chk_hi.effective_9x16_h >= 1918

    # Restore sub-HD 16:9 720p video clip -> must yield native 1080x1920 HD vertical MP4
    sub_vid = tmp_path / "low_clip.mp4"
    _make_sample_video(sub_vid, dur_s=0.6, w=1280, h=720)
    assert not hd_enhancer.check_video_hd(sub_vid).is_hd
    hd_vid = hd_enhancer.ensure_hd_video_clip(sub_vid, out_clip=tmp_path / "clip_hd.mp4", target_w=1080, target_h=1920, max_seconds=0.5)
    chk_vid = hd_enhancer.check_video_hd(hd_vid)
    assert chk_vid.is_hd and chk_vid.width == 1080 and chk_vid.height == 1920


def test_crime_reporter_voice_engine_clauses_and_qa():
    from short_video_pipeline.voice.crime_reporter_voice_engine import crime_reporter_voice

    clauses = crime_reporter_voice.split_crime_clauses(
        "लातूर में कार जली — तभी मुर्दे ने एक मैसेज भेजा!",
        beat_role="hook",
        default_pause_s=0.26,
    )
    assert len(clauses) == 2
    assert clauses[0].role == "cold_open"
    assert clauses[1].role == "twist"
    assert clauses[1].pause_before_s >= 0.25

    eq = crime_reporter_voice.broadcast_eq_filter_chain()
    assert "asetrate" not in eq and "loudnorm=I=-14" in eq

    # QA RULE-14 detects overly rushed voiceover (> 195 WPM)
    rushed_beats = [{"beat_id": "b0", "act": "HOOK", "narration": "word " * 25, "caption": "FAST", "duration_s": 4.0}]
    rep = hybrid_qa_critic.audit(rushed_beats, cuts=[], enforce_media_minimums=False)
    assert any(f.rule_id == "RULE-14" for f in rep.findings)


def test_indian_voice_engine_normalization_clauses_and_ass(tmp_path: Path):
    from short_video_pipeline.voice.indian_voice_engine import (
        _make_silence_wav,
        _probe_wav_duration,
        export_word_timings_ass,
        normalize_indian_text,
        split_into_clauses,
    )

    sil = _make_silence_wav(280, tmp_path / "sil.wav")
    assert abs(_probe_wav_duration(sil) - 0.28) < 0.01

    norm = normalize_indian_text("ISRO और FIR के ₹100 केस और ₹1 करोड़ में SMS — तभी सच्चाई खुली।", lang="hi")
    assert "इसरो" in norm and "एफ आई आर" in norm and "रुपये" in norm and "1 करोड़ रुपये" in norm and "एस एम एस" in norm

    clauses = split_into_clauses(norm, is_hook=True, style="crime_reporter", lang="hi")
    assert len(clauses) == 2
    assert clauses[0].rate == "+5%" and clauses[0].pitch == "-2Hz"
    assert clauses[1].rate == "-6%" and clauses[1].pitch == "-4Hz"

    from short_video_pipeline.voice.indian_voice_engine import get_vocal_eq_chain
    b_clauses = split_into_clauses(norm, is_hook=True, style="hrithik_baritone", lang="hi")
    assert b_clauses[0].rate == "-2%" and b_clauses[0].pitch == "-4Hz"
    assert b_clauses[1].rate == "-9%" and b_clauses[1].pitch == "-8Hz"
    assert b_clauses[0].pause_after_ms == 310
    assert "equalizer=f=125" in get_vocal_eq_chain("hrithik_baritone")

    ass_out = export_word_timings_ass(
        [
            {"text": "इसरो", "start_s": 0.0, "end_s": 0.45},
            {"text": "मिशन", "start_s": 0.45, "end_s": 0.90},
        ],
        tmp_path / "words.ass",
    )
    assert ass_out.exists()
    content = ass_out.read_text(encoding="utf-8")
    assert "\\kf45" in content and "PlayResY: 1920" in content


def test_strict_rv_audio_no_fallbacks(tmp_path: Path, monkeypatch):
    import pytest
    from short_video_pipeline.config import BeatSpec, PipelineConfig
    from short_video_pipeline.storyline_studio.style_skill_library import STYLE_PRESETS
    from short_video_pipeline.voice.indian_voice_engine import build_indian_voice_track
    from short_video_pipeline import voice_engine

    assert all(p.voice_profile == "rv_audio" for p in STYLE_PRESETS.values())

    cfg = PipelineConfig(topic="Test Strict RV", job_id="strict_rv_test", workspace_dir=tmp_path / "ws")
    assert cfg.voicestudio_voice_id == "rv_audio"
    assert cfg.strict_rv_voice_only is True

    with pytest.raises(RuntimeError, match="Strict Rv Audio"):
        build_indian_voice_track(["टेस्ट"], tmp_path / "e1", engine="edge_tts")

    with pytest.raises(RuntimeError, match="Strict Rv Audio"):
        build_indian_voice_track(["टेस्ट"], tmp_path / "e2", engine="voicestudio", vs_voice="other_voice")

    # Ensure synthesize_beats fails closed rather than falling back to edge-tts or generic voicestudio
    monkeypatch.setattr(voice_engine, "_synth_rv_fast_batch", lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(voice_engine, "_synth_edge_fallback", lambda *_a, **_k: pytest.fail("Generic fallback must never run"))
    beats = [BeatSpec(beat_id="b1", narration_hi="टेस्ट", search_queries=["test"])]
    with pytest.raises(RuntimeError, match="Strict Rv Audio"):
        voice_engine.synthesize_beats(beats, cfg)





