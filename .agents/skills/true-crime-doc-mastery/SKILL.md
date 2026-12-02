---
name: true-crime-doc-mastery
description: True-crime & investigative documentary playbook modeled on LEMMiNO, Fern, JCS Criminal Psychology, Nexpo (global) and SR Pay, Nitish Rajput, Mohak Mangal, Crime Tak (India). Enforces cold-open hooks, open-loop tension, 2.5D Ken Burns parallax, kinetic cartography, simulated forensic/social UI reveals (zero cheesy stock party clips), dark ambient sound design, and legal precision.
---
# True-Crime Documentary Mastery Skill

## 1. Creators & Core Techniques Codified
- **LEMMiNO & Fern:** Muted dark-slate grading, 2.5D parallax/Ken Burns camera drift on static archives, animated kinetic route maps (`Kulhal -> Hathnikund` / `Pathankot -> Anchal -> Puducherry`), exhaustive source citations (`SOURCE: ...`) on screen.
- **Nexpo & JCS Criminal Psychology:** Analog CRT scanline/vignette atmospheric textures, simulated social-media/interrogation transcript UI windows with highlighted keywords, strategic pauses before twists, and psychological tension over generic stock B-roll.
- **SR Pay, Nitish Rajput, Mohak Mangal & Crime Tak:** Reverse-chronological Cold Open (start inside the forensic anomaly or arrest breakthrough, zero channel intros), nested Open Loops across beats, 2.5–4.5s micro-cuts synced directly to narration beats, dark minor ambient drones (`investigative_crime`), sub-bass drops & dossier stamp thuds at turns.

## 2. Hard Creative Guardrails
1. **Mandatory 0–5s Multi-Visual Hook Sequence (NEVER Open on a Plain Text Card):** Never hold a static blue/text box on `0.0–3.5s`. Front-load Beat 1 via `viral_hook_studio` (`allocate_hook_cut_durations` at `~1.6s/cut`) with 3 rapid hits inside the first 5s:
   - `0.0–1.6s`: **3-Photo Detective Pinboard Collage** (`build_multi_photo_collage_board` combining real crime scene + suspect portrait + secondary clue + red evidence thread + floating SMS/FIR alert).
   - `1.6–3.3s`: **Live Top/Bottom Split-Screen Hook** (`render_split_screen_hook_unit` stacking flickering live fire/siren B-roll video over real press evidence photo).
   - `3.3–5.0s`: **Shock Proof / Police Cut** before transitioning into Setup.
2. **No Jarring / Generic Party Stock Clips:** Never insert upbeat party/dance stock footage into serious murder cases. Represent social-media or wedding-photo leads via **Nexpo/LEMMiNO simulated archive scan UI cards** + CRT surveillance clips (`noir_crt`, `tech_scan`).
2. **Real People Verification:** Only show verified on-record press/police images of adults named in mainstream reporting (`SOURCE: <outlet>` visible). Use neutral locations, documents, and FIR/FSL dossier cards when no verified photo exists. Never depict minors or unrelated families.
3. **Sub-Judice Hedging:** Keep claims pending trial explicitly attributed (`"पुलिस/CBI के मुताबिक"`, `"आरोप है"`, `TRIAL PENDING`).
4. **Broadcast Crime-Reporter Voice & Sonic Branding (`CrimeReporterVoiceEngine`):**
   - Synthesize clause-by-clause (`—` / `...` splits) using native neural prosody (`rate`/`pitch` inside Edge-TTS — **never `asetrate` formant warping**).
   - Insert deliberate **`240ms–320ms` silent suspense pauses** before twist clauses while ducking/silencing the ambient pad (`0.45s` drop) right before `sub_hit` / `stamp_thud`.
   - Master through a clean studio condenser EQ (`80Hz HPF`, `140Hz +2.4dB`, `320Hz -2.5dB`, `2.8kHz +2.8dB`, `3:1` compression, `-14 LUFS`), keeping music bed at `0.19` with tight `-10dB` sidechain ducking under speech.
5. **Audio-First Beat Lock (`<= 105s`):** Size narration beats cleanly (`<= 103s`) and lock visual cuts + captions to actual `beat_*.mp3` durations so the loop ending never clips.

## 3. Pipeline Execution
```python
from short_video_pipeline.voice.crime_reporter_voice_engine import crime_reporter_voice
from short_video_pipeline.storyline_studio import style_skill_library
from short_video_pipeline.audio.story_score_composer import compose_story_score

await crime_reporter_voice.synthesize_reporter_beat(text, out_mp3, beat_role="hook")
preset = style_skill_library.get_preset("investigative_crime_hindi")
compose_story_score(preset.music_theme, beat_durations, score_mp3)
```
