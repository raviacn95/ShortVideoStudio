---
name: make-video
description: Make finished short videos (Reels/Shorts) with this repo's pipeline in one command and minimal tokens. Use when the user asks to create, render or batch videos, "make N videos", or asks for faster/cheaper video runs in ShortVideoStudio.
---

# Make videos — the low-token path

Do NOT explore the codebase. Everything needed is here. Budget: ~1 writer JSON per video
(≈600 output tokens) + one background command + one result check.

## 0. Optional: copy a viral video's rhythm (never its content)

If the user supplies a reference video they may study, run once (~30 s, or ~2 s with `--no-speech`):
`python -m studio.clip.reference <video>` → use `targets` (lines, words_per_line, hook_max_s)
when writing the JSON below. Idea from hypit-ai/hypit; its CLI wrapper is `adapters/hypit.py`
(needs a Hypit project + SVML authoring — slow and agent-heavy, so not the default path; never
use its face-swap).

## 0b. Optional: drawn or animated insert plates

For a concept stock cannot show, six vendored tools make 9:16 inserts or style briefs (providers in `adapters/`,
pins in `configs/repos.yaml`; check `python -m studio doctor` first):
- `adapters/anidoodle.py` - hand-drawn doodle plate or drawing timelapse (scaffold, `npm install`, `render_film`).
- `adapters/manimgl.py` - equation/number/diagram explainer; `scene_source(title, lines)` writes a safe text-reveal scene.
- `adapters/brag.py` - channel trailer brief + HyperFrames render. Its bundled music is CC BY 4.0:
  stage it with `stage_music()` and put `MUSIC_CREDIT` in the description. Voiceover stays off.
- `adapters/huashu_motion.py` - spec JSON -> frame-exact explainer clip (`spec_from_example("y2_vox")`,
  `render_spec`); 9 grammars, vertical by default; uses `uv run --no-project`.
- `adapters/lemo_opuscar.py` - 99 film-style guides for the agent (`find_style`, `write_brief`). Docs are
  CC BY-NC: follow them for our films, never copy or share them. `living-screencast`, `news-package`,
  `game-show` are refused (Clawd / third-party marks).
- `adapters/vox_director.py` - collage arc library (`arcs()`) and look guide. Atlas Cloud stays off.
Insert clips go in `jobs/<job>/clips/`; they are optional and never the default path.

## 0c. Optional: Indian mythology reels (seven styles)

For a mythology voiceover pick one style and create the job with that series: `myth_folk_scroll`,
`myth_cutout_puppets`, `myth_luminous_diorama`, `myth_painterly_storybook`, `myth_cinematic_cel`,
`myth_chibi_cartoon`, `myth_pixel_art`. Read `.agents/skills/mythology-<style>/SKILL.md` first: it holds the
look, character bible, shot-table and delivery rules. The series sets captions and the still prompt;
`adapters/mythology_styles.py` (`write_brief`, `palette`, `bpm_range`, `pixel_filter`) covers the rest.
Keep the supplied voice untouched, caption in the voice's language, and never invent verse citations.

## 0d. Optional: plan shots, study a reference, test a page

- Before writing a shot list, read `.agents/skills/shot-director/SKILL.md`; lint the table with `adapters.shot_director.review(parse_table(text))`. One sealed main move per shot, frame 0 composed, no truck or pan in 9:16.
- To study another video, `adapters/claude_video.py` (local frames only) or `adapters/rea_video.py` (how it was made). Never enable the VLM or model downloads without the user's yes.
- three.js work for `fx3d/`: `adapters.threejs_skills.find("<topic>")` names the `.agents/skills/threejs-*` doc to read.
- A browser page of ours: `adapters/webapp_testing.py` with `.agents/skills/webapp-testing`.

## 1. Write one JSON per video (you are the script writer)

Save to `runs/writer/<slug>.json`:

```json
{"topic": "Why airplane windows are round", "model": "Codex (chat)",
 "hooks": ["<5-9 words, names topic, best first>", "...", "..."],
 "lines": ["<10 lines, 6-11 words each; line 1 is replaced by the winning hook>"],
 "visuals": ["<10 stock-photo searches, 2-4 concrete nouns, one per line>"],
 "ai_images": {"3": "<photoreal prompt for a scene stock cannot show>"}}
```

`ai_images` is optional and sparse (line index → prompt): free Pollinations Flux stills, no cost.
Sources, all free, tried in order (adapters/ai_stills.py): Cloudflare Workers AI FLUX schnell
(CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN, ~170 images/day, ~3 s each, 5 in parallel, square cut to
576x1024) -> Pollinations key (free Quest credit) -> anonymous Pollinations (1 image per 45 s per IP).
Stills download in the background from the start of the run, cached by prompt in data/ai_cache, so a
re-run costs no image time. Without a key the second image of a line is a punch-in crop (no request). Use it only for 2-3 abstract scenes (inside the body, diagrams, impossible shots);
real stock looks better for everything else. If Pollinations is down, the stock search is used.
A failed stock search also falls back to a Flux still automatically.

`diagrams` is optional and sparse (line index -> spec): animated science graphics drawn in code over the
scene image (`studio/visuals/diagram.py`). Types: `stat {value,label,sub}`, `compare {left,right:{title,color,lines}}`,
`flow {nodes:[{label,x,y}],color,loop}`, `pulse {label,note,flat_at}`, `ring {fraction,label,sub}`; all take `title`.
Use 4-6 per video, alternating with plain image scenes (never 3 diagrams in a row); show the mechanism the line explains.

Rules that QA enforces (break them and the run fails):
- exactly 3 hooks and as many lines and visuals as the scene count: 10 for most topics, 11 for a "Why ..." topic (the template pads it); a wrong count fails in seconds and the error names the number; each line ≤ 11 words (a spoken line > 4 s fails pacing)
- accurate facts only; no medical/money advice; no celebrities, brands, logos, artworks in visuals
- adjacent visuals must look different (QA "similar_scenes"): vary subject, not just angle
- last line = loop line that runs straight into the hook ("So next time ..., remember:"); a seamless
  replay beats a "share this" ask (top Shorts' biggest lever)
- explainer look is `crisp_series` (full-frame, sharp, mid-beat punch-in every ~1.3 s); AI stills are
  cached in `data/ai_cache`, so re-renders after a fix cost no AI time


## 1b. Viral formats (references/VIRAL_SHORTS_BIBLE.md)

Pick a series with `-Series`; each has its own Flux style, a noon -> sunset -> tungsten -> moonlight
grade by act, Mixkit hits and (A, B) the beat-synced BGM:

| Series | Format | Beat sheet over the 10 lines |
|---|---|---|
| `paradox_stickman` | A: 2.5D stickmen in cel-shaded 3D worlds | 0-1 paradox hook, 2-4 *you* try and fail, 5-6 escalation + one hidden visual clue, 7-8 "you see..." bridge, 9 real mechanism + loop |
| `failfix_diorama` | B: one isometric 3D diorama, fail -> fix | 0-1 attempt + fail, 2-3 fix -> bigger fail, 4-5 scale-up hits a physics limit, 6-7 works but does nothing useful, 8-9 final part + "You just built a ..." |
| `vector_fable` | C: paper-cut vector fable, mirror callback | 0-1 irrational act + red visual anchor, 2-4 hidden reason + catchphrase, 5-6 time skip to the low point, 7-8 stranger reveals anchor then truth, 9 catchphrase flipped + moral under 10 words |

Writing rules (hard ones fail the writer file before any render; `studio/story/viral_rules.py`):
- HARD: no "welcome back / today we / did you know / in this video" opener; start mid-action.
- HARD: no textbook jargon spoken ("penstock" -> "pipe with a gate"); put the term in the caption text.
- Soft: a *but* or *so* pivot at least every 3 lines, never "and then" lists; *you* in the first 3 lines.
- Every ai_images prompt names the action, not a talking head: animate the concept (cracks, arrows, cutaways).
- Failure words caption in red #FF3B30, payoff words in green #34C759 automatically.

QA adds three gates: `script_rules`, `hook_motion` (first 2 s must move) and `safe_zone`
(captions inside x 80-920, y 260-1420 on 1080x1920).
Known gap: the bible's 45-75 s target does not fit 10 lines x 4 s; these reels run ~30-40 s.


### Atomic beats (preferred writer format) and preflight

Write `"beats": [{line, visual, image: "prompt" | [shot a, shot b], callout, pause_s, sfx, lighting, metaphor}]`
instead of parallel arrays: adding or cutting a beat never shifts indexes. 9-12 beats; the writer's count
sets the reel length (no template filler lines). `sfx`: boom whoosh riser comic sparkle heartbeat laugh tick
shimmer bubbles. `lighting`: noon sunset tungsten moon (or crisis cold gold).
`make_videos.ps1` runs `python -m studio.story.preflight --series <s> <files>` first (< 1 s) and stops before
any TTS or image if it fails: beat count, spoken length, language/font, callout length, bible hard rules
(opener, jargon, repeated line) and, for `viral_rules` series, an image prompt per beat plus 2+ metaphors.
Callouts: numbers beat adjectives (`0.2s DELAY`, not `A TINY DELAY`); data and reveal cards are yellow,
failure cards red, always in the upper third. Fail lines (red caption words, `sfx: boom`) get a micro-shake.

## 2. Run everything in parallel (no tokens while it runs)

```powershell
.\scripts\make_videos.ps1 runs\writer\a.json runs\writer\b.json
```

Run it with `run_in_background`; wait for the notification; do not poll. Story → voice → visuals → assemble → QA
is one render at final quality (STUDIO_SINGLE_PASS=1); QA judges the final file. H.264 encodes run on the
Intel GPU (h264_qsv, auto CPU fallback; STUDIO_HWENC=0 turns it off). A story-stage failure stops the run.

## 3. Check result (one call)

The script prints `topic  VERDICT  path`, one line of stage seconds (story | voice | images_wait | visuals |
assemble | qa), the prefetch line, and the total. Read only those. If not PASS, read only the failed checks:

```bash
python -c "import json;d=json.load(open('jobs/<job>/report.json'));print([(c['id'],c['measured']) for c in d['checks'] if not c['pass']])"
```

| failed check | fix |
|---|---|
| pacing scene_over_max | shorten the longest line (≤ 9 words) in the writer JSON, rerun |
| frames similar_scenes | change neighbouring `visuals` to different subjects, rerun |
| audio true_peak | assemble limiter in `studio/assemble/bed.py` |
| consent | only cloned voices need consent; stock voices are in `STOCK_VOICE_PROVIDERS` (qa/checks.py) |
| caption_seo | caption text templated; reword hook |

Visual check (cheap): one 5x2 contact sheet per video, not individual frames:
`ffmpeg -v error -y -i jobs/<job>/final.mp4 -vf "fps=10/<dur>,scale=200:-1,tile=5x2" -frames:v 1 sheet.jpg`

## Facts that save re-discovery

- Voice: Kokoro (`tts_kokoro`, offline, models in `models/kokoro/`), fallback Windows SAPI.
- Story writer order: `STUDIO_WRITER_FILE` > Codex API (`ANTHROPIC_API_KEY`, currently no credit)
  > `Codex -p` CLI (needs `Codex` login) > Ollama cloud (402, no plan) > qwen3 local (~60 s, weaker).
- `--ai on` + visuals would call Veo (paid, Gemini key) — only with the user's OK on cost.
- Captions: `configs/brand.yaml` `captions:` (pop style, uppercase, position 0.64); assemble stage
  options in `configs/pipeline.yaml` override brand keys.
- Publish needs `INSTAGRAM_ACCESS_TOKEN`; never publish without the user.
- Known unrelated test failures: `test_no_local_torch`, `test_thumbnail_intelligence_agent`.
