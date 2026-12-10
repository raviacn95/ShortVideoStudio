---
name: vox-documentary
description: Make a faceless VOX-style paper-collage documentary (16:9, torn newsprint, cut-outs, stamps, red thread, narrated). Use when the user asks for a VOX style, paper collage or Rachit Singh style documentary, in any niche or language.
---

# VOX paper-collage documentary

The method is the user's pasted prompt, kept word for word in `references/rachit-singh-vox-prompt.md`
(credit: Rachit Singh). Follow it for the writing; build the film with `runs/vox/`. Free and offline.

## Stages (stop for "continue" after each when the user is steering)

| Stage | What | Here |
|---|---|---|
| 1-3 | language and niche, 15 titles, duration | as written in the reference (menus with [markers], no em dashes) |
| 4 | fact discipline | check every date, name and number with a search; keep the links in the story file's `sources`; a person's own account is told as "X said" |
| 5 | narration | only full stops and question marks, numbers as words, 2.5 words a second, no stock openers or CTAs |
| 6 | 4-second beats | `python beats.py story_x.json` prints the beat table |
| 7 | image prompts | `story.beats[].hero` is one object or scene per beat, faceless, no lettering. The same command prints the forty-per-block batches for Lovart or another canvas tool |
| 8 | animation | `python make.py story_x.json` assembles the collage in code |

If the user asks for the whole film at once, run the stages without stopping and report them together.

## Story file (`runs/vox/story_<name>.json`)

`title, language, duration_s, voice {name, speed}, sources[], narration, beats[]`, one `beats` entry per narration beat:

| key | values |
|---|---|
| `hero` | picture prompt. For `cut: object` end it with "isolated on a pure white background" |
| `cut` | `object` (cut to its outline) or `print` (a pasted photograph) |
| `label`, `style` | 1-4 words; `stamp` (red rubber stamp) or `slip` (typewriter) |
| `support` | `barcode`, `map`, `morse`, `bullseye`, `none` (add a new drawing in `web/collage.js` `supportArt`) |

## Real-photo mode (long documentaries, no image model)

Example: `story_tata.json` (5 minutes, 16:9, Hindi). Each beat writes its own words in `say` (whole sentences);
`narration` is joined from them. Extra keys:

| key | values |
|---|---|
| `photo`, `crop` | file name in `assets/<name>/photos/` without `.jpg`; `crop` is `[left, top, width, height]` shares |
| `support: "stat"` | `stat {big, small, still}`; numbers count up unless `still` or a year |
| `support: "board"` | `board {items, fresh}`: every business so far, the last `fresh` arrive highlighted |
| `year`, `note` | corner date tag; `note` is a small slip such as "प्रतीकात्मक चित्र" on a representative picture |
| story `gap` | seconds between sentences (default 0.3) |

- No on-screen credits wanted: use only public-domain and CC0 pictures, and keep the list in `assets/<name>/sources.tsv`.
- Look at every picture before use: a search title is not proof (a "blast furnace" hit was a village house).
- A picture of the kind of thing (not that very mill or computer) gets the `note` slip, never a caption naming it.
- Wikimedia refuses bursts of downloads (HTTP 429): pause, and drop a picture rather than hammer.
- Voice: `voice {engine: "rv_hindi"}` (the user's pick, from their Rv (Hindi) recording) or `"rv_audio"`; see
  `runs/vox/rv_voice.py`. The line is read by Edge Hindi online, then converted on this PC: about 10 minutes for
  95 sentences, and 772 words come to about 4 min 45 s. Without `engine`, Kokoro `name` + `speed` (offline).

## Animated scenes (six styles in one film)

Example: `story_asus.py` writes `story_asus.json`. A beat with `scene {kind, ...}` fills the frame; `year` goes
inside `scene`. "Vox" means two looks here, so name both to the user: the paper collage (every beat without a
`scene`) and the Vox explainer (`kind: "vox"`).

| kind | keys |
|---|---|
| `vox` | `lines[], mark` (highlighted line), `kicker, source, size`; with a beat `photo`, `focus [x,y,rx,ry]` draws the red circle |
| `map` | `view` (world, europe, asia), `new[], old[]` place names from `PLACES` in `web/scenes.js` |
| `three` | `model` (board, explode, netbook, server, transformer, duo, tablet) in `web/src/three_scene.js` |
| `graph` | `chart` (ring, count, third, bars, dots) in `web/scenes.js` |
| `stick` | `shot` from `SHOTS` in `web/stickshots.js`: serious film-style silhouettes, not cartoons (the user's choice) |
| `letters`, `tree` | drawn for the ASUS name and company split: copy and adapt |

- `python preview.py story_x.json <outdir>` renders one still per beat before the voice exists. Look at them.
- `make.py` runs `build_web.py` (map coastlines, three.js bundle) when a story has scenes.
- Maps show coastlines only, never country borders (disputed borders).
- A quote card holds only a real, attributed quote. Never draw a made-up newspaper or document.
- For people in the story use real, licensed photos; a CC BY photo needs its credit on screen and in the post text.

## Motion in every beat

`web/motion.js` adds three actions to every beat (strip wipe on entry, camera punch with a ring, slide with
sparks), each with a tone from `sfx.py` (`whoosh`, `punch`, `tick`; no noise, the user hears hiss as a fault).
The user wants 2-3 actions and sound in every 3-4 second scene.

## Render speed

- `make.py` draws 12 frames a second (the motion is on twos) and encodes at 30.
- Frames stay in the temp folder `vox_<name>_frames`. A re-run redraws only beats that changed, or scene kinds whose
  own script changed (`frame_cache.py`). A change to shared drawing code, or new wording that shifts timing, redraws
  more. Delete the folder to force a full redraw.
- Plug in the charger: on battery this renderer runs several times slower.

## Cover and post text

`python cover.py cover_<name>.json` (keys `hero`, `second` as `{photo, crop}`, `kicker`, `title`, `strip`,
`stripSmall`) writes `cover_<name>_16x9.jpg` and `_9x16.jpg`. Look at both: slips can overlap each other or a face.
Post text goes in `runs/vox/<name>_post.txt`, with chapter times read from `timeline.json`.

Uploading uses our own scripts only, never an outside posting service, and only after the user says yes to the
video and text. YouTube: `scripts/post_youtube.py` (title on the first line of the text file). Instagram, always:
`scripts/post_instagram_web.py VIDEO --caption-file TXT --cover-at SECONDS --yes` (Playwright on instagram.com,
headless; `--show` only to sign in). Without `--yes` both preview. Instagram labels the post as AI only if the
caption contains "AI-generated".

## Run

```powershell
cd runs\vox
python make.py story_barcode.json
```

New pictures take about 2.5 minutes each on the local GPU and are cached in `assets/<name>/` by prompt.
Voice, cards, sounds and render take a few minutes. Output: `vox_<name>.mp4`.
Check a contact sheet before sending: wrong lettering or a face in a hero picture means rewording that prompt.

Picture prompts that failed on the first film:
- Never ask for a document, patent, newspaper or sign: the model fills it with gibberish that looks like a forged
  record. Show the tools or the object instead (drafting compass and ruler for a patent).
- Name the shape, not only the thing: "telegraph key" gave a water tap; "long flat brass lever with a round black
  knob on a wooden board, side view" worked.
- For shelves ask for "bare shiny tin cans with no paper labels", otherwise brand-like lettering appears.

## Where this differs from the pasted prompt, on purpose

- Pictures: local FLUX.2 klein makes only the hero cut-out; background, labels, tape, pins and thread are drawn
  in code, so words are always spelled right. Lovart batches are still printed for anyone who wants them.
- Animation: code stop-motion (on twos, locked camera, back-to-front build) instead of an image-to-video model.
  The fixed universal animation prompt in the reference is there if the user wants a video model.
- Sound: paper sounds and voice only, no music, and no room tone (the user hears hiss as a fault).
- `vendor/vox-director` is a different, paid-API tool and is not used.

Never publish without an explicit yes. Hindi works (`language: "hi"`, a Kokoro Hindi voice, `।` as a full stop).
