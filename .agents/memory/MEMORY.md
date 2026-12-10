# ShortVideoStudio Project Memory Ledger

- **Total Stored Memories:** `24` (SQLite WAL + FTS5 `.agents/memory/project_memory.sqlite`)
- **Last Exported:** `2026-12-02T17:25:12.701196+00:00`

## Consolidated Architecture & Pipeline Facts (Mem0 Tier)

- **`arch:apollo13_benchmark`** — **Apollo 13 Cold True-4K V2 Benchmark**: 30-cut 2160x3840 100s render (13 NASA photos, 6 clips, 9 graphics) finished cold in 221.44s (3m 41s): hd_gate=8.8s, stage_buffers=7.01s, render_4k_qsv=159.44s, Hybrid QA=96.5/100, 11-beat ASR WER=30.1% (hook 16.1%), 0 mid-word splits.
- **`arch:strict_rv_audio`** — **Strict Rv Audio Only & -14 LUFS Mastering**: All videos must use strict_rv_only=True (zero neural fallback), mastered to -14 LUFS via sidechain-ducked AudioDirectorAgent.build_master_audio_and_sfx launched concurrently at t=0.
- **`arch:rust_4k_qsv`** — **Native Rust AVX2 YUV420p + Intel QSV 4K Pipeline**: rust_compositor photo_i420 renders 2160x3840 30fps with eased Ken Burns, crisis shake/flash (fx=1), radar scanline (fx=2), pulse (fx=3), YUV emotional color grading, and safe-zone progress bar, piped raw yuv420p to h264_qsv (workers=3, rust_threads=3).
- **`arch:rv_cinematic_engine_v2`** — **RV_CINEMATIC_ENGINE_V2 5-Agent Architecture**: 5 coordinated agents (AIDirectorAgent, CinematographerAgent, EditingDirectorAgent, AudioDirectorAgent, IndependentQADirectorAgent) communicating via ProductionPlan and exporting 452 metrics into metrics_registry.json.

## Bug Fixes & Procedural Lessons Learned (AgentMemory Tier)

- **#8 Overlap AudioDirector before buffer staging & match hook CWD**: Awaiting AudioDirector before 4K QSV stalled pipeline start by 34s; launch audio + full ASR at t=0 and await only before mux. In .agents/hooks.json, CWD is .agents/ on Windows cmd /c so invoke ../scripts/memory_hook.py. _(Fix: Resolve repo root inside scripts/memory_hook.py from payload workspacePaths[0] or Path(__file__).parents[1].)_
- **#7 Hindi ASR WER inflation comes from nuqtas & compound number-words**: Whisper outputs 13/17/1600/1970/chand without nuqtas vs Devanagari script ('तेरह', 'सोलह सौ', 'चांद'). normalize_hindi_for_wer strips \u093c/\u0901 and parses compound Hindi hundreds/thousands cleanly. _(Fix: Run parallel_full_asr_check across all beats overlapped from t=0; HybridVideoQACritic reconciles RULE-02B & RULE-15 honestly.)_
- **#6 Prevent Gemini critic duplicate-frame flags at 0.3s/1.2s, 2.8s/4.0s, and 98.5s/99.6s**: plan_review_times(100, 10) samples [0.3, 1.2, 2.8, 4.0, ..., 98.5, 99.6]. Keep Cut 0 <= 1.00s, split 2.8s vs 4.0s onto distinct hook visuals, and place Loop Finale graphic at 98.65s..100.0s. _(Fix: Preserve silent tail splits > tw[-1].end + 0.04 in snap_beat_subcuts_to_speech so final loop cut is not dragged backward into Beat 11.)_
- **#5 Cut boundaries must stay >= 1.00s and <= 3 photos in a row**: validate_mix fails if any cut is <1.0s (e.g. 0.96s) or >3 photos appear consecutively across adjacent beats; keep min_cut_s=1.00 and interleave graphics/clips to break photo streaks. _(Fix: Use min_cut_s=1.00 in EditingDirectorAgent.snap_cuts_zero_splits and allow min_valid - 0.01 pre-rounding in speech_alignment.py.)_

## Recent Tracked Code Edits & Sessions (Claude-Mem Hook Stream)

- **#25** `2026-12-02T17:25:12` — **Session stop (ERROR)**: now create new video on crime series
- **#24** `2026-12-02T17:24:26` — **Session stop (ERROR)**: now create new video on crime series
- **#23** `2026-12-02T16:32:15` — **Session stop (NO_TOOL_CALL)**: now create new video on crime series
- **#21** `2026-12-02T16:31:28` — **Write: synthesize_opera_house_voice.py**: Modified `synthesize_opera_house_voice.py` -> `""" synthesize_opera_house_voice.py â€” Strict Rv Audio (1987 Mumbai Opera House Fake CBI Heist) ===================================================================================`
- **#20** `2026-12-02T16:30:16` — **Session stop (NO_TOOL_CALL)**: now create new video on crime series
- **#17** `2026-12-02T16:29:17` — **Edit: fetch_opera_house_media.py**: Modified `fetch_opera_house_media.py` -> `    ("opera_02_taj_palace", "Taj Mahal Palace Mumbai"),     ("opera_03_nariman_point", "Nariman Point Mumbai skyline"),     ("opera_04_times_india", "Times of India building Mumbai`
- **#18** `2026-12-02T16:28:27` — **Session stop (NO_TOOL_CALL)**: now create new video on crime series
- **#15** `2026-12-02T16:03:07` — **Session stop (NO_TOOL_CALL)**: Make my github repo upto date as new branch with all Updates and improvements since last updates and share github link to see
- **#13** `2026-12-02T16:00:03` — **Session stop (NO_TOOL_CALL)**: Make my github repo upto date as new branch with all Updates and improvements since last updates and share github link to see
- **#11** `2026-12-02T15:57:31` — **Edit: .gitignore**: Modified `.gitignore` -> `*.onnx *.bin .agents/memory/*.sqlite* .agents/memory/*.db*  # Generated renders, thumbnails, downloaded raw media caches & session scratch out_*/ runs/ temp/ bakeoff/ voice_tests/ `
- **#10** `2026-12-02T15:45:39` — **Session stop (NO_TOOL_CALL)**: incorporates which is best at project level for all future uses
To automatically remember code edits, bug fixes, and architectural changes across sessions, **`thedotmack/claude-mem`** and **`mem0ai/mem0`** are the most f
