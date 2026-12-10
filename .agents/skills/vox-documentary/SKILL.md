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
- Hindi `hm_omega` at speed 1.1: about 2.4 words a second including gaps, so 5 minutes is about 720 words.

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
