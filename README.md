# Short Video Studio

Turn a text script into a **9:16 vertical short** ready for Reels, Shorts, or TikTok.

| Spec | Value |
|------|--------|
| Aspect | 9:16 (1080×1920) |
| Codec | H.264 + AAC |
| Duration | ~45–60 seconds (auto-paced from script) |
| Hook | First scene capped ~3–4.5s |
| CTA | Last scene emphasized captions |

## Features

- **Dynamic captions** — word-chunk ASS subtitles, burned in (uppercase, bold)
- **Cinematic backgrounds** — gradient “stock-style” scenes with Ken Burns zoom
- **TTS narration** — free Microsoft Edge voices (`edge-tts`, no API key)
- **Background music** — optional MP3, auto-ducked under voice
- **Fast pacing** — multi-scene cut with concat transitions

## Quick start

```powershell
cd ShortVideoStudio
pip install -r requirements.txt
npm install

npm run render -- --script "Stop scrolling. Your dream job is one apply away. Naukri has thousands of roles waiting. Set alerts. Tailor your resume. Apply today. Follow for daily job hacks."
```

Output: `output/short.mp4`

## Prompt template

See [`templates/video-prompt.md`](templates/video-prompt.md) — replace `{USER_SCRIPT}` with your narration.

```powershell
npm run render -- --file my-script.txt --output output/my-reel.mp4
```

## Options

| Flag | Description |
|------|-------------|
| `--script "..."` | Inline narration text |
| `--file path.txt` | Script from file |
| `--output path.mp4` | Output file (default `output/short.mp4`) |
| `--voice en-IN-PrabhatNeural` | Edge TTS voice |
| `--music path.mp3` | Background track |
| `--duration 52` | Target length hint (seconds) |

## Background music library

**20 royalty-free tracks** included (Kevin MacLeod / incompetech.com, CC BY 4.0).

```powershell
npm run music:download   # refresh library
npm run music:list       # list tracks by mood
npm run render -- --file examples/sample-script.txt --mood upbeat
```

Auto-picks a track from the library by mood (`upbeat`, `cinematic`, `funk`, `dance`, `energetic`).  
See [`MUSIC_CREDITS.md`](MUSIC_CREDITS.md) for attribution (required in video descriptions).

Or pass a custom track: `--music path/to/track.mp3`

## Requirements

- **Node.js** 18+
- **Python** 3.10+ with `edge-tts` (`pip install -r requirements.txt`)
- **FFmpeg** — bundled via `ffmpeg-static` (no separate install needed)

## Project layout

```
ShortVideoStudio/
  src/           # TypeScript render pipeline
  scripts/tts.py # Edge TTS helper
  templates/     # Video brief / {USER_SCRIPT} template
  assets/music/  # Optional background tracks
  output/        # Rendered MP4s
```

## License

MIT
