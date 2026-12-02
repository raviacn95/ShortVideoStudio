from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from short_video_pipeline.closed_loop import (
    Fix,
    RoundTripReport,
    apply_render_fixes,
    combined_score,
    improve,
    plan_render_fixes,
    roundtrip_check,
    snap_spec_cuts,
    suggest_pronunciation_fixes,
)
from short_video_pipeline.free_tier import FreeTierExceeded, PeriodicCounter
from short_video_pipeline.gemini_video_critic import (
    CriticIssue,
    CriticParseError,
    CriticReport,
    GeminiFrameCritic,
    parse_report,
    plan_review_times,
)
from short_video_pipeline.cinematic_engine_v2 import (
    AIDirectorAgent,
    CinematographerAgent,
    EditingDirectorAgent,
    FX_CRISIS_SHAKE,
    GRADE_CRISIS_RED,
    IndependentQADirectorAgent,
    ProductionPlan,
    ShotDirective,
)
from short_video_pipeline.hybrid_qa_critic import HybridVideoQACritic
from short_video_pipeline.speech_alignment import (
    TimedWord,
    align_script_to_asr,
    count_mid_word_splits,
    normalize_hindi_for_wer,
    snap_beat_subcuts_to_speech,
    snap_cuts_to_speech,
    tokenize,
    word_error_rate,
)


def test_periodic_counter_reserves_refunds_and_resets(tmp_path: Path):
    now_box = [datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)]
    c = PeriodicCounter(tmp_path / "c.json", cap=2, period="day_pt", now_fn=lambda: now_box[0])
    assert c.remaining() == 2
    c.reserve(1)
    c.reserve(1)
    assert c.remaining() == 0
    with pytest.raises(FreeTierExceeded):
        c.reserve(1)
    c.refund(1)
    assert c.remaining() == 1

    # Advance past midnight Pacific (10:00 UTC next day is 02:00 PST next day)
    now_box[0] = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
    assert c.used() == 0
    assert c.remaining() == 2


def test_speech_alignment_snaps_mid_word_cuts_to_pauses():
    words = [
        TimedWord("मई", 0.1, 0.7),
        TimedWord("2025।", 0.75, 1.85),
        TimedWord("मेघालय", 2.25, 3.15),
        TimedWord("खाई", 3.2, 4.1),
        TimedWord("में", 4.15, 4.6),
    ]
    # Unsnapped cut at 1.45 (inside "2025।") and 3.45 (inside "खाई")
    orig_cuts = [1.45, 3.45]
    assert count_mid_word_splits(orig_cuts, words) == 2

    snapped, shifts = snap_cuts_to_speech(orig_cuts, words, duration_s=6.0)
    assert len(shifts) == 2
    assert count_mid_word_splits(snapped, words) == 0


def test_snap_beat_subcuts_preserves_beat_sum_and_rule02_bounds():
    beat_durs = [8.5, 9.0]
    planned = [[4.25, 4.25], [3.0, 3.0, 3.0]]
    words = [
        TimedWord("पहला", 0.2, 1.0),
        TimedWord("वाक्य।", 1.1, 3.95),
        TimedWord("दूसरा", 4.4, 5.2),
        TimedWord("तीसरा।", 9.0, 11.2),
        TimedWord("चौथा", 11.6, 14.2),
        TimedWord("अंत।", 14.5, 17.2),
    ]
    snapped, shifts = snap_beat_subcuts_to_speech(beat_durs, planned, words)
    assert len(snapped) == 2
    assert round(sum(snapped[0]), 2) == pytest.approx(8.5, abs=0.02)
    assert round(sum(snapped[1]), 2) == pytest.approx(9.0, abs=0.02)
    for row in snapped:
        for d in row:
            assert 1.2 <= d <= 4.95
    assert len(shifts) >= 1


def test_devanagari_tokenize_wer_and_asr_alignment():
    tokens = tokenize("सीडीआर जांच: 17 दिन बाद खुला सच।")
    assert tokens == ["सीडीआर", "जांच", "17", "दिन", "बाद", "खुला", "सच"]
    assert word_error_rate(["क", "ख", "ग"], ["क", "ख", "ग"]) == 0.0
    assert word_error_rate(["क", "ख"], ["क", "घ"]) == pytest.approx(0.5)

    aligned = align_script_to_asr(
        "मई 2025 सोहरा खाई",
        [TimedWord("मई", 0.1, 0.5), TimedWord("खाई", 1.5, 2.0)],
        duration_s=2.2,
    )
    assert [w.text for w in aligned.words] == ["मई", "2025", "सोहरा", "खाई"]
    assert aligned.match_ratio == pytest.approx(0.5)


def test_gemini_critic_parsing_and_skip_without_key(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    critic = GeminiFrameCritic(api_key=None)
    # Bypass .env fallback in explicit no-key test
    critic.api_key = None
    rep = critic.review(tmp_path / "missing.mp4", {}, duration_s=30.0, work_dir=tmp_path)
    assert rep.skipped is True

    raw = """```json
    {"scores": {"hook_clarity": 9, "keyword_visibility": 8, "caption_quality": 9,
                "visual_text_match": 8, "payoff_delivery": 8, "pacing_variety": 7},
     "issues": [{"code": "LOW_QUALITY_FRAME", "severity": "medium", "timestamp_s": 72.1,
                 "detail": "dark police siren clip", "fix_hint": "brighten dark B-roll clip"}]}
    ```"""
    parsed = parse_report(raw, pass_score=6.5, model="test", frames_used=10)
    assert parsed.passed is True
    assert parsed.overall and parsed.overall > 8.0
    assert "LOW_QUALITY_FRAME" in parsed.issue_codes("medium")
    assert len(plan_review_times(103.0, 10)) == 10


def test_closed_loop_roundtrip_and_autofix_loop():
    script = "मई 2025 में सोहरा खाई में राजा की लाश मिली"
    rt = roundtrip_check(
        script,
        "dummy.wav",
        lambda _: [TimedWord(w, i * 0.3, i * 0.3 + 0.25) for i, w in enumerate(["मई", "2025", "में", "सोहरा", "खाई", "में", "राजा", "की", "लाश", "मिली"])],
        keyword_forms=("सोहरा", "राजा"),
    )
    assert rt.wer == 0.0
    assert rt.passed is True
    assert suggest_pronunciation_fixes(rt) == []

    spec = {
        "primary_keyword": "17 DAYS MISSING",
        "cut_times_s": [1.5, 4.0],
        "word_timings": [TimedWord("मई", 0.2, 1.3), TimedWord("2025", 1.35, 2.0)],
        "clip_brightness_lift": 0.0,
    }
    renders = {"count": 0}

    def fake_render(s):
        renders["count"] += 1
        return {
            "video_path": "fake.mp4",
            "duration_s": 90.0,
            "lift": s.get("clip_brightness_lift", 0.0),
        }

    def fake_audit(r):
        if r["lift"] < 0.05:
            return {
                "passed": True,
                "score": 88.0,
                "findings": [{"rule_id": "RULE-03", "severity": "warning", "message": "low", "fix_hint": "add interrupt"}],
            }
        return {"passed": True, "score": 97.0, "findings": []}

    def fake_critic(r):
        if r["lift"] < 0.05:
            return CriticReport(False, "", {"pacing_variety": 6.0}, 7.0, [CriticIssue("LOW_QUALITY_FRAME", "medium")], True)
        return CriticReport(False, "", {"pacing_variety": 9.0}, 9.0, [], True)

    res = improve(spec, render_fn=fake_render, audit_fn=fake_audit, critic_fn=fake_critic, max_rounds=1)
    assert res.best_round == 1
    assert res.best_score > res.history[0].score
    assert res.spec["clip_brightness_lift"] >= 0.08
    assert res.spec["force_pattern_interrupts"] is True


def test_hindi_number_wer_norm_qa_reconciliation_and_v2_metrics(tmp_path: Path):
    ref_n = normalize_hindi_for_wer("पृथ्वी से तीन लाख इक्कीस हज़ार किलोमीटर दूर ऑक्सीजन")
    hyp_n = normalize_hindi_for_wer("प्रित्वी से 3,21,000 किलोमितर दूर अक्सीजन")
    assert ref_n == hyp_n
    assert word_error_rate(ref_n, hyp_n) == 0.0

    # Dynamic per-cut captions & anti-repeat planning
    parts = EditingDirectorAgent.split_caption_per_cut("पहला भाग — दूसरा भाग — तीसरा भाग", 3)
    assert len(parts) == 3 and len(set(parts)) == 3
    fx, gr = CinematographerAgent.assign_fx_and_grade("hook", "HOOK", "photo", 0, "टैंक फट चुका था")
    assert fx == FX_CRISIS_SHAKE and gr == GRADE_CRISIS_RED

    # Hybrid QA reconciliation must deduct when mid_word_splits > 0 or full_asr_wer > 0.35
    beats = [{"beat_id": "beat_01", "act": "HOOK", "text": "तेज़ धमाका!", "evidence_score": 0.95}]
    cuts = [{"cut_id": "cut_01", "beat_id": "beat_01", "type": "photo", "duration_s": 2.0, "license": "public_domain", "confidence": 0.95, "pattern_interrupt": True}]
    qa_clean = HybridVideoQACritic.audit(beats, cuts, enforce_media_minimums=False, mid_word_splits=0, full_asr_wer=0.18)
    qa_dirty = HybridVideoQACritic.audit(beats, cuts, enforce_media_minimums=False, mid_word_splits=1, full_asr_wer=0.45)
    assert qa_clean.score > qa_dirty.score
    assert {f.rule_id for f in qa_dirty.findings} >= {"RULE-02B", "RULE-15"}

    # V2 Metrics Registry guarantees >= 150 metrics across 5 agents + per_beat + per_shot
    beats_11 = [(f"ACT{i}", f"Beat {i}") for i in range(11)]
    vis_11 = [(f"b{i}", [("photo", f"p{i}_a.jpg"), ("photo", f"p{i}_b.jpg")]) for i in range(11)]
    bmeta, notes, rep_cnt = AIDirectorAgent.plan_narrative_and_anti_repeat(beats_11, vis_11)
    assert rep_cnt == 0 and len(bmeta) == 11
    shots = [
        ShotDirective(
            cut_index=k, beat_idx=k // 2, beat_tag="t", cut_type="photo", src=f"p{k}.jpg",
            dur=2.5, caption_hi=f"cap_{k}", big_num=None, fx_mode=1, grade_mode=1, prog0=0.0, prog1=0.1, emotion="crisis",
        )
        for k in range(22)
    ]
    plan = ProductionPlan("job1", "Apollo 13", "history_survival", 55.0, bmeta, shots, 12, 0, [], notes)
    reg = IndependentQADirectorAgent.build_metrics_registry(
        plan, qa_clean, {"skipped": False, "scope": "full", "beats_audited": 11, "wer": 0.19, "keyword_heard": True, "mismatch_count": 3, "per_beat": []},
        None, {"total_wall_s": 140.0}, tmp_path / "missing.mp4", {1: 22}, {1: 22},
    )
    assert reg["flat_metric_count"] >= 150
    assert IndependentQADirectorAgent.count_flat_metrics(reg) >= 150
