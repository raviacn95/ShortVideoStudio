from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

try:
    from .audio_mixer import mix_narration_and_music
    from .config import PipelineConfig, default_stepwells_beats
    from .media_sourcing import acquire_real_media_for_beats
    from .qa_auditor import run_post_render_qa
    from .subtitle_renderer import render_harfbuzz_caption_pngs
    from .video_renderer import render_beat_clips_and_mux
    from .voice_engine import synthesize_beats
except (ImportError, ValueError):
    from audio_mixer import mix_narration_and_music
    from config import PipelineConfig, default_stepwells_beats
    from media_sourcing import acquire_real_media_for_beats
    from qa_auditor import run_post_render_qa
    from subtitle_renderer import render_harfbuzz_caption_pngs
    from video_renderer import render_beat_clips_and_mux
    from voice_engine import synthesize_beats


def run_pipeline(cfg: PipelineConfig) -> Path:
    cfg.ensure_dirs()
    beats = default_stepwells_beats()

    print(f"[Pipeline] Job={cfg.job_id} TopicHash={cfg.topic_hash} SmokeTest={cfg.smoke_test_seconds}")

    # 1. Real media gate (aborts on missing/insufficient real assets)
    beat_images = acquire_real_media_for_beats(beats, cfg)
    print(f"[Pipeline] Sourced {len(beat_images)} unique beat images.")

    # 2. Strict Rv Audio TTS (zero generic fallbacks)
    beat_audio = synthesize_beats(beats, cfg)
    ordered_wavs = [beat_audio[b.beat_id][0] for b in beats]
    engines_used = sorted({beat_audio[b.beat_id][2] for b in beats})
    print(f"[Pipeline] Synthesized {len(ordered_wavs)} audio beats using: {', '.join(engines_used)}")

    # 3. HarfBuzz-shaped Devanagari caption PNGs bound to job_id + topic_hash
    beat_captions = render_harfbuzz_caption_pngs(beats, cfg)
    print(f"[Pipeline] Rendered {len(beat_captions)} Devanagari caption overlays.")

    # 4. Dual-master / -14 LUFS audio mixing
    _, final_mix_wav = mix_narration_and_music(ordered_wavs, cfg)
    print(f"[Pipeline] Mixed audio master: {final_mix_wav}")

    # 5. Video rendering + muxing
    final_mp4 = render_beat_clips_and_mux(
        beats=beats,
        beat_images=beat_images,
        beat_audio=beat_audio,
        beat_captions=beat_captions,
        final_mix_wav=final_mix_wav,
        cfg=cfg,
    )
    print(f"[Pipeline] Rendered MP4: {final_mp4}")

    # 6. Post-render QA audit
    qa = run_post_render_qa(final_mp4, cfg)
    print(
        f"[QA] passed={qa.passed} duration={qa.duration_s:.2f}s "
        f"dup_ratio={qa.duplicate_ratio:.2f} lufs={qa.lufs:.1f} tp={qa.true_peak_dbtp:.1f} dBTP"
    )
    if not qa.passed:
        raise RuntimeError("Post-render QA failed: " + "; ".join(qa.reasons))

    return final_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="9:16 Vertical Short Video Pipeline")
    parser.add_argument("--topic", default="Ancient Indian Stepwells (Baolis & Vavs)")
    parser.add_argument("--job-id", default=datetime.now().strftime("job_%Y%m%d_%H%M%S"))
    parser.add_argument("--voice-id", default=None)
    parser.add_argument("--speed", type=float, default=1.12)
    parser.add_argument("--music", type=Path, default=None)
    parser.add_argument("--local-media-dir", type=Path, default=None)
    parser.add_argument("--smoke-seconds", type=float, default=None, help="Run a 15-20s smoke test first")
    parser.add_argument("--no-qsv", action="store_true", help="Force libx264 instead of h264_qsv")
    args = parser.parse_args()

    cfg = PipelineConfig(
        topic=args.topic,
        job_id=args.job_id,
        voicestudio_voice_id=args.voice_id or PipelineConfig(topic=args.topic, job_id=args.job_id).voicestudio_voice_id,
        voicestudio_speed=args.speed,
        music_bed_path=args.music,
        allow_local_media_dir=args.local_media_dir,
        smoke_test_seconds=args.smoke_seconds,
        prefer_qsv=not args.no_qsv,
    )
    run_pipeline(cfg)


if __name__ == "__main__":
    main()
