---
name: casestudy-video
description: Make a free illustrated Hindi case-study video (fictional character story + money/ledger panels, e.g. "Sunil's tea stall") from one story.json. Use for explainers about business, money, habits or any numbers-driven story told through 2-3 recurring characters. Lives in runs/casestudy.
---

# Illustrated case-study video (free), v2

Everything runs offline or on free quotas: Cloudflare FLUX stills (about 170/day), Kokoro Hindi voice, Chromium canvas frames, ffmpeg.
Reference run: `runs/casestudy/story_chai2.json` (202 s, 12 scenes, 40 shots, 3 acts). v1 files are kept as `*_v1.*`.
Techniques were taken from a studied long-form Hindi 2D business story (vidIQ watch, an AI reading, not ground truth).

## What v2 does (and why)

| Technique | Where |
|---|---|
| Dated/place hook, open-loop question in the first 20 s, a recurring metaphor (the तराज़ू: hook, Dada's line, close) | story lines 0-3 of scene 0 |
| 10-12 cuts a minute: scenes hold several `shots` of 3-6 s, cut on a spoken line (`line`, optional `at` 0-1 inside it) | story `shots` |
| Camera per shot: `push`, `pull`, `panL`, `panR`, plus `zoom` + `focus [x,y]` to reframe (hides a bad corner), small punch-in on hard cuts | cs.js `camFor` |
| Atmosphere: light shafts, dust motes, steam, lamp glow, moths, falling leaves (`fx`), edge depth-blur, grain, vignette | cs.js `fxFor` |
| Retro grade per act (desaturated -> warm -> golden) plus a per-line mood grade and a "भाव" chip | `ACTGRADE`, `MOODGRADE` |
| Vintage ledger paper with stitching and stains; ledger types `rows`, `stat`, `compare`, `note`, `scale` (brass balance that tips), `chart` (red-ink line), `recap` (3 cards) | cs.js |
| Rows reveal on the spoken line (`sync`: line index per element) instead of an even timer | `ledgerTimes` |
| Place/time stamp, calendar flip for time skips (`skip: ["महीना 1","महीना 3"]`), stitched price/loss/gain badges | cs.js |
| Slower narration (hm_omega, speed 0.97), per-line `pause`, voice warmed + compressed in `mux.sh` | build.py, mux.sh |
| Sound design: drone under the hook, per-scene ambience (`amb`: crowd, bright, calm, night), kettle, glass clink, bell, coin, page flip, pencil scribble, count-up ticks, stamps | sfx_track.py, `audioEvents()` |
| Thumbnail (`python thumb.py`), YouTube chapters + keywords + disclaimer in `description.txt` | thumb.py, build.py |

## 1. Write `story_<name>.json`

Top: `title`, `disclaimer` (always on screen), `style` (one fixed block, "no text, no letters"), `voice {name,speed}`, `characters {id: exact look}`, `acts [{name, from}]`,
`music [[library track, offset s]]` one per act, `thumb {shot, line1, line2}`.
Scene: `title` (chapter), `stamp`, `amb`, optional `skip`, `chars`, `shots`, `badges`, `ledger`, `lines [[spoken, caption|null, mood, pause?]]`.
Shot: `line` (+ `at`), `cam`, `fx [["steam",x,y],["lamp",x,y],["shafts"],["moths"],["leaves"]]`, `sfx [[name, offset s]]`, `image` (prompt), optional `chars`, `zoom`, `focus`,
or `crop_of` + `crop [x,y,size]`: a tighter free view of another shot's still (no image request; use it for the second shot inside one scene).
Moods: calm curious awe proud worry fear grief determined hope joy shock wistful.
Make every figure add up, speak numbers in words and show digits in captions.

## 2. Build, review, render (order matters)

```bash
cd runs/casestudy
PYTHONIOENCODING=utf-8 python build.py story_x.json --voice-workers 6   # images (4 threads) + voice at once -> assets/<hash>.jpg, vo.wav, timeline.json, description.txt
# open assets/contact.jpg; re-roll a drifting/texty shot by global number: python build.py story_x.json --redo 8,13 --no-voice   (no timeline rewrite)
python render.py 60,300,900 stills                                       # frame numbers at 30 fps; check layout first
python sfx_events.py && python sfx_track.py                              # cue list from the page itself -> sfx.wav (+ambience) + music_bed.wav
python ../../scripts/render_parallel.py . --workers 11 --out <abs dir outside OneDrive>   # ~24 fps
FR=<that dir> OUT=name.mp4 bash mux.sh                                   # ENC=qsv for the Intel GPU encoder
python thumb.py thumb.jpg
```

Assets are named by prompt hash, so editing a prompt regenerates only that shot. Voice clips already in `vo_clips/` are skipped; delete the folder when lines change.
After editing shots/ledger/badges run `python build.py story_x.json --voice-workers 1 --no-images` (fast) to refresh `timeline.json`.

## 3. Rules learned

- Voice is the slow part: about 40 s per clip per process with 2 threads. Use 6-7 workers (about 0.4x the time of 3).
- Cloudflare returns 429 once the daily neural quota is gone (about 45 stills a day here) and the Pollinations fallback then answers 402. Plan the shot count (about 35) and use `crop_of` shots; a quota resets about 5:30 am India time.
- FLUX paints gibberish on signs, jars and notebooks about a third of the time. Prompt "no signboards, no letters, no words and no labels anywhere" and re-roll; if the quota is gone, hide the sign with `zoom`/`focus`.
- Character consistency comes only from repeating identical descriptions; two-character shots drift most.
- The still is a 1024 square: ~930 px frame plus ledger panel over a blurred copy. The frame is centred until the ledger appears, then slides left.
- Fonts: only Nirmala UI has Devanagari here; Cambria is used for digits and the rupee sign.
- Disclose that the story is fictional and the figures illustrative. Never present invented numbers as data. Nothing is posted without the user's yes.
- Never build SFX or ambience from broadband noise above about 1 kHz: it reads as constant "sh sh" hiss under the voice. Whoosh = low sine swell, ambience = low hum + birds, noise-based cues (paper, flip, scribble) stay under 2.5 kHz. Check pause noise floor after a build (1-4 kHz should sit near -50 dB in voice pauses).

## 4. Talking characters (v3)

- Line row: `[spoken, caption|null, mood, pause|null, who]`, `who` = narrator (default), `sunil`, `dada`. Voices live in story `voices {who: {name, speed, pitch}}` (Dada = hm_psi, speed 0.9, pitch 0.86 via ffmpeg asetrate; Kokoro Hindi has only hm_omega and hm_psi for men). Clips are named by a hash of voice+text, so inserting lines never reuses the wrong audio.
- Shot `faces {who: [mx, my, mw]}`: where the closed lips meet (centre) and the mouth width, as fractions of the still. Measure them on zoomed crops of the still with a crosshair (eyeballing a 512 px contact sheet put mouths 10-30 px off and far too wide, e.g. the moustache width instead of the mouth). Re-check with a zoom render: `window.__MOUTH` gives the screen position of the drawn mouth.
- Renderer (`talk()` in cs.js) is a cut-out jaw: the picture below the lip line is redrawn in 2 px strips pushed down by the voice (strongest in the middle, none at the cheeks, bottom edge fixed), so lips, chin and beard move with the jaw; the gap shows a dark mouth interior (curved teeth for Sunil only, tongue). Mood bends the lip line (smile/frown); `env` (opening, fast attack / slow release) and `sp` (spectral centroid: wide for s/ee, round for oo) come from the clip in build.py. Closed frames show the painted mouth.
- Pasting a flat ellipse or a skin patch over the painted mouth looked fake and smeared; do not cover the original.

## 5. The first 10 seconds (v5)

- Old opening: 0.8 s of silence, one still image for 5.6 s of slow scene-setting, and the payoff (the money number) only at 9-16 s. Now: voice starts at 0.25 s, the first line is the paradox plus the number ("hundreds of customers daily, yet only 2,200 left"), the question comes by ~7 s, and the place/time stamp and the introduction follow after the hook.
- Pattern: crowd shot with a green badge (0-2.4 s) -> hard cut to the palm of coins with the red badge, a `hit` + `coin` sound and the stat ledger counting up (`fromAt` delays the ledger inside its line) -> tighter crop -> the question over a worried close-up -> the wide shot again with `stamp_line` (stamp shows on the introduction line) -> the promise line.
- New fields: scene `stamp_line`; badge `dur` (seconds on screen); ledger `fromAt` (0-1 inside the `from` line). The same shot `image` text reuses the same asset, so repeating the wide shot costs no image quota. Fade-in is 0.2 s.

## 6. Local stills, blinks and parallax (kirana v2)

- `python flux_local.py jobs.json GPU` runs FLUX.2 klein 4B int4 offline (model in `~/.cache/flux2-klein-4b-int4-ov`); jobs are `[{prompt, out, refs, seed}]`. Make one portrait per character first and pass it as `refs` to every later shot: faces stay the same, and two-person shots work. About 2 min per still after a 3 min load. (openvino-genai's own Flux2 pipeline does not accept this export.)
- Write stills over `assets/<prompt-hash>.jpg`, delete crop assets so they regenerate, then re-measure `faces` and `eyes`: positions are tied to the image.
- Mouths and blinks are drawn patches (v3, replaces the old `eyes` field): `python sprites.py story.json jobs`, run `flux_local.py` on `assets/_sprites/jobs.json`, then `python sprites.py story.json cut`. FLUX redraws each face crop with mouth open / parted and eyes closed; the edits stay pixel-aligned, and cs.js swaps them by the voice level. Code-drawn mouth warps looked unnatural to the user.
- FLUX.2 klein often miscounts fingers: check every hand, and reroll with 2 seeds.
- `python depth_layers.py` cuts a foreground layer (Depth Anything V2 Small) for shots without talking faces; cs.js moves it against the background.
- YuNet face detection was unreliable for a bearded mouth: verify mouths on zoomed crops.

## 7. Fast render (use instead of render_parallel + mux)

`python fast_render.py OUT.mp4` renders 10 s pieces, caches them in `%TEMP%/cs_segments`, runs the sfx scripts meanwhile and joins the pieces without re-encoding. A fix re-renders only the pieces whose shots, lines, scenes, assets or web code changed (any edit to cs.js or total length redoes all). Sound + mux alone takes about 105 s.

## 8. Packaging gate (before any upload)

Add a `"package"` block to the story: `keywords`, `titles` (first = chosen; write 6 styles: number, how-to, curiosity, mistake, story, bold claim), `thumbs` (2 truly different concepts `{shot,line1,line2,sub?}`), `pinned` (one ask, easy, after the payoff), `search_terms`, `hashtags`. Then, after `build.py`: `python package.py story_x.json` checks title length and keyword, at most 4 thumbnail words that do not repeat the title, and a single ask; it draws `thumb_x_A.jpg` / `_B.jpg` and writes `package_x.md`. `build.py` takes the description headline, keywords and hashtags from this block. Only promise what the film shows. Rules adapted from lavBannagare/claude-youtube-ai-team (MIT).
