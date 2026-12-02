"""
hybrid_qa_critic.py — Hybrid Deterministic + Agent Video QA Critic (open-code-review pattern)
=============================================================================================
Inspired by `alibaba/open-code-review`:
1. Deterministic Pipeline Ruleset: fast, zero-token, line/beat-level diagnostics
   enforcing all ShortVideoStudio AGENTS.md rules (0-1.5s hook, <=5s cuts, pattern
   interrupts, loop closure, 9:16 safe zones, zero-emoji/tofu, 7-10 photos + >=2 video
   clips, license/reenactment disclosure, >=0.85 evidence score, anti-slop, phonetic TTS,
   story arc structure, and post-render FFmpeg LUFS/res/drift verification).
2. Delegate Review Bundle: emits a compact (<1.5k char) structured prompt containing
   only high-signal context and failing beats so an LLM/agent can do deep semantic
   critique without wasting 450k context tokens.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
import re
from typing import Any, Optional, Sequence

from short_video_pipeline.anti_slop_critic import AI_SLOP_PHRASES
from short_video_pipeline.design_system import EMOJI_RE, TOKENS
from short_video_pipeline.ffmpeg_contract import VerificationReport, ffmpeg_contract
from short_video_pipeline.hd_media_enhancer import hd_enhancer


RAW_ACRONYM_RE = re.compile(r"\b(PSI|FIR|CCTV|SMS|SIM|DNA|GPS|API|PDF)\b")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
TITLE_CARD_RE = re.compile(r"^(welcome to|episode\s*\d+|intro:|logo\b)", re.IGNORECASE)
DISCLOSURE_RE = re.compile(r"(REENACTMENT|DRAMATIZATION|B-ROLL|ILLUSTRATION|SIMULATED)", re.IGNORECASE)


@dataclass
class QAFinding:
    rule_id: str
    severity: str  # "error" | "warning" | "info"
    beat_id: str
    cut_index: Optional[int]
    timestamp_s: float
    message: str
    fix_hint: str


@dataclass
class HybridQAReport:
    passed: bool
    score: float
    error_count: int
    warning_count: int
    total_duration_s: float
    cut_count: int
    unique_photo_count: int
    video_clip_count: int
    graphic_count: int
    photo_ratio_pct: float
    findings: list[QAFinding] = field(default_factory=list)
    ffmpeg_verification: Optional[dict[str, Any]] = None
    delegate_prompt: str = ""


class HybridVideoQACritic:
    @staticmethod
    def audit(
        beats: Sequence[dict[str, Any]],
        cuts: Sequence[dict[str, Any]] = (),
        mp4_path: Optional[str | Path] = None,
        enforce_media_minimums: bool = True,
        max_duration_s: float = 105.0,
        mid_word_splits: int = 0,
        full_asr_wer: Optional[float] = None,
    ) -> HybridQAReport:
        """
        Audits a storyboard/beat list + cut list (+ optional rendered MP4).
        Beat dict shape: {beat_id, act, narration, caption, duration_s, ssml_narration?, bbox?}
        Cut dict shape:  {cut_index, beat_id, type ("photo"|"video_clip"|"graphic"), src, duration_s,
                          license, attribution?, confidence?, badge?, pattern_interrupt?}
        """
        findings: list[QAFinding] = []
        if not beats:
            findings.append(QAFinding(
                "RULE-00", "error", "none", None, 0.0,
                "Empty beats list; cannot audit video.",
                "Provide 5-12 structured narrative beats.",
            ))
            return HybridQAReport(False, 0.0, 1, 0, 0.0, 0, 0, 0, 0, 0.0, findings)

        # --- RULE-01: Immediate Hook (0.0-1.5s) ---
        b0 = beats[0]
        b0_id = str(b0.get("beat_id", "beat_00"))
        b0_narr = str(b0.get("narration") or b0.get("narration_hi") or "")
        if TITLE_CARD_RE.search(b0_narr.strip()):
            findings.append(QAFinding(
                "RULE-01", "error", b0_id, 0, 0.0,
                "Opening beat starts with title card / intro filler instead of immediate hook.",
                "Lead in 0.0-1.5s with cold-open visual + shocking number/question.",
            ))
        b0_words = len(b0_narr.split())
        if b0_words > 28:
            findings.append(QAFinding(
                "RULE-01", "warning", b0_id, 0, 0.0,
                f"Opening hook has {b0_words} words (>28), delaying 1.5s hook impact.",
                "Tighten opening sentence to 10-22 punchy words.",
            ))
        if cuts:
            first_cut_dur = float(cuts[0].get("duration_s") or cuts[0].get("dur") or 0.0)
            if first_cut_dur > 2.5:
                findings.append(QAFinding(
                    "RULE-01", "warning", b0_id, 0, 0.0,
                    f"Opening cut runs {first_cut_dur:.2f}s (>2.5s) — too static for 0-4s swipe window.",
                    "Use allocate_hook_cut_durations + multi-photo collage + live split-screen inside first 5s (<=1.8s/cut).",
                ))

        # --- RULE-04: Loop Ending ---
        b_last = beats[-1]
        b_last_id = str(b_last.get("beat_id", f"beat_{len(beats)-1}"))
        last_act = str(b_last.get("act", "")).upper()
        b_last_narr = str(b_last.get("narration") or b_last.get("narration_hi") or "")
        if "LOOP" not in last_act and not any(
            tok in b_last_narr.lower() for tok in ("?", "यही", "वही", "पहले", "शुरू", "again", "back")
        ):
            findings.append(QAFinding(
                "RULE-04", "warning", b_last_id, None, sum(float(b.get("duration_s", 0)) for b in beats[:-1]),
                "Final beat is not clearly tagged or phrased as a seamless loop back to Hook.",
                "Tag final beat act='LOOP' and bridge last clause back to opening hook.",
            ))

        # --- RULE-11: Story Arc Progression ---
        acts = {str(b.get("act", "")).upper() for b in beats if b.get("act")}
        if acts and len(acts) < 3:
            findings.append(QAFinding(
                "RULE-11", "error", "arc", None, 0.0,
                f"Flat story arc detected (only {len(acts)} act stages: {sorted(acts)}).",
                "Structure script across HOOK -> SETUP/TENSION -> TURN/REVEAL -> PAYOFF/LOOP.",
            ))

        # --- Per-Beat Checks (RULE-05, RULE-06, RULE-09, RULE-10) ---
        cursor_t = 0.0
        for idx, b in enumerate(beats):
            bid = str(b.get("beat_id", f"beat_{idx:02d}"))
            narr = str(b.get("narration") or b.get("narration_hi") or "")
            ssml = str(b.get("ssml_narration") or narr)
            cap = str(b.get("caption") or "")
            overlay_text = str(b.get("overlay_text") or cap)
            dur = float(b.get("duration_s") or b.get("target_duration_s") or 4.0)

            # Safe zone bbox if supplied
            bbox = b.get("bbox")
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                x0, y0, x1, y1 = bbox
                if x1 > TOKENS.safe_x_max or y1 > TOKENS.safe_y_max or y0 < 0 or x0 < 0:
                    findings.append(QAFinding(
                        "RULE-05", "error", bid, None, round(cursor_t, 2),
                        f"Element bbox {(x0, y0, x1, y1)} violates 9:16 safe zone (x<={TOKENS.safe_x_max}, y<={TOKENS.safe_y_max}).",
                        "Keep caption/UI inside x=70..930 and y=90..1480.",
                    ))
            if len(cap) > 68:
                findings.append(QAFinding(
                    "RULE-05", "warning", bid, None, round(cursor_t, 2),
                    f"Caption card has {len(cap)} chars (>68), risking overflow past 880px width.",
                    "Split or condense caption <= 55-68 chars inside y=1200..1480.",
                ))

            # Emoji / tofu check in PIL overlays
            if EMOJI_RE.search(overlay_text):
                findings.append(QAFinding(
                    "RULE-06", "error", bid, None, round(cursor_t, 2),
                    "Unicode emoji detected in overlay/caption text (causes PIL tofu boxes).",
                    "Replace emoji with ASCII bracket tag e.g. [ EVIDENCE ] and vector dot.",
                ))

            # Anti-slop phrase detection
            low_narr = narr.lower()
            for slop in AI_SLOP_PHRASES:
                if slop in low_narr:
                    findings.append(QAFinding(
                        "RULE-09", "warning", bid, None, round(cursor_t, 2),
                        f"AI-slop phrasing '{slop}' found in narration.",
                        "Rewrite with direct documentary specificity and active verbs.",
                    ))

            # Phoneticization check for Devanagari + raw English acronyms in SSML/narration
            if DEVANAGARI_RE.search(ssml) and RAW_ACRONYM_RE.search(ssml):
                found_acr = sorted(set(RAW_ACRONYM_RE.findall(ssml)))
                findings.append(QAFinding(
                    "RULE-10", "warning", bid, None, round(cursor_t, 2),
                    f"Unphoneticized acronym(s) {found_acr} inside Hindi TTS text.",
                    "Phoneticize acronyms (e.g. एफ-आई-आर, पी-एस-आई, एस-एम-एस) in ssml_narration.",
                ))

            # --- RULE-14: Crime Reporter Vocal Cadence Check (WPM) ---
            n_words = len(narr.split())
            if dur >= 1.5 and n_words >= 8:
                wpm = (n_words / dur) * 60.0
                if wpm > 195.0:
                    findings.append(QAFinding(
                        "RULE-14", "warning", bid, None, round(cursor_t, 2),
                        f"Narration rushed ({wpm:.0f} WPM > 195); loses authoritative crime-reporter cadence.",
                        "Use CrimeReporterVoiceEngine (-3Hz..+2% rate + 250ms twist pauses).",
                    ))

            cursor_t += dur

        # --- Per-Cut Checks (RULE-02, RULE-03, RULE-07, RULE-08) ---
        cut_count = len(cuts)
        unique_photos: set[str] = set()
        video_clip_count = 0
        graphic_count = 0
        cut_t = 0.0
        last_interrupt_t = 0.0

        for c_idx, c in enumerate(cuts):
            ctype = str(c.get("type", "unknown"))
            cdur = float(c.get("duration_s") or c.get("dur") or 0.0)
            cbid = str(c.get("beat_id", f"cut_{c_idx:02d}"))
            csrc = str(c.get("src", ""))

            if cdur > 5.0 or cdur < 0.8:
                findings.append(QAFinding(
                    "RULE-02", "error", cbid, c_idx, round(cut_t, 2),
                    f"Cut '{csrc}' duration {cdur:.2f}s violates [0.8s, 5.0s] pacing limit.",
                    "Split beat into dual sub-shots (_a wide, _b macro) each <= 5.0s.",
                ))

            if c.get("pattern_interrupt"):
                last_interrupt_t = cut_t
            elif (cut_t - last_interrupt_t) > 7.5 and cut_t > 7.5:
                findings.append(QAFinding(
                    "RULE-03", "warning", cbid, c_idx, round(cut_t, 2),
                    f"No pattern interrupt marked for {cut_t - last_interrupt_t:.1f}s (>7s retention limit).",
                    "Add punch_zoom, SFX whoosh, CRT flash, or graphic reveal every 5-7s.",
                ))
                last_interrupt_t = cut_t

            if ctype == "photo":
                unique_photos.add(csrc)
            elif ctype == "video_clip":
                video_clip_count += 1
                badge = str(c.get("badge") or csrc)
                if not DISCLOSURE_RE.search(badge):
                    findings.append(QAFinding(
                        "RULE-08", "warning", cbid, c_idx, round(cut_t, 2),
                        f"Video B-roll clip '{csrc}' lacks explicit B-ROLL / DRAMATIZATION / REENACTMENT badge.",
                        "Badge dramatized clips cleanly so real news photos remain distinct.",
                    ))
            elif ctype == "graphic":
                graphic_count += 1

            conf = c.get("confidence")
            if conf is not None and float(conf) < 0.85 and ctype == "photo":
                findings.append(QAFinding(
                    "RULE-08", "error", cbid, c_idx, round(cut_t, 2),
                    f"Verified photo '{csrc}' confidence {float(conf):.2f} < 0.85 evidence threshold.",
                    "Replace with higher-confidence primary source reporting photo.",
                ))

            lic = str(c.get("license") or "")
            if ctype in ("photo", "video_clip") and lic:
                if lic not in ("public_domain", "cc0", "cc_by", "press_editorial", "mixkit_free"):
                    findings.append(QAFinding(
                        "RULE-08", "error", cbid, c_idx, round(cut_t, 2),
                        f"Unsupported license '{lic}' on asset '{csrc}'.",
                        "Use verified press_editorial, public_domain, cc0, cc_by, or mixkit_free.",
                    ))
                if lic in ("cc_by", "press_editorial") and not str(c.get("attribution") or "").strip():
                    findings.append(QAFinding(
                        "RULE-08", "error", cbid, c_idx, round(cut_t, 2),
                        f"Missing attribution for {lic} asset '{csrc}'.",
                        "Populate attribution field with publisher/domain/author.",
                    ))

            # --- RULE-13: Non-Negotiable True 9:16 HD Gate ---
            if ctype in ("photo", "video_clip") and csrc:
                asset_p = Path(csrc)
                if asset_p.exists():
                    hd_chk = hd_enhancer.check_image_hd(asset_p) if ctype == "photo" else hd_enhancer.check_video_hd(asset_p)
                    if not hd_chk.is_hd:
                        findings.append(QAFinding(
                            "RULE-13", "error", cbid, c_idx, round(cut_t, 2),
                            f"Non-HD {ctype} asset '{asset_p.name}': {hd_chk.reason}",
                            "Run hd_enhancer.ensure_hd_image / ensure_hd_video_clip before rendering.",
                        ))
                photo_src = str(c.get("photo_src") or "")
                if photo_src and Path(photo_src).exists():
                    ph_chk = hd_enhancer.check_image_hd(photo_src)
                    if not ph_chk.is_hd:
                        findings.append(QAFinding(
                            "RULE-13", "error", cbid, c_idx, round(cut_t, 2),
                            f"Non-HD split photo '{Path(photo_src).name}': {ph_chk.reason}",
                            "Run hd_enhancer.ensure_hd_image on split_hook photo_src.",
                        ))

            cut_t += cdur

        total_dur = round(cut_t if cuts else cursor_t, 2)
        if total_dur > max_duration_s:
            findings.append(QAFinding(
                "RULE-02", "error", "timeline", None, total_dur,
                f"Total duration {total_dur:.2f}s exceeds max {max_duration_s:.1f}s.",
                "Tighten script or remove silences to stay within platform target window.",
            ))

        photo_count_in_cuts = sum(1 for c in cuts if c.get("type") == "photo")
        photo_ratio = round((photo_count_in_cuts / cut_count) * 100.0, 1) if cut_count else 0.0

        if enforce_media_minimums and cuts:
            if len(unique_photos) < 7:
                findings.append(QAFinding(
                    "RULE-07", "error", "media_mix", None, 0.0,
                    f"Only {len(unique_photos)} unique real photos (AGENTS.md Rule 18 minimum: 7-10).",
                    "Harvest additional verified reporting/archival photos before rendering.",
                ))
            if video_clip_count < 2:
                findings.append(QAFinding(
                    "RULE-07", "error", "media_mix", None, 0.0,
                    f"Only {video_clip_count} real video clips (AGENTS.md Rule 18 minimum: >=2).",
                    "Add at least 2 emotion-matched B-roll/archival video clips.",
                ))
            if cut_count >= 12 and not (45.0 <= photo_ratio <= 65.0):
                findings.append(QAFinding(
                    "RULE-07", "warning", "media_mix", None, 0.0,
                    f"Real photo cut share is {photo_ratio:.1f}% (recommended 50%-60% hybrid balance).",
                    "Balance verified photos with bespoke forensic graphics and B-roll clips.",
                ))

        # --- RULE-12: Optional FFmpeg Post-Render Probe-Verify ---
        ff_rep_dict: Optional[dict[str, Any]] = None
        if mp4_path is not None:
            vr: VerificationReport = ffmpeg_contract.verify_deliverable(
                mp4_path, max_duration_s=max_duration_s
            )
            ff_rep_dict = {
                "passed": vr.passed,
                "duration_s": vr.probe.duration_s,
                "resolution": f"{vr.probe.width}x{vr.probe.height}",
                "lufs": vr.lufs,
                "true_peak_dbtp": vr.true_peak_dbtp,
                "av_drift_s": vr.av_drift_s,
                "issues": vr.issues,
            }
            for iss in vr.issues:
                findings.append(QAFinding(
                    "RULE-12", "error", "master_mp4", None, vr.probe.duration_s,
                    f"FFmpeg deliverable verification failed: {iss}",
                    "Re-export via ffmpeg_contract.export_platform_preset() or fix A/V sync.",
                ))

        err_n = sum(1 for f in findings if f.severity == "error")
        warn_n = sum(1 for f in findings if f.severity == "warning")
        # Reconcile QA honestly against speech-cut splits and full ASR intelligibility
        if mid_word_splits > 0:
            findings.append(QAFinding(
                "RULE-02B", "warning", "timeline", None, 0.0,
                f"{mid_word_splits} visual cut boundary(s) fall inside spoken words.",
                "Run speech_alignment.snap_beat_subcuts_to_speech to eliminate mid-word splits.",
            ))
            warn_n += 1
        if full_asr_wer is not None and full_asr_wer > 0.35:
            findings.append(QAFinding(
                "RULE-15", "warning", "narration", None, 0.0,
                f"Normalized narration ASR WER is {full_asr_wer:.1%} (>35% clarity threshold).",
                "Refine Devanagari phonetic spellings and inspect suggested pronunciation fixes.",
            ))
            warn_n += 1
        score = max(0.0, round(100.0 - err_n * 14.0 - warn_n * 3.5, 1))
        delegate_prompt = HybridVideoQACritic.build_delegate_review_bundle(beats, findings)

        return HybridQAReport(
            passed=(err_n == 0),
            score=score,
            error_count=err_n,
            warning_count=warn_n,
            total_duration_s=total_dur,
            cut_count=cut_count,
            unique_photo_count=len(unique_photos),
            video_clip_count=video_clip_count,
            graphic_count=graphic_count,
            photo_ratio_pct=photo_ratio,
            findings=findings,
            ffmpeg_verification=ff_rep_dict,
            delegate_prompt=delegate_prompt,
        )

    @staticmethod
    def build_delegate_review_bundle(beats: Sequence[dict[str, Any]], findings: Sequence[QAFinding]) -> str:
        """Builds a compact low-token review prompt (alibaba/open-code-review delegate pattern)."""
        lines = [
            "DELEGATE SEMANTIC REVIEW (ShortVideoStudio Hybrid QA)",
            f"Beats={len(beats)} | Deterministic Findings={len(findings)}",
            "Beat Arc Summary:",
        ]
        for idx, b in enumerate(beats[:14]):
            bid = b.get("beat_id", f"b{idx}")
            act = b.get("act", "?")
            txt = str(b.get("narration") or b.get("narration_hi") or "").strip()[:95]
            lines.append(f"  [{idx:02d} {bid}/{act}] {txt}")
        if findings:
            lines.append("Deterministic Flags To Resolve:")
            for f in findings[:10]:
                lines.append(f"  - {f.rule_id} ({f.severity} @ {f.beat_id}): {f.message}")
        lines.append("Check: (1) 0-1.5s emotional hook strength, (2) factual hedging, (3) loop payoff sharpness.")
        return "\n".join(lines)


hybrid_qa_critic = HybridVideoQACritic()
