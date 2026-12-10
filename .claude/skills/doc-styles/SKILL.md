---
name: doc-styles
description: Code-drawn documentary scene styles (Swiss Grid hook, Doc Cinema, Callout Kit, Quote Cinema, VHS, Evidence Board, Parchment Map, Terminal, Breaking Desk, Timeline Rail, Data Story, Isotype, Woodcut, plus Three.js Globe Arcs, Low-Poly Atlas, Exploded View, Iso Cutaway, Deep Layers) for 9:16 serious documentaries. Use when a reel or documentary needs an archival-photo finish, a callout on evidence, a timeline, a chart with SOURCE, a map, a log readout or a 3D explainer, from a beat spec.
---

# Documentary styles (`scripts/docstyles/`)

Idea source: the user's pasted "Nafay documentary suite" (18 of 62 styles, beat-to-style map). Re-implemented here from the
written descriptions; no code was copied. 1080x1920, everything is a pure function of time.

```powershell
python scripts/docstyles/build.py check  runs/<name>/spec.json
python scripts/docstyles/build.py frames runs/<name>/spec.json --at 1.5,9     # test frames only, look at them first
python scripts/docstyles/build.py video  runs/<name>/spec.json [--voice voice.wav]
```
Output: `runs/docstyles/<topic>_<hash>/` (frames, foley.wav, `<topic>_<hash>.mp4`). The hash covers topic + beats, so a frame
cache is never shared between documentaries. Demos: `runs/docstyles/demo_gimli` (13 canvas styles, real photos), `demo_3d`.

## Spec
`{"topic_id", "facts": "path/facts.tsv", "assets": {key: image path}, "beats": [{"style","start","dur","data"}]}`.
`check` stops on: unknown style, missing asset, photo style without a real photo, `data_story` without `source`, overlapping beats.
It warns on: numbers on screen that are not in facts.tsv, gaps, and less than 50% of the runtime over real media (AGENTS.md rules 8, 17, 18).

| Beat | Style | data keys |
|---|---|---|
| Hook | `swiss_grid` | number, unit, tag, headline, source |
| Archival photo | `doc_cinema` | photo, kicker, title, stamp, date, credit, ratio |
| Evidence zoom | `callout_kit` | photo, spots[{x,y,r,at,tag,label,loupe}], redact[], source |
| Quote | `quote_cinema` | quote, key, attribution |
| 80s-00s footage | `vhs` | photo, mode PLAY/REC, date, counter0, credit |
| Clue chain | `evidence_board` | title, nodes[{x,y,photo,text,date,sticky,at}], stamp |
| Route | `parchment_map` | route[{name,x,y}], land (real polylines only), caption |
| Telemetry | `terminal` | lines[{t,text,kind sys/data/alert/warn}], gauge |
| Broadcast | `breaking_desk` | photo, channel, headline, ticker, location, clock |
| Chronology | `timeline_rail` | nodes[{time,headline}], source |
| Stats | `data_story` | headline, type bar/line, items[{label,value,hot}], unit, source, accent |
| Ratio | `isotype` | total, highlight, caption, source |
| Pre-photo history | `woodcut` | caption |
| 3D | `globe_arcs` `low_poly_atlas` `exploded_view` `iso_cutaway` `deep_layers` | see styles_3d.js header of each |

## Rules that come with it
- Photo styles (`doc_cinema`, `callout_kit`, `vhs`, `breaking_desk`, `evidence_board`) are finishing layers over real downloaded
  assets. Code-only scenes (data, map, 3D, woodcut) are for data and diagrams; keep real media at 50-60%.
- Every string on screen comes from the verified script/facts. Numerals on screen even when the spoken line spells them out.
  Never copy example times or places from a prompt into a spec (the demo check caught "08:21 PM", which was invented).
- Content stays inside the safe zone (x < 930, y < 1500); the Devanagari caption card lives at y 1200-1480, so keep scenes quiet there or
  overlay the card from the main pipeline.
- Foley is generated offline (`foley.py`), peak about -20 dBFS, under the voice at -14 LUFS.
- AI/synthetic labels and "artistic reconstruction" labels still apply; `woodcut` and 3D scenes are illustrations, say so.

## Limits (honest)
- Fonts: Fraunces, Archivo, IBM Plex Mono, Caveat are used only if installed; otherwise Georgia/Arial Black/Consolas/Segoe Print render.
- `parchment_map` draws no coastline unless given real polylines; `globe_arcs` dots the whole sphere unless given `land` points
  (no bundled continent data). The 3D styles are compact, not the polished originals.
- The suite's two extra prompts (clone a channel's style from screenshots, "render Beat 1 and wait for OK") are workflow, not code:
  use `--at` test frames as the Beat-1 check.
- Rendering is software WebGL/Canvas: allow a few minutes per minute of video.
