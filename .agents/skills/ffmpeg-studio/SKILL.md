---
name: ffmpeg-studio
description: Local Probe-Edit-Verify FFmpeg contract (kajisho5/ffmpeg-skill pattern) for cutting, 9:16 reframing, silence trimming, karaoke ASS captions, -14 LUFS loudness normalization, platform exports, and contact-sheet proof strips with zero cloud API keys.
---
# FFmpeg Studio Skill

## Execution
```python
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract

probe = ffmpeg_contract.probe_media("master.mp4")
ffmpeg_contract.generate_karaoke_ass(segments, "output/subs.ass")
ffmpeg_contract.export_platform_preset("master.mp4", "output/reels.mp4", platform="instagram_reels")
ffmpeg_contract.generate_contact_sheet("output/reels.mp4", "output/proof_grid.jpg")
report = ffmpeg_contract.verify_deliverable("output/reels.mp4")
```

## CLI & Machine-Readable Contract
Run via `python -m short_video_pipeline.ffmpeg_contract <tool> ...` or call `ffmpeg_contract.export_tool_contracts()` to inspect schemas derived directly from `argparse`.
