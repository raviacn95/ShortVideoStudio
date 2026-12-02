# ShortVideoStudio

Local studio for vertical 9:16 Shorts, Reels, and TikTok documentaries in Hindi, English, and Hinglish. It writes a retention arc, narrates with the **Rv Audio** voice, frames verified photos and clips, burns HarfBuzz captions, masters audio to **-14 LUFS**, and blocks a render that fails the quality rules in [`AGENTS.md`](AGENTS.md).

Current masters run about **55–105 seconds**. Crime and forensic cases render at **2160×3840** (4K 9:16, 24 Mbps, Intel Quick Sync). Science and heritage pieces render at **1080×1920**.

---

## Requirements

* **Python** 3.11 or newer (`py -3.11`)
* **FFmpeg and FFprobe** on `PATH` (encode, loudness, probe, concat)
* **Intel Quick Sync** (`h264_qsv`) when available; the encoder falls back to `libx264`
* **PyTorch** for Real-ESRGAN still upscaling (`assets/models/hd_sr/`)
* **Vulkan** binary for video-frame restoration: `assets/tools/realesrgan-ncnn-vulkan/realesrgan-ncnn-vulkan.exe`
* **Nirmala UI** (Windows Indic font) for Devanagari captions

Optional:

* Google Gemini key for the advisory frame critic and script research (the critic never blocks a render when the key is missing or the free-tier cap is hit)
* VoiceStudio at `http://localhost:3900/v1` when a job calls the local OmniVoice API instead of the in-process Rv Audio fast track
* Pexels, Pixabay, Instagram, YouTube, and S3 keys — see [`.env.example`](.env.example)

```powershell
pip install -r requirements.txt
copy .env.example .env
```

Fill `GEMINI_API_KEY` and `GOOGLE_API_KEY` in `.env` when you want Gemini research or the frame critic. Text model in the example env is `gemini-3.8-flash`. The finished-video critic defaults to `gemini-3.5-flash` and stays inside a local daily counter (`short_video_pipeline/free_tier.py`).

---

## Render a video

### Canonical pipeline (stepwell documentary)

```powershell
python -m short_video_pipeline.pipeline --topic "Ancient Indian Stepwells" --job-id job_stepwells
```

This path sources real photos, synthesizes **Rv Audio only** (`strict_rv_voice_only=True`), draws HarfBuzz caption PNGs, mixes to -14 LUFS, encodes with QSV, and runs post-render QA. Output lands in `out_short_video/<job_id>_<topic_hash>/`.

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--topic` | Ancient Indian Stepwells | Job title and cache hash |
| `--job-id` | timestamp | Output folder name |
| `--voice-id` | `rv_audio` | Must stay on the Rv Audio allow-list |
| `--speed` | `1.12` | Narration rate |
| `--music` | none | Music bed WAV/MP3 |
| `--local-media-dir` | none | Extra local photo folder |
| `--smoke-seconds` | off | Short proof render |
| `--no-qsv` | off | Force `libx264` |

### Case producers (current documentary masters)

Each script is a full case: shot plan, Rv Audio, score, captions, HD gate, and QA. Finished MP4s are written in the repo root.

```powershell
python produce_meghalaya_crime_video.py
python produce_latur_crime_video.py
python produce_hathnikund_crime_video.py
python produce_anchal_crime_video.py
python produce_chilean_miners_video.py
python produce_nasa_moon_base_video.py
python produce_ai_moon_supercomputer_video.py
python produce_chandrayaan_video.py
python produce_roman_concrete_video.py
python produce_skyscraper_sway_video.py
python produce_dubai_video.py
python produce_5_viral_videos.py
```

Assets for a case live under `assets/<case>/` (`shot_plan.json`, `press_manifest.json`, photos, clips). Social copy is exported beside the MP4 (`*_instagram_post.txt`, `*_social_bundle.json`) and a review page (`*_Plannotator.html`).

### Shorter AI shorts (v7)

`v7/pipeline_v7.py` is the earlier 5-beat generator (viral, director, and Studio Plus). It still runs and writes to `v7/output/`.

```powershell
python v7\pipeline_v7.py "Chhath Puja secrets of Bihar" --mode viral --lang hi --preset hi_male
python v7\pipeline_v7.py "Holi Festival of Colors" --mode director --lang hi --preset hi_male
python -m v7.studio_plus.pipeline_plus --script v7/studio_plus/scripts/gta6_epic_india.txt --lang hi --preset hi_male
```

New documentary work uses `short_video_pipeline` and the `produce_*.py` scripts above.

---

## How a master is built

1. **Story.** A beat list follows Mystery, Context, Escalation, Reveal, Payoff. Knowledge rules live in `knowledge/*.yaml` (film grammar, retention, evidence, audio, thumbnails, viral DNA).
2. **Hook (0–5s).** `viral_hook_studio` front-loads three micro-cuts: a detective pinboard collage, a split-screen of live B-roll over a verified photo, then a proof cut. The first spoken line, strongest picture, and on-screen keyword start together.
3. **Evidence.** Photos and clips come from press manifests, Wikimedia, and local packs. A factual beat needs a matching asset at confidence **≥ 0.85**. Crime cases show verified adult press photos only, with `SOURCE:` badges and sub-judice hedging.
4. **HD gate.** Every still and clip must deliver at least **1080×1920** inside a 9:16 crop. `hd_media_enhancer` restores short assets with Real-ESRGAN (stills) or `realesrgan-ncnn-vulkan` (video frames), keeps faces from going plastic, then applies contrast-adaptive sharpening. Hybrid QA **RULE-13** rejects anything that is still soft.
5. **Voice.** Narration is **Rv Audio** from `voices/rv_audio/`: OpenVoice v2 tone color plus Indian neural prosody (`indian_voice_engine`, `rv_openvoice_worker`). Crime pieces use `crime_reporter_voice_engine` (clause splits, 240–320 ms pauses before twists, booth EQ). Generic Edge voices are not a fallback when `strict_rv_only` is on.
6. **Picture lock.** `speech_alignment` snaps cuts to word ends, dandas, and breath pauses so a frame never changes mid-word. Captions sit in the safe band (bottom 22% and right 14% stay clear). On-screen tags are ASCII (`[ EVIDENCE ]`), and key numbers get full-frame type.
7. **Score.** `story_score_composer` builds a 48 kHz bed that follows the five-act arc, ducks under speech, and places whooshes and sub-hits on beat boundaries. The mix is mastered to **-14 LUFS** and about **-1.5 dBTP**.
8. **Encode.** `ffmpeg_contract` probes, edits, and verifies: QSV or x264, 30 fps, platform presets for Reels, Shorts, and TikTok.
9. **Closed loop.** `closed_loop` audits the finished file, applies deterministic repairs (keyword cue, pattern interrupt, caption zone, saliency crop, brightness), and keeps the highest-scoring version that does not regress. Optional `faster-whisper` checks word error rate. `GeminiFrameCritic` scores about ten frames and stays advisory.
10. **Review.** `plannotator` writes a self-contained HTML contact sheet so a person can approve, cut, rewrite, or swap media per beat.

---

## Quality bar

The full rule list is [`AGENTS.md`](AGENTS.md). Hybrid QA (`short_video_pipeline/hybrid_qa_critic.py`) enforces the mechanical ones before a file is called done:

| Rule | What it checks |
| :--- | :--- |
| RULE-01 | Hook lands in the first 1.5 seconds |
| RULE-02 | No cut longer than 5 seconds |
| RULE-03 | A pattern interrupt about every 5–7 seconds |
| RULE-04 | Ending line can loop back into the hook |
| RULE-05 / 06 | Safe-zone captions, no emoji tofu |
| RULE-07 | At least 7–10 real photos and 2 real clips |
| RULE-08 | License, attribution, reenactment labels |
| RULE-11 | Mystery → context → escalation → reveal → payoff |
| RULE-12 | FFmpeg probe: resolution, duration, A/V drift, LUFS |
| RULE-13 | True 9:16 HD after enhancement |
| RULE-14 | Crime-reporter pace (words per minute) |

`anti_slop_critic` flags generic AI phrasing. `shot_plan_validator` checks the photo/clip/graphic mix before encode.

---

## Layout

```
ShortVideoStudio/
├── produce_*.py                  # Case masters (crime, science, sports, batch of 5)
├── short_video_pipeline/         # Production engine
│   ├── pipeline.py               # Canonical CLI
│   ├── fastapi_engine.py         # Automation API + dashboard
│   ├── ultimate_orchestrator.py  # Research → score → director → publish package
│   ├── voice/                    # Rv Audio, crime reporter, Indian prosody, providers
│   ├── audio/story_score_composer.py
│   ├── hd_media_enhancer.py
│   ├── viral_hook_studio.py
│   ├── speech_alignment.py
│   ├── closed_loop.py
│   ├── gemini_video_critic.py
│   ├── hybrid_qa_critic.py
│   ├── ffmpeg_contract.py
│   ├── plannotator.py
│   ├── storyline_studio/         # Trends, angles, arcs, styles, retention, batch queue
│   ├── audience_intelligence/    # Genome, hook lab, bandit, competitor memory
│   ├── agents/                   # Hook, story, thumbnail, QA, trend crew
│   └── mfde_v5/  mfde_v6/        # Thumbnail and front-card engines
├── knowledge/                    # YAML filmmaking rules (loaded, not hardcoded)
├── voices/rv_audio/              # Canonical narrator profile
├── assets/                       # Case media, music, sfx, ESRGAN weights, Vulkan tool
├── .agents/skills/               # Playbooks the producers follow
├── v7/                           # Earlier viral / Studio Plus short generator
├── ai_platform/                  # Shared LLM, RAG, speech, vision, MCP grounding
├── VoiceStudio/                  # Local voice server used when jobs call :3900
├── tests/                        # Pipeline tests (see below)
├── AGENTS.md                     # Living quality playbook
└── requirements.txt
```

Agent playbooks in `.agents/skills/` cover true-crime documentary craft, FFmpeg probe-edit-verify, hybrid QA, anti-slop copy, retention QA, storyline architecture, angle mining, virality scoring, trend radar, batch scheduling, storyboard review, and the style library.

---

## Automation API

```powershell
uvicorn short_video_pipeline.fastapi_engine:app --host 127.0.0.1 --port 8787
```

Open `http://127.0.0.1:8787/dashboard`. Useful routes:

| Method | Path | Role |
| :--- | :--- | :--- |
| POST | `/api/v1/script/generate` | Script from topic |
| POST | `/api/v1/viral/score` | Viral scorecard |
| POST | `/api/v1/director/plan` | Shot plan |
| POST | `/api/v1/storyboard/build` | Timeline |
| POST | `/api/v1/pipeline/produce` | Background production job |
| POST | `/api/v1/qa/hybrid-audit` | AGENTS.md rule audit |
| POST | `/api/v1/media/enhance-hd` | Real-ESRGAN / Vulkan restore |
| POST | `/api/v1/voice/indian` | Indian neural narration |
| POST | `/api/v1/plannotator/render` | Review HTML |
| GET | `/api/v1/jobs/{job_id}` | Job status |
| GET | `/health` | Process health |

`ultimate_orchestrator.py` runs the same stack in-process and writes a certified package under `output/ultimate_stack/`.

---

## Tests

```powershell
python -m pytest tests/test_closed_loop_and_alignment.py tests/test_upgraded_video_pipeline.py tests/test_ultimate_pipeline.py -q
```

`VoiceStudio/tests/` is the voice server’s own suite and is separate from the studio pipeline tests.

---

## Music

Tracks in `assets/music/` and `v7/music/` that come from Kevin MacLeod are CC BY 4.0. Credit them in the description as described in [`MUSIC_CREDITS.md`](MUSIC_CREDITS.md). Case scores composed by `story_score_composer` are generated in-repo (pads, pulses, impacts) and do not use those library tracks.

---

## License

MIT License. Free for commercial and personal use. Third-party media, fonts, model weights, and Kevin MacLeod tracks keep their own licenses; check each case `press_manifest.json` and `license_auditor` output before publishing.
