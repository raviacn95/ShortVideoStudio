---
name: history-film
description: Build a long-form (3-20 min) Hindi/English history documentary in this repo's browser-canvas comic style, with real public-domain images, map cards, an era timeline, an era-dressed walking hero, sound design and era music. Use when asked for a history/explainer film like runs/japan, or to reuse its pieces for another country or topic.
---

# History film (runs/japan is the reference build)

Everything is free and offline except the Commons/Natural Earth downloads (cached in the run folder).

## Files in a run folder (copy `runs/japan` as the template)
- `vo.py`: Hindi lines `(scene, spoken, caption|None, mood)` (mood = calm curious awe proud worry fear grief determined hope joy shock wistful; it drives Taro's face and the timeline's "भाव" chip, and lands in `timeline.json` lines); years as words for the voice, digits in captions; `CALL` = typewriter callout per scene. Writes `vo.wav` + `timeline.json` (`total`, `lines`, `scenes{start,end,callout}`). Kokoro `hm_omega`, speed 1.12.
- `web/lib.js` comic toolkit; `web/hero.js` Taro v2: anime face with 12 moods (blink, brows, blush, sweat/tear/sparkle), cel-shaded Japanese dress presets (jomon yayoi court samurai armor ashigaru edo meiji uniform suit modern; kimono wraps left-over-right, hakama pleats + haori kamon, kabuto `maedate` horns/crescent/sun/fern, `cape`, seigaiha/sakura/stripe patterns, tabi+zori/geta), `pose` (idle up point hold walk cheer sad run), `item`s (sword pot scroll spear case shaku fan), mood defaults to the narrated line (`moodAt(GT)`), automatic 2 s walk-in (`o.enter=false` to stay put). Test every dress/mood: `web/hero_test.html` + a Playwright script that calls `window.sheet('dress'|'mood')`.
- `web/s0.js s1.js s2.js` one function per scene; `web/main.js` camera, crossfade, callout, captions, draw order.
- `web/overlay.js`: `CARDS` (per-scene photo/map cards by fraction of scene time), `MAPS`, `ERAS` (12 era boxes with kanji) + `MILE` (19 dated milestones on a rail with a rising-sun marker) timeline strip with count-up durations and a feeling chip (`FEEL`, `faceChip`), `sceneLines/lineAt/moodAt`, `fixCards()` (re-times a scene's cards to its spoken lines), `nameplate()` in s1.js for named characters, `HOOK` montage, `STAMPS`, `READ` reading line, `ENVF` ukiyo-e edge framing, `audioEvents()` cue list.
- `render.py START END OUT`, `sfx_events.py` (dumps cues), `sfx_track.py` (sfx.wav + music_bed.wav), `mux.sh` (FR=frames dir OUT=name).

## Build order
1. Write the script (see skill `history-retention-craft`): cold-open hook line first, one scene per beat, ~35 spoken lines per 4 min.
2. `python vo.py` then check `timeline.json`.
3. Assets: skill `free-history-assets` (`assets/fetch.py`, `assets/mapdata.py`).
4. Draw scenes, assign `dress` per era, fill `CARDS`, `MAPS`, `ERAS`, `STAMPS`, `READ`.
5. Stills first: `python render.py f1,f2,... stills` (comma list) and look at a contact sheet before any full render.
6. `python sfx_events.py && python sfx_track.py` (after every voice change).
7. Frames: `python scripts/render_parallel.py runs/<name> --out <ABS dir outside OneDrive>` (12 workers; see make-video notes: plug in the charger, no whisper running).
8. `FR=<frames dir> OUT=<name>.mp4 bash mux.sh`; check `ffprobe`, loudness (target -14 LUFS, peak <= -1.2 dBFS) and a 20-frame contact sheet.
9. Share: skill `share-video-phone`.

## Rules learned
- `window.init` must return a Promise that waits for all images; render with `--allow-file-access-from-files`.
- Chromium renders Devanagari; Pillow here has no raqm, so never draw Hindi with Pillow.
- Overlays sit in screen coordinates (not under the scene camera); cards at x 1190, y 262, 670x478; callout baseline y 262; captions band from y 900; timeline strip y 0-168 (boxes, rail, era text, feeling chip); keep callouts below y 174.
- Era figures on screen are approximations; mark them "लगभग" and keep "और पढ़ें" as reading suggestions, never as proof of every claim.
- Keep hard historical subjects (bombings, war) factual and brief: real photo, no gore, low rumble not explosion sounds.
- Story binding: give the narrator a persona (Taro, "my country") and tag every line with a mood; see skill `history-story-binding`. For optional AI shots from Google Flow see `google-flow-shotlist`.
- Voice cost grows with lines: 62 lines ~ 6.5 min and ~15 s/line to synthesise; phone copy must stay under 32 MiB per artifact file (use crf ~30, 720p).
