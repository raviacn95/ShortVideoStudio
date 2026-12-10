---
name: animated-templates
description: Render animated, code-drawn dioramas of Indian heritage sites and palaces (Taj Mahal, Hawa Mahal, Mysore Palace and 21 more) as 9:16 MP4s, or a narrated English or Hindi heritage film that tours them. Also graph, map-route and stick-figure reel templates. Use when the user asks for an animated template, a diorama, a heritage or palace video, a chart or route animation, a stick-figure explainer, or an insert between scenes.
---

# Heritage templates

three.js scenes drawn by code and rendered on the CPU. No image generation, no GPU, no credits.
Use only these Indian heritage scenes for pictures unless the user asks for something else.

| Region | Names |
|---|---|
| Agra, Delhi | `taj` `redfort` `qutub` `humayun` `fatehpursikri` |
| Rajasthan | `hawamahal` `amer` `udaipur` `mehrangarh` `jaisalmer` `jalmahal` `umaidbhawan` |
| West, South | `gateway` `charminar` `mysore` `meenakshi` `thanjavur` `hampi` |
| East, North, Centre | `victoria` `goldentemple` `konark` `khajuraho` `sanchi` `ranikivav` |

## One moving clip per site

```powershell
python scripts/render_diorama.py hawamahal --lang hi
```

- `all` renders the 24. Output `runs/dioramas/<name>.mp4` (1080x1920, 30 fps, 12 s, loops, no audio).
- `--seconds`, `--fps`, `--size`, `--title`, `--subtitle`, `--out DIR`, `--stills 0,90` for a quick look.
- `classic` renders the older non-heritage set (blockparty, matchday, grandprix, harbour).

## A narrated film touring several sites

```powershell
python scripts/make_heritage_film.py taj,hawamahal,mysore --lang hi
```

Studio voice, live prints on one board, word-timed captions, sound effects, mixed to about -15 LUFS.
Output `runs/heritage_film/<sites>_<lang>/out/final.mp4` and `captions.srt`. `--captions redbar|paper`,
`--music FILE`. Narration lives in `configs/heritage.yaml`: edit it there. Put the engine credit
("cinematic-film by exploraX, MIT") in the description.

## A full-screen story

```powershell
python scripts/make_heritage_story.py chidiya
```

The animations play full screen with a Hindi voice, word captions and music. Output
`runs/heritage_story/<name>/final.mp4` plus `description.txt` (carries the required music credit). Add a new
story under `stories:` in `configs/heritage.yaml`, one line per scene. `--reuse` keeps rendered animations
when only words, voice or captions changed.

## Other cinematic films

For a story that is not a heritage tour, follow `vendor/cinematic-skill/skills/cinematic-film/SKILL.md`
(story shapes, review rules) and render through `adapters.cinematic_film.render_film`, which applies the
Hindi and Windows fixes. Do not run its `install.sh`.

## Graph, map route and stick figure (on request)

The user picked these three from the reel samples. Use them when the user asks for a chart, a route or a
stick-figure explainer. Output goes to `runs/reels/`.

```powershell
python scripts/make_reel.py graph SPEC.json
```

`SPEC.json`: `{"label": "...", "values": [1, 5, 20]}`. Use the user's real figures; if they are samples, say so
in the label.

```powershell
python scripts/make_reel.py map-route SPEC.json
```

`SPEC.json`: `{"destination": "City Palace", "minutes": 18, "distance": 6.4}`. The streets are an invented
city: never present it as a real map.

A stick-figure reel takes three steps. `stick-new NAME` makes `runs/reels/NAME/` (`--example` gives the
finished pirate reel). Write `script.json` (one sentence per entry) and your own `web/shots.js` (the copy
starts with the pirate shots; the last shot must end after the voice does), then:

```powershell
python scripts/make_reel.py stick-voice NAME --lang hi
```

```powershell
python scripts/make_reel.py stick-render NAME
```

The engine's guide is `vendor/claude-animation-skills/skills/stick-figure/SKILL.md`. Do not run its `make.sh`,
`install.sh` or voice setup (the studio voice replaces them). Credit the template in the description:
"artemnovitckii/claude-animation-skills, MIT".

## Add or change a scene

Scenes live in `fx3d/src/dioramas/heritage/` (parts in `kit.js`, moving things in `life.js`). Register a
new one in `heritage/index.js`, `HERITAGE` in `scripts/render_diorama.py` and `configs/heritage.yaml`, then
`npm --prefix fx3d run build:dioramas` and `python -m pytest tests/test_dioramas.py`. Every motion must
complete whole cycles per clip so it loops. Look at a still before calling it done.
