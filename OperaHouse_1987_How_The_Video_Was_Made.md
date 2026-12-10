# How the 1987 Opera House video was stitched

Episode: `OperaHouse_1987_FakeCBI_Heist_Master.mp4`  
Case: 19 March 1987, Tribhovandas Bhimji Zaveri, Opera House, Mumbai. Public-record heist. Nobody is shown how to repeat it.  
Producer: `produce_opera_house_crime_video.py`  
Voice: existing Rv Audio beats in `assets/crime_opera_house_1987/audio/beat_01.mp3` … `beat_11.mp3` (102.22s). A 1.45s silent tail makes the file 103.67s.  
Picture: 2160×3840, 30fps, H.264 QSV at 24 Mbps, loudness about −14.2 LUFS.  
Last timed pass before the Claude motion upgrade: **238.6 seconds**, QA **89.5/100**.

## 1. What gets stitched, in order

The master is not one timeline drawn in an editor. Eleven spoken beats are cut into 30 picture units, each unit is its own short MP4, then FFmpeg copies them together and the mastered audio is muxed on top.

1. **Photos.** Fourteen Wikimedia stills are copied to `press_01.jpg` … `press_14.jpg` and listed in `assets/crime_opera_house_1987/press_manifest.json`. Wide photos are placed on a blurred slate card so the building is not cropped into a face. Portrait photos are full-bleed with a dark vignette (`#0B131E`).
2. **HD gate.** `hd_enhancer` checks every still and clip for a real 9:16 HD crop before any encode. Cached upgrades finished in about 1.1s on the fast pass.
3. **Clips.** Two Marine Drive timelapses (`clip_mumbai_night_01.mp4`, `clip_mumbai_night_02.mp4`, CC BY-SA) plus three labeled dramatization clips (file-trace, night road, police lights). The night clips are the real footage. The other three are B-roll, not the 1987 raid.
4. **Cut lengths follow the voice.** Each beat’s MP3 duration is split across its shots. The first beat front-loads three cuts near 1.65–1.85s so the hook moves inside the first five seconds. `snap_beat_subcuts_to_speech` then moves 18 boundaries onto word edges. Mid-word cuts went from **15 to 0**.
5. **One unit = one MP4.** A still or graphic is a Ken Burns move over a 4K frame plus a HUD overlay. A clip is the HD video with the same HUD. A split hook is Marine Drive on one half and the Opera House photo on the other.
6. **Six encode shards.** The 30 units are round-robin’d across 6 threads (`lane 0` gets cuts 1, 7, 13…). Six lanes were faster on this PC than three (154s vs 182s). Whisper was kept off during encode: two speech workers had pushed the picture pass from 130s to 173s.
7. **Audio in parallel.** `AudioDirectorAgent.build_master_audio_and_sfx` starts at t=0: concat the 11 beats, compose the crime score, sidechain-duck it under the voice, loudnorm to −14 LUFS. On the fast pass that took 80.9s and finished while the pictures were still encoding.
8. **Concat + mux.** `output/build_opera_house_4k/v_concat.txt` lists `unit_01.mp4` … `unit_30.mp4`. FFmpeg stream-copies them to `raw_video.mp4`, then copies the mastered AAC on top. A/V drift on the QA pass was 0.058s.
9. **Proof sheet.** Thirty frames are grabbed in parallel (6 threads) into `OperaHouse_1987_FakeCBI_Proof.jpg`.

### The 30-cut map

| Beat | Spoken job | Pictures |
|---|---|---|
| 1 Hook | 26 officers, none real | 3-photo pinboard, split screen (Marine Drive + Opera House), gold still, RBI still, Marine Drive clip |
| 2 | Times of India ad, Taj interviews | Times building, dossier cards, second night clip |
| 3 | 26 recruits at Nariman Point | Taj, Nariman Point |
| 4 | Fake ID cards | Bar chart, Zaveri Bazaar |
| 5 | Bus at Opera House | CBI headquarters, warrant cards, Crawford Market |
| 6 | Phones cut, gun collected | Taxi, Flora Fountain |
| 7 | Guards vs the crew sealing cases | Trace dossier, file-trace clip |
| 8 | 45 minutes, Rs 35 lakh, “wait here” | 3-photo board (taxi, Marine Drive, High Court) after the Claude pass; was a single gold inset before |
| 9 | Taxi vanishes at Vile Parle | Route map, night-road clip, Vile Parle station |
| 10 | No prints, alias, fake Kerala address | Aftermath cards, police-lights clip, Marine Drive |
| 11 Loop | File still open, back into the hook | Timeline, then taxi + Nariman Point (gold still removed from the ending) |

Graphics in that map: pinboard, four card dossiers, one chart, one route, one timeline, one second pinboard. That is 9 procedural graphics. Unique photos stay in the 10–25 band the mix checker requires. No three photos sit in a row without a graphic or a clip between them.

### HUD on every cut

`_build_hud_overlay_4k` draws, at 2160×3840:

- Top-left badge with a colored dot (no emoji).
- A big number only on the first cut of a beat (`26 FAKE CBI`, `RS 35 LAKH`, …).
- A Devanagari caption card shaped by FFmpeg libass / HarfBuzz, sitting in the safe band, not in the bottom 22% or the right 14%.
- A one-line source credit.

Captions are one card per beat. The Apollo producer can split that card per cut (`EditingDirectorAgent.split_caption_per_cut`). This episode does not do that yet. The on-screen line stays with the beat.

## 2. Improvements the AI applied by itself

These ran without a hand edit of the timeline. They are in the producer and the QA report `output/build_opera_house_4k/quality_upgrades_report.json`.

| Check | What it changed |
|---|---|
| Speech-boundary snapper | 18 cut points moved, 15 mid-word splits removed |
| HD gate | Refused sub-HD stills and clips; used the cache when the file was already big enough |
| `validate_mix` | Refused the render unless duration, photo count, graphic count, licenses, and 1.0–5.0s cuts all passed |
| Hybrid QA | Score 89.5 before and after the encode. Resolution, loudness, and drift are measured on the MP4 |
| Gemini frame critic | 6 frames. Score 8.3/10. It flagged the ending: the same jewellery still sat on screen too long (`LOW_VISUAL_VARIETY` at 102.2s, pacing variety 5/10) |
| Cover | `OperaHouse_1987_FakeCBI_Front.jpg` from the Opera House still plus the “26 MEN • ZERO REAL” line |

The critic note is why the ending no longer repeats the gold still, and why beat 8 is a second three-photo board instead of one inset photo.

What the AI did **not** do on the fast pass: the Hindi speech-match check. A full-video Whisper pass had scored a nonsense 99% word error (Devanagari vs Whisper’s spelling) and, when run beside the encoder, slowed the picture by about 40 seconds. It stays off so the encode can finish inside four minutes. That is a known hole, not a passing grade.

## 3. Three photos in one frame, motion, and what is not 3D

`build_multi_photo_collage_board` in `short_video_pipeline/viral_hook_studio.py` builds one 4K frame from **three** photos:

- Large left still, top-right still, bottom-right still.
- Red thread and three pins between them.
- An alert pill (`26 OFFICERS • ZERO WERE REAL` on the open, `45 MINUTES • THEN THE TAXI` on the haul board).
- Labels stay in the upper safe area.

The function stops at three. A fourth and fifth photo are ignored. There is no 5-up layout in this repo. The split-screen hook is a second “more than one image” device: one moving clip plus one still, not a photo grid.

Motion on stills is 2.5D, not a 3D scene. The Apollo / Claude renderer (`render_still_unit_4k_i420`) pushes YUV420 into Intel QSV and can add:

- `fx_mode` 1 crisis shake, 2 radar scan, 3 pulse, 0 smooth Ken Burns
- a color grade (crisis red, cold blue, gold payoff, or natural)
- a progress position from `prog0` to `prog1`

`CinematographerAgent.assign_fx_and_grade` picks those from the act name. Hook cuts shake or pulse. Payoff and loop cuts pulse or scan with the gold grade. Everything else scans or stays smooth. This episode’s stills and graphics now go through that path. Clips still use the older clip compositor. No mesh, no generated 3D model, no new AI video clip was created for this case. The short clips are the two Wikimedia timelapses and the three existing B-roll files.

## 4. How the Claude Apollo pipeline builds a video, and what this episode now shares

`produce_apollo13_video.py` is the Claude 5-agent cut. `short_video_pipeline/cinematic_engine_v2.py` is the shared brain. Apollo 13’s cold 4K pass was 221 seconds with QA 96.5.

| Piece | Apollo / Claude | Opera House after this change |
|---|---|---|
| Director | `AIDirectorAgent` flags the same source reused inside four cuts | Not called. The ending repeat was fixed by hand from the critic note |
| Camera | `CinematographerAgent.assign_fx_and_grade` plus HD batch | FX and grade are assigned. HD upgrade is a 4-wide thread pool |
| Edit | Cut snap **and** a fresh caption line on every cut | Cut snap only. One caption card per beat |
| Audio | Master starts at t=0, awaited only at mux | Same, via `AudioDirectorAgent` |
| Speech check | Per-beat Whisper overlapped with the encode | Off during encode (it stole Quick Sync time) |
| Stills | Rust `photo_i420`, 3 rust threads, FX, grade, progress | Same call, `render_still_unit_4k_i420` |
| Encode width | 3 Quick Sync lanes on that machine | 6 lanes here. 3 lanes measured slower (182s vs 154s) |
| Buffer staging | All 4K frames built first, then encode, then the frame is freed | Frame is built inside the encode thread |
| Critic | Gemini on the finished file, non-blocking if the quota is gone | Same, 6 frames, overlapped with the loudness QA |

Still not copied, on purpose until a pass needs them:

- Per-cut caption splitting. Needs one HarfBuzz card per cut, not per beat.
- `AIDirectorAgent` auto-swap when a photo repeats inside four cuts. The gold repeat was removed manually.
- Staging every 4K frame before encode. It saves RAM thrash on Apollo; this episode’s 154s encode did not need it.
- A 4- or 5-photo frame. The pinboard code would have to grow a new layout. Today it is three.

## 5. Files

| File | Role |
|---|---|
| `produce_opera_house_crime_video.py` | This episode’s stitch, shards, FX, and two 3-photo boards |
| `produce_apollo13_video.py` | Claude reference producer |
| `short_video_pipeline/cinematic_engine_v2.py` | The five agents |
| `short_video_pipeline/fast_4k_renderer.py` | `photo_i420` encode |
| `short_video_pipeline/viral_hook_studio.py` | 3-photo pinboard and the split hook |
| `assets/crime_opera_house_1987/` | Voice, photos, clips, `shot_plan.json` |
| `output/build_opera_house_4k/quality_upgrades_report.json` | Snap list, QA, critic |
| `OperaHouse_1987_FakeCBI_Heist_Master.mp4` | Master |
| `OperaHouse_1987_FakeCBI_Front.jpg` | Cover |
| `OperaHouse_1987_FakeCBI_Proof.jpg` | 30-cut sheet |

## 6. Limits

- Locations are real Wikimedia places (Opera House, Taj, Nariman Point, Marine Drive, a Premier Padmini taxi). They illustrate the public story. They are not crime-scene photographs from 19 March 1987.
- The police, highway, and “file trace” clips are dramatization.
- Hindi speech-to-text was not scored on the fast master.
- The pinboard holds three photos. A five-photo frame is not in the renderer.
- “3D” here means the 2.5D shake, scan, pulse, and Ken Burns in `photo_i420`.
