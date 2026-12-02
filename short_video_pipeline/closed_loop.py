"""closed_loop.py - turn ShortVideoStudio QA checks from REPORTS into REPAIRS.

Closes the feedback loop inside the existing pipeline without duplicating social-caption
or QA-rule logic:
  1. Snap cuts onto spoken word-ends / pauses before rendering (`snap_cuts_to_speech` /
     `snap_beat_subcuts_to_speech`).
  2. Audit the finished render with `HybridVideoQACritic` (RULE-01..RULE-14) + optional local
     `faster-whisper` ASR round-trip check (RULE-27) + optional `GeminiFrameCritic`.
  3. Apply deterministic render repairs (`ADD_KEYWORD_CUE`, `INJECT_PATTERN_INTERRUPT`,
     `RAISE_CAPTION_ZONE`, `FORCE_SALIENCY_CROP`, `BRIGHTEN_DARK_CLIPS`) when flagged,
     and return the highest-scoring non-regressing version + actionable unresolved items.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import copy
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np

from .gemini_video_critic import CriticReport
from .hybrid_qa_critic import HybridVideoQACritic, QAFinding
from .speech_alignment import (
    TimedWord,
    coerce_timed_words,
    mismatched_words,
    normalize_hindi_for_wer,
    snap_cuts_to_speech,
    tokenize,
    word_error_rate,
)


def _contains_any(text: str, forms: Sequence[str]) -> bool:
    low = (text or "").casefold()
    norm_low = " ".join(normalize_hindi_for_wer(text or ""))
    return any((f.casefold() in low) or (" ".join(normalize_hindi_for_wer(f)) in norm_low) for f in forms if f)


# =========================================================================== round-trip ASR
@dataclass
class RoundTripReport:
    wer: float
    keyword_heard: bool
    mismatches: list[dict]
    passed: bool
    heard_text: str


def roundtrip_check(
    script_text: str,
    audio_or_video_path: str,
    transcribe_fn: Callable[[str], Sequence[TimedWord | Mapping[str, Any]]],
    keyword_forms: Sequence[str],
    *,
    max_wer: float = 0.25,
    normalize_numbers: bool = True,
) -> RoundTripReport:
    """Transcribe rendered narration/MP4 and compare against the spoken script."""
    asr = coerce_timed_words(transcribe_fn(str(audio_or_video_path)))
    raw_heard = " ".join(w.text for w in asr)
    if normalize_numbers:
        ref = normalize_hindi_for_wer(script_text)
        heard = normalize_hindi_for_wer(raw_heard)
    else:
        ref = tokenize(script_text)
        heard = tokenize(raw_heard)
    wer = word_error_rate(ref, heard)
    heard_text = " ".join(heard)
    keyword_heard = (
        _contains_any(raw_heard + " " + heard_text, keyword_forms) if any(keyword_forms) else True
    )
    return RoundTripReport(
        round(wer, 3),
        keyword_heard,
        mismatched_words(ref, heard),
        wer <= max_wer and keyword_heard,
        heard_text,
    )


_ASR_WORKER_MODEL: Any = None
_ASR_WORKER_LANG: str = "hi"


def _init_asr_worker(model_size: str, language: str, cpu_threads: int) -> None:
    global _ASR_WORKER_MODEL, _ASR_WORKER_LANG
    from faster_whisper import WhisperModel

    _ASR_WORKER_LANG = language
    try:
        _ASR_WORKER_MODEL = WhisperModel(
            model_size, device="cpu", compute_type="int8", cpu_threads=cpu_threads, local_files_only=True
        )
    except Exception:
        _ASR_WORKER_MODEL = WhisperModel(model_size, device="cpu", compute_type="int8", cpu_threads=cpu_threads)


def _run_asr_beat(item: tuple[int, str, str]) -> tuple[int, str, float, list[dict]]:
    idx, wav_path, ref_text = item
    audio = _decode_pcm_16k(wav_path)
    segs, _ = _ASR_WORKER_MODEL.transcribe(
        audio, language=_ASR_WORKER_LANG, beam_size=1, vad_filter=True, condition_on_previous_text=False, word_timestamps=False
    )
    heard_raw = " ".join(s.text.strip() for s in segs if s.text.strip())
    ref = normalize_hindi_for_wer(ref_text)
    heard = normalize_hindi_for_wer(heard_raw)
    return idx, heard_raw, round(word_error_rate(ref, heard), 3), mismatched_words(ref, heard)


def parallel_full_asr_check(
    beat_audio_paths: Sequence[str | Path],
    beat_texts: Sequence[str],
    keyword_forms: Sequence[str] = (),
    *,
    model_size: str = "medium",
    language: str = "hi",
    max_workers: int = 4,
    cpu_threads_per_worker: int = 3,
    max_wer: float = 0.30,
) -> dict[str, Any]:
    """Run complete beat-by-beat Whisper verification across all beats using isolated workers."""
    tasks = [(i, str(p), str(t)) for i, (p, t) in enumerate(zip(beat_audio_paths, beat_texts))]
    if not tasks:
        return {"skipped": True, "reason": "no beat audio paths"}

    workers = max(1, min(max_workers, len(tasks)))
    with ProcessPoolExecutor(
        max_workers=workers,
        initializer=_init_asr_worker,
        initargs=(model_size, language, cpu_threads_per_worker),
    ) as pool:
        results = sorted(pool.map(_run_asr_beat, tasks), key=lambda r: r[0])

    full_ref = normalize_hindi_for_wer(" ".join(beat_texts))
    full_heard_raw = " ".join(r[1] for r in results)
    full_heard = normalize_hindi_for_wer(full_heard_raw)
    total_wer = round(word_error_rate(full_ref, full_heard), 3)
    kw_heard = _contains_any(full_heard_raw + " " + " ".join(full_heard), keyword_forms) if any(keyword_forms) else True
    per_beat = [
        {"beat_idx": idx, "wer": bwer, "mismatch_count": len(mm), "heard_preview": htxt[:90]}
        for idx, htxt, bwer, mm in results
    ]
    return {
        "skipped": False,
        "scope": "full_all_beats_parallel",
        "beats_audited": len(results),
        "wer": total_wer,
        "keyword_heard": kw_heard,
        "passed": (total_wer <= max_wer and kw_heard),
        "mismatch_count": sum(len(r[3]) for r in results),
        "per_beat": per_beat,
    }


def roundtrip_finding(rt: RoundTripReport, max_wer: float = 0.25) -> QAFinding:
    problems = []
    if rt.wer > max_wer:
        problems.append(f"Round-trip WER {rt.wer:.0%} (limit {max_wer:.0%}).")
    if not rt.keyword_heard:
        problems.append("Recogniser did not hear the primary keyword.")
    status_ok = not problems
    return QAFinding(
        rule_id="RULE-27",
        severity="info" if status_ok else "warning",
        beat_id="narration",
        cut_index=None,
        timestamp_s=0.0,
        message=(
            " ".join(problems)
            if problems
            else f"Round-trip ASR WER {rt.wer:.0%}; primary keywords understood."
        ),
        fix_hint="" if status_ok else "Add Devanagari phonetic hints for mispronounced words.",
    )


def suggest_pronunciation_fixes(rt: RoundTripReport) -> list[dict]:
    """Unique (script word, what was heard) pairs to improve phonetic pronunciation scripts."""
    seen, out = set(), []
    for m in rt.mismatches:
        key = (m["ref"], m["heard"])
        if key not in seen:
            seen.add(key)
            out.append({"script_word": m["ref"], "heard": m["heard"]})
    return out


def _decode_pcm_16k(media_path: str | Path) -> np.ndarray:
    """Decode any audio/video stream via FFmpeg to mono float32 16kHz PCM.

    Avoids PyAV's `metadata_errors` incompatibility with newer wheels on Windows.
    """
    pcm = subprocess.check_output(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(media_path),
            "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-",
        ]
    )
    return np.frombuffer(pcm, dtype=np.float32)


def make_faster_whisper_transcriber(
    model_size: str = "medium",
    language: str = "hi",
    device: str = "cpu",
    compute_type: str = "int8",
    local_files_only: bool = True,
    cpu_threads: int = 6,
    word_timestamps: bool = False,
    max_seconds: float | None = None,
) -> Callable[[str], list[TimedWord]]:
    """Local offline recogniser backed by faster-whisper + FFmpeg PCM decode.

    Tuning defaults: `cpu_threads=6` (matches P-cores without E-core spin), `beam_size=1`,
    `vad_filter=True`, and `word_timestamps=False` (unless caller requests word timings)
    for >3x faster Hindi round-trip verification.
    """
    from faster_whisper import WhisperModel

    try:
        model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
            local_files_only=local_files_only,
        )
    except Exception:
        model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
        )

    def transcribe(path: str) -> list[TimedWord]:
        audio = _decode_pcm_16k(path)
        if max_seconds is not None and max_seconds > 0:
            audio = audio[: int(round(max_seconds * 16000))]
        segments, _ = model.transcribe(
            audio,
            language=language,
            beam_size=1,
            vad_filter=True,
            condition_on_previous_text=False,
            word_timestamps=word_timestamps,
        )
        if word_timestamps:
            return [
                TimedWord(w.word.strip(), float(w.start), float(w.end))
                for seg in segments
                for w in (seg.words or [])
                if w.word.strip()
            ]
        return [
            TimedWord(seg.text.strip(), float(seg.start), float(seg.end))
            for seg in segments
            if seg.text.strip()
        ]

    return transcribe


# =========================================================================== render fixes
@dataclass
class Fix:
    code: str
    detail: str
    needs_render: bool = False


def plan_render_fixes(
    qa_report: Mapping[str, Any],
    critic: CriticReport | None,
    spec: Mapping[str, Any],
) -> tuple[list[Fix], list[dict]]:
    """Convert HybridVideoQACritic + GeminiFrameCritic findings into deterministic fixes + manual items."""
    findings = qa_report.get("findings") or []
    error_rules = {f.get("rule_id") for f in findings if f.get("severity") == "error"}
    warn_rules = {f.get("rule_id") for f in findings if f.get("severity") == "warning"}
    all_bad = error_rules | warn_rules
    codes = critic.issue_codes("medium") if critic and not critic.skipped else set()

    fixes: list[Fix] = []
    unresolved: list[dict] = []

    if ("RULE-01" in all_bad or "KEYWORD_NOT_VISIBLE" in codes) and spec.get("primary_keyword"):
        fixes.append(Fix("ADD_KEYWORD_CUE", "show primary keyword cue in opening 0.0-1.5s", True))
    if "RULE-03" in warn_rules and not spec.get("force_pattern_interrupts"):
        fixes.append(Fix("INJECT_PATTERN_INTERRUPT", "add visual/audio pattern interrupt every 5-7s", True))
    if "CAPTION_UNSAFE_ZONE" in codes and int(spec.get("caption_y_max_px", 2840)) > 2560:
        fixes.append(Fix("RAISE_CAPTION_ZONE", "raise Devanagari caption box inside 9:16 safe zone", True))
    if "BORDER_LOOK" in codes and spec.get("reframe_mode") != "saliency_crop":
        fixes.append(Fix("FORCE_SALIENCY_CROP", "replace heavy border with saliency-centered 9:16 crop", True))
    if "LOW_QUALITY_FRAME" in codes and float(spec.get("clip_brightness_lift", 0.0)) < 0.06:
        fixes.append(Fix("BRIGHTEN_DARK_CLIPS", "lift dark B-roll clip exposure slightly", True))

    for f in findings:
        rid = f.get("rule_id")
        if f.get("severity") == "error" and rid not in {"RULE-01", "RULE-03"}:
            unresolved.append({"code": rid, "why": f.get("fix_hint") or f.get("message", "")})

    content_codes = {
        "HOOK_UNCLEAR",
        "CAPTION_SPELLING",
        "VISUAL_TEXT_MISMATCH",
        "PAYOFF_LATE",
        "WATERMARK",
        "FACE_CROPPED",
        "LOW_VISUAL_VARIETY",
    }
    if critic and not critic.skipped:
        for issue in critic.issues:
            if issue.code in content_codes and issue.severity in ("medium", "high"):
                unresolved.append(
                    {
                        "code": issue.code,
                        "why": issue.fix_hint or issue.detail,
                        "timestamp_s": issue.timestamp_s,
                    }
                )
    return fixes, unresolved


def apply_render_fixes(spec: Mapping[str, Any], fixes: Sequence[Fix]) -> dict:
    new = copy.deepcopy(dict(spec))
    for fix in fixes:
        if fix.code == "ADD_KEYWORD_CUE":
            kw = new["primary_keyword"]
            cues = [c for c in new.get("onscreen_cues", []) if c.get("text") != kw]
            new["onscreen_cues"] = [{"text": kw, "start": 0.0, "end": 1.8, "role": "keyword"}] + cues
        elif fix.code == "INJECT_PATTERN_INTERRUPT":
            new["force_pattern_interrupts"] = True
        elif fix.code == "RAISE_CAPTION_ZONE":
            new["caption_y_max_px"] = max(2400, int(new.get("caption_y_max_px", 2840)) - 120)
        elif fix.code == "FORCE_SALIENCY_CROP":
            new["reframe_mode"] = "saliency_crop"
        elif fix.code == "BRIGHTEN_DARK_CLIPS":
            new["clip_brightness_lift"] = round(float(new.get("clip_brightness_lift", 0.0)) + 0.08, 3)
    return new


def snap_spec_cuts(spec: Mapping[str, Any], *, duration_s: float | None = None) -> tuple[dict, list[dict]]:
    """Move planned cuts onto speech boundaries before rendering."""
    new = copy.deepcopy(dict(spec))
    cuts, shifts = snap_cuts_to_speech(
        new.get("cut_times_s", []),
        new.get("word_timings", []),
        duration_s=duration_s,
    )
    new["cut_times_s"] = cuts
    return new, shifts


def combined_score(qa_report: Mapping[str, Any], critic: CriticReport | None) -> float:
    """0-100 combined score: HybridVideoQACritic (75%) + GeminiFrameCritic (25% when available)."""
    det = float(qa_report.get("score", 0.0))
    if critic is not None and not critic.skipped and critic.overall is not None:
        return round(0.75 * det + 0.25 * critic.overall * 10.0, 2)
    return round(det, 2)


@dataclass
class RoundRecord:
    round: int
    score: float
    passed: bool
    errors: list[str]
    warnings: list[str]
    critic_overall: float | None
    rendered: bool
    fixes: list[str] = field(default_factory=list)


@dataclass
class LoopResult:
    best_round: int
    best_score: float
    spec: dict
    render: dict
    report: dict
    critic: CriticReport | None
    history: list[RoundRecord]
    unresolved: list[dict]
    cut_shifts: list[dict]

    def ledger_fields(self) -> dict:
        return {
            "loop_rounds": max(0, len(self.history) - 1),
            "loop_score_first": self.history[0].score if self.history else 0.0,
            "loop_score_best": self.best_score,
            "loop_passed": bool(self.report.get("passed")),
            "loop_unresolved": [u["code"] for u in self.unresolved],
            "loop_cuts_snapped": len(self.cut_shifts),
        }


def improve(
    spec: Mapping[str, Any],
    *,
    render_fn: Callable[[dict], dict],
    audit_fn: Callable[[dict], dict],
    critic_fn: Callable[[dict], CriticReport | None] | None = None,
    max_rounds: int = 1,
    target_score: float = 95.0,
    snap_cuts: bool = True,
    duration_s: float | None = None,
) -> LoopResult:
    """Snap cuts -> render -> Hybrid QA + optional Gemini/ASR -> apply render fixes -> keep best."""
    cur_spec = copy.deepcopy(dict(spec))
    cut_shifts: list[dict] = []
    if snap_cuts and cur_spec.get("cut_times_s") and cur_spec.get("word_timings"):
        cur_spec, cut_shifts = snap_spec_cuts(cur_spec, duration_s=duration_s)

    history: list[RoundRecord] = []
    best: dict | None = None
    for rnd in range(max_rounds + 1):
        render = render_fn(cur_spec)
        critic = critic_fn(render) if critic_fn else None
        report = audit_fn(render)
        score = combined_score(report, critic)
        findings = report.get("findings") or []
        errs = [f["rule_id"] for f in findings if f.get("severity") == "error"]
        warns = [f["rule_id"] for f in findings if f.get("severity") == "warning"]
        rec = RoundRecord(
            rnd,
            score,
            bool(report.get("passed")),
            errs,
            warns,
            critic.overall if critic and not critic.skipped else None,
            True,
        )
        history.append(rec)
        if best is None or score > best["score"]:
            best = {
                "round": rnd,
                "score": score,
                "spec": copy.deepcopy(cur_spec),
                "render": render,
                "report": report,
                "critic": critic,
            }
        if (report.get("passed") and score >= target_score) or rnd == max_rounds:
            break
        render_fixes, _ = plan_render_fixes(report, critic, cur_spec)
        rec.fixes = [f.code for f in render_fixes]
        if not render_fixes:
            break
        cur_spec = apply_render_fixes(cur_spec, render_fixes)

    assert best is not None
    _, unresolved = plan_render_fixes(best["report"], best["critic"], best["spec"])
    return LoopResult(
        best["round"],
        best["score"],
        best["spec"],
        best["render"],
        best["report"],
        best["critic"],
        history,
        unresolved,
        cut_shifts,
    )


def make_hybrid_audit_fn(
    *,
    enforce_media_minimums: bool = True,
    max_duration_s: float = 105.0,
    max_wer: float = 0.25,
) -> Callable[[dict], dict]:
    """Wrap HybridVideoQACritic.audit (+ optional RULE-27 roundtrip ASR) for closed_loop.improve()."""

    def audit(render: dict) -> dict:
        qa = HybridVideoQACritic.audit(
            render["beats"],
            render["cuts"],
            mp4_path=render.get("video_path"),
            enforce_media_minimums=enforce_media_minimums,
            max_duration_s=max_duration_s,
        )
        out = {
            "passed": qa.passed,
            "score": qa.score,
            "error_count": qa.error_count,
            "warning_count": qa.warning_count,
            "ffmpeg_verification": qa.ffmpeg_verification,
            "findings": [asdict(f) for f in qa.findings],
        }
        rt = render.get("roundtrip")
        if rt is not None:
            rtf = roundtrip_finding(rt, max_wer=max_wer)
            out["findings"].append(asdict(rtf))
            if rtf.severity == "warning":
                out["warning_count"] += 1
        return out

    return audit


def make_critic_fn(critic, work_dir: str | Path) -> Callable[[dict], CriticReport]:
    """critic_fn for improve(): wraps GeminiFrameCritic.review using the finished render."""

    def run(render: dict) -> CriticReport:
        context = {
            "primary_keyword": render.get("primary_keyword", ""),
            "hook_line": render.get("hook_line", ""),
            "narration": render.get("narration", ""),
            "captions": render.get("captions_text", ""),
        }
        return critic.review(
            render["video_path"],
            context,
            duration_s=float(render["duration_s"]),
            work_dir=work_dir,
        )

    return run
