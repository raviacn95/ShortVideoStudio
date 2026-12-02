"""Idempotently seed ShortVideoStudio's verified architecture facts and bug-fix lessons."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from short_video_pipeline.project_memory import ProjectMemory  # noqa: E402


def seed(repo_root: Path = ROOT) -> Path:
    mem = ProjectMemory(repo_root)

    mem.upsert_fact(
        "arch:rv_cinematic_engine_v2",
        "RV_CINEMATIC_ENGINE_V2 5-Agent Architecture",
        "5 coordinated agents (AIDirectorAgent, CinematographerAgent, EditingDirectorAgent, AudioDirectorAgent, IndependentQADirectorAgent) communicating via ProductionPlan and exporting 452 metrics into metrics_registry.json.",
        files=["short_video_pipeline/cinematic_engine_v2.py", "produce_apollo13_video.py"],
        tags=["architecture", "agents", "metrics"],
    )
    mem.upsert_fact(
        "arch:rust_4k_qsv",
        "Native Rust AVX2 YUV420p + Intel QSV 4K Pipeline",
        "rust_compositor photo_i420 renders 2160x3840 30fps with eased Ken Burns, crisis shake/flash (fx=1), radar scanline (fx=2), pulse (fx=3), YUV emotional color grading, and safe-zone progress bar, piped raw yuv420p to h264_qsv (workers=3, rust_threads=3).",
        files=["short_video_pipeline/rust_compositor/src/main.rs", "short_video_pipeline/fast_4k_renderer.py"],
        tags=["rust", "qsv", "4k", "performance"],
    )
    mem.upsert_fact(
        "arch:strict_rv_audio",
        "Strict Rv Audio Only & -14 LUFS Mastering",
        "All videos must use strict_rv_only=True (zero neural fallback), mastered to -14 LUFS via sidechain-ducked AudioDirectorAgent.build_master_audio_and_sfx launched concurrently at t=0.",
        files=["AGENTS.md", "short_video_pipeline/cinematic_engine_v2.py"],
        tags=["audio", "rv_audio", "lufs"],
    )
    mem.upsert_fact(
        "arch:apollo13_benchmark",
        "Apollo 13 Cold True-4K V2 Benchmark",
        "30-cut 2160x3840 100s render (13 NASA photos, 6 clips, 9 graphics) finished cold in 221.44s (3m 41s): hd_gate=8.8s, stage_buffers=7.01s, render_4k_qsv=159.44s, Hybrid QA=96.5/100, 11-beat ASR WER=30.1% (hook 16.1%), 0 mid-word splits.",
        files=["produce_apollo13_video.py", "output/build_apollo13_4k/metrics_registry.json"],
        tags=["benchmark", "apollo13", "qa"],
    )

    mem.record_lesson(
        "Cut boundaries must stay >= 1.00s and <= 3 photos in a row",
        "validate_mix fails if any cut is <1.0s (e.g. 0.96s) or >3 photos appear consecutively across adjacent beats; keep min_cut_s=1.00 and interleave graphics/clips to break photo streaks.",
        fix_hint="Use min_cut_s=1.00 in EditingDirectorAgent.snap_cuts_zero_splits and allow min_valid - 0.01 pre-rounding in speech_alignment.py.",
        files=["short_video_pipeline/speech_alignment.py", "short_video_pipeline/cinematic_engine_v2.py"],
        fact_key="lesson:validate_mix_bounds",
        tags=["validate_mix", "alignment"],
    )
    mem.record_lesson(
        "Prevent Gemini critic duplicate-frame flags at 0.3s/1.2s, 2.8s/4.0s, and 98.5s/99.6s",
        "plan_review_times(100, 10) samples [0.3, 1.2, 2.8, 4.0, ..., 98.5, 99.6]. Keep Cut 0 <= 1.00s, split 2.8s vs 4.0s onto distinct hook visuals, and place Loop Finale graphic at 98.65s..100.0s.",
        fix_hint="Preserve silent tail splits > tw[-1].end + 0.04 in snap_beat_subcuts_to_speech so final loop cut is not dragged backward into Beat 11.",
        files=["produce_apollo13_video.py", "short_video_pipeline/speech_alignment.py"],
        fact_key="lesson:gemini_frame_sampling",
        tags=["gemini", "pacing", "hook"],
    )
    mem.record_lesson(
        "Hindi ASR WER inflation comes from nuqtas & compound number-words",
        "Whisper outputs 13/17/1600/1970/chand without nuqtas vs Devanagari script ('तेरह', 'सोलह सौ', 'चांद'). normalize_hindi_for_wer strips \\u093c/\\u0901 and parses compound Hindi hundreds/thousands cleanly.",
        fix_hint="Run parallel_full_asr_check across all beats overlapped from t=0; HybridVideoQACritic reconciles RULE-02B & RULE-15 honestly.",
        files=["short_video_pipeline/speech_alignment.py", "short_video_pipeline/closed_loop.py", "short_video_pipeline/hybrid_qa_critic.py"],
        fact_key="lesson:hindi_asr_norm",
        tags=["whisper", "hindi", "wer"],
    )
    mem.record_lesson(
        "Overlap AudioDirector before buffer staging & match hook CWD",
        "Awaiting AudioDirector before 4K QSV stalled pipeline start by 34s; launch audio + full ASR at t=0 and await only before mux. In .agents/hooks.json, CWD is .agents/ on Windows cmd /c so invoke ../scripts/memory_hook.py.",
        fix_hint="Resolve repo root inside scripts/memory_hook.py from payload workspacePaths[0] or Path(__file__).parents[1].",
        files=["produce_apollo13_video.py", ".agents/hooks.json", "scripts/memory_hook.py"],
        fact_key="lesson:async_stage_and_hook_cwd",
        tags=["concurrency", "hooks", "windows"],
    )

    out_md = mem.export_markdown_snapshot()
    print(f"Seeded {mem.stats()['total_memories']} project memories -> {out_md}")
    return out_md


if __name__ == "__main__":
    seed()
