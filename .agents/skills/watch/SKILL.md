---
name: watch
description: Watch a video frame by frame (a trending reference reel or one of our own renders), measure how it is edited (cuts, hook, captions, callouts, motion, SFX, music, pacing), and turn the findings into pipeline rules for ShortVideoStudio. Use when the user shares a reel link or video file and says "watch this", "/watch", "analyze this video", "learn this style", "how was this edited", or asks to improve a series (e.g. desi_drama) against references.
---

# Watch (ShortVideoStudio)

Adapted from the downloaded "watch" skill: same measuring script, but learnings go into this repo's
pipeline (`configs/pipeline.yaml`, `studio/visuals/cinema.py`, `studio/assemble/soundscape.py`) and the
`make-video` skill, not a brand-kit.

## 1. Get the video

One folder per video: `references/<YYYY-MM-DD>_<creator-or-own>_<short-title>/source.mp4`.
- Link: `yt-dlp -o "references/<slug>/source.%(ext)s" --write-info-json --merge-output-format mp4 -f "bv*+ba/b" "<URL>"`.
  Instagram often needs a login: stop and ask. Use `--cookies-from-browser chrome` only after a clear yes in chat.
- Our own render: copy `jobs/<job>/final.mp4` to `references/<date>_own_<title>/source.mp4`.
- Learn techniques, never content: no copying other creators' footage, characters, music or scripts.

## 2. Measure

```bash
python scripts/watch_analyze.py references/<slug>/source.mp4 references/<slug>/watch --model medium
```
`--model medium` for Hindi (~4 min for a 35 s reel). Output: `index.md` (stats), `shots_01.jpg` (one thumb per shot),
`sheets/` (frame pairs 0.2 s apart), `audio/` (spectrogram + loudness + cuts + SFX markers + words), `data.json`.
Dense mode for a fast moment: `--start 0 --end 3 --step 0.1 --gap 0.033 --frames-only --tag dense_0-3`.

## 3. Read in this order

`index.md` -> `shots_01.jpg` -> audio strips -> pair sheets where something is unclear. Check at least:
- **Hook:** `cuts_in_first_3s` (trending reels: 2-3), first frame, first callout, first sound.
- **Pacing:** `avg_shot_s`, `longest_shot_s` (keep under ~3 s), repeated pictures.
- **Sound:** `audio_events_outside_speech` and `speech_coverage_pct`. 0 events outside speech at ~100% coverage
  means the SFX and score are inaudible: add `pauses` and raise `soundscape_db_series`.
- **Text:** callout size and timing against the spoken word; caption position and highlight.
- **Look:** grade per act, consistency of the main character between shots.

## 4. Turn findings into the pipeline

| Finding | Lever |
|---|---|
| no cut in the hook | writer JSON `ai_images["0"]` as a list of 2 prompts (second shot cuts on a word) |
| shot > 3 s | second prompt for that line, or shorter line |
| SFX/score not heard | writer `pauses {line: 0.3-0.7}`; `assemble.options.soundscape_db_series` |
| callout too small/late | `studio/visuals/cinema.py` (`callout_layer`, `CALLOUT_*`) |
| wrong act mood | `visuals.options.act_looks` |

Write `references/<slug>/analysis.md` from [analysis-template.md](references/analysis-template.md) (skip the
screen-share/face-cam rows when they do not apply), and add rules that recur across references to the
`make-video` skill with the reference slugs they came from.

## 5. Report

What the video does best, what changed in the pipeline (files), and what could not be measured.
