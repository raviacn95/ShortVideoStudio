# VIRAL_SHORTS_BIBLE.md
> Production rules, script formulas, visual direction and pipeline spec for AI/programmatic Shorts.
> Supplied by the user on 2026-12-05 as a synthesis of public retention patterns (RicksClips3000,
> ujustbuiltit, I3eniii). The view counts it quotes are the source's claims, not verified here.
> Learn structure only: never copy another channel's stories, characters, art or music.

## Where each rule lives in ShortVideoStudio

| Bible rule | Pipeline |
|---|---|
| 3 archetypes (A paradox stickman, B fail-fix diorama, C vector fable) | series `paradox_stickman`, `failfix_diorama`, `vector_fable` (`configs/series.yaml`), Flux looks in `visuals.options.ai_styles` |
| Beat sheets 1-3 | `make-video` skill section 1b (mapped onto the 10 writer lines) |
| Zero intro, zero jargon (hard) | `studio/story/viral_rules.py` -> writer file rejected + QA `script_rules` |
| But/so pivot, "you" immersion, no "and then" (soft) | same lint, reported in QA `script_rules.soft` |
| No static frames / hook motion | QA `hook_motion` (`studio/qa/viral_checks.py`), cinema camera moves on every frame |
| Lighting tells time | `cinema.LOOKS` noon / sunset / tungsten / moon via `visuals.options.act_looks` |
| Red failure / green-yellow payoff colour cues | captions `fail_color` / `fix_color` (`configs/brand.yaml`), Flux style prompts for B |
| Caption safe zone x 80-920, y 260-1420 | `brand.caption_box` (`studio/assemble/ass.py`) + QA `safe_zone`; callout card moved to `CALLOUT_TOP = 0.19` |
| 1-3 words, pop 1.0 -> 1.08 | `brand.captions.words_max: 3`, `pop: 108` |
| BGM ducked under narration, librosa beats.json, beat-snapped hits | `studio/assemble/beatsync.py`, `assemble.options.bgm_series` |
| Deterministic physics step(1/fps) | `fx3d/src/scene.js` (Three.js + Rapier + postprocessing) |
| -14 LUFS, true peak <= -1 dBTP | QA `audio` (`configs/qa.yaml`) |

Not covered yet: the 45-75 s duration target (series are 10 lines x <= 4 s, so ~30-40 s), one continuous
diorama camera without cuts (B), SVG puppet rigs / pixelfx (C), Blender MCP assets, and the auto-scout /
pattern-miner stages.

---

## 1. The 2026 Algorithm Reality (Non-Negotiable Targets)
YouTube Shorts ranking prioritizes **Engaged Views** (viewers who stay past 3 seconds) and **Satisfaction Signals** (rewatches, shares, saves) over raw clicks. Re-uploads and low-effort slideshows are suppressed.

- **Format:** `1080x1920` (9:16), `30 fps` (or `60 fps` for 3D camera sweeps)
- **Target Duration:** `45s – 75s` (sweet spot for story arcs and high average percentage viewed)
- **Hook Retention Goal:** > 80% past `00:03`
- **Average View Duration (AVD) Goal:** > 90%–105% (engineered via late payoff + loopable/rewatchable endings)
- **Audio Loudness:** `-14 LUFS` integrated, true peak `≤ -1.0 dBTP`

## 2. The 3 Proven Formats (Choose One Per Channel)

### Archetype A: The 2.5D Paradox Stickman
- **Core Hook:** A counterintuitive paradox or historical/psychological anomaly.
- **Visual Style:** Flat, bold-outlined 2D stickmen with oversized round heads and rapid expression swaps composited inside **cinematic, cel-shaded 3D environments** with grounded shadows and shallow depth of field.
- **Why It Wins:** Instant readability of stickmen plus the prestige of 3D cinema, plus absurd visual gags.

### Archetype B: The 3D "Failure → Fix" Engineering Diorama
- **Core Hook:** First-principles invention (*"If you put stones across a stream..."*).
- **Visual Style:** **One continuous 3D isometric diorama**. No jump cuts; objects drop, snap, crack, or morph procedurally in front of the viewer.
- **Why It Wins:** No characters or lip-sync needed (easiest to automate); "city-builder" satisfaction.

### Archetype C: The 2D Vector Dignity Fable
- **Core Hook:** An "irrational act" in the first 3 seconds.
- **Visual Style:** Flat 2D layered SVG puppets, torn-paper transitions, ambient particles (snow, flour, dust), and **one high-contrast visual continuity anchor** (e.g., a red string) that ties the opening to the twist.
- **Why It Wins:** Emotional shares and comments via a **Mirror Callback** in the final 10 seconds.

## 3. Master Scriptwriting Formulas

### Global Scripting Rules
1. **Zero Intro / Zero Branding:** Start mid-action or mid-paradox at `00:00.0`. Never say *"Welcome back,"* *"Today we're talking about,"* or *"Did you know?"*
2. **Word Count:** `115 – 175 words` for a 55–70s Short (~2.3–2.6 words/second).
3. **Second-Person Immersion ("You"):** Place the viewer inside the scene.
4. **Zero-Jargon Audio Rule:** Say *"deep water pushes harder"*, not *"hydrostatic pressure"*. Put technical terms in the description.
5. **The "But / Therefore" Connector:** Every 6–10 seconds pivots on **"but"** (new complication) or **"so/therefore"** (new fix). Never *"and then..."* lists.

### Beat Sheet 1: The 4-Beat Paradox Engine
| Time | Beat | Function |
|---|---|---|
| `00:00–00:05` | **Paradox Hook** | State an impossible-sounding rule or outcome while the camera tracks high-speed motion. |
| `00:05–00:20` | **Viewer Immersion & Humiliation** | Put *you* in the scenario; let *you* fail comically. |
| `00:20–00:36` | **Escalation + Hidden Clue** | Deepen the absurdity, then drop one hyper-specific visual clue. |
| `00:36–00:57` | **The "You See..." Bridge & Payoff** | Pivot to a relatable modern reflex, then reveal the real mechanism in the final 10 seconds. |

### Beat Sheet 2: The 5-Step Failure → Fix Ladder
| Time | Beat | Function |
|---|---|---|
| `00:00–00:10` | **Attempt 1 → Fail 1** | Simple naive solution fails visibly (red highlight/leak). |
| `00:10–00:22` | **Fix 1 → Fail 2** | Patching Fail 1 causes a bigger failure. |
| `00:22–00:36` | **Fix 2 → Fail 3** | Scaling up introduces a physics constraint shown via cutaway. |
| `00:36–00:48` | **Fix 3 → Stagnation** | It works, *but* does no useful work yet. |
| `00:48–01:00` | **Final Mechanism → Ego Payoff** | Add the final part, show the real-world result, close with *"You just built a [X]."* |

### Beat Sheet 3: The Mirror-Callback Fable
| Time | Beat | Function |
|---|---|---|
| `00:00–00:06` | **Irrational Act** | Protagonist does something foolish while others laugh; introduce the **Visual Anchor**. |
| `00:06–00:26` | **Hidden Rule & Ritual** | Reveal the emotional reason and establish a **Signature Catchphrase**. |
| `00:26–00:42` | **Escalation + Time Skip** | Sacrifice deepens, then jump years to the lowest point. |
| `00:42–01:00` | **Double Reveal** | Stranger arrives → reveals the anchor → reveals the hidden truth. |
| `01:00–01:15` | **Mirror Callback + Moral** | Flip the catchphrase back onto the protagonist; end with one quotable 10-word moral. |

## 4. Visual, Camera & Anti-Slop Rules
- **No Static Frames:** Something moves on every frame (push-in, parallax, particles, bounce).
- **Shot Length:** `2.0s – 4.5s` per beat (or a continuous glide in diorama mode).
- **Lighting Tells Time:** noon (Act 1) → golden sunset (Act 2) → warm tungsten interior (Act 3) → cool moonlight (twist).
- **Visual Metaphors > Literal B-Roll:** Animate the concept (pressure arrows, glowing cracks, cutaways, speed lines).
- **Colour cues:** failure `#FF3B30`; fix/payoff `#FFD60A` or `#34C759`; flow arrows `#0A84FF` (water/air), `#FF9F0A` (heat/energy).
- **Anti-slop:** no generic stock AI faces (consistent rigs or locked character sheets); no captions in the bottom 22% or right 15%.
- **Safe Zone:** captions and key props inside `x: 80–920`, `y: 260–1420` on `1080x1920`.

## 5. Audio, Foley & Caption Engineering
1. **Tactile foley > loud music:** every visual action gets a synced SFX; BGM ducked `-18` to `-24 dB` under narration.
2. **Word-level captions:** 1–3 words at a time, bold sans-serif, thick outline, pop `1.0 → 1.08` on the active word, colour-coded failure/payoff words.
3. **Beat-synced transitions:** librosa `beats.json`; snap wipes, speed lines and physics drops to beats.

## 6. Pipeline Architecture (source spec)
```text
[1. AUTO-SCOUT] yt-dlp + YouTube API + Reddit RSS (views/subs >= 5, age <= 14 d, 25-75 s)
[2. PATTERN MINER] LLM extracts hook_type, beat timestamps, visual motif, callback rule
[3. STORYBOARD DIRECTOR] strict JSON + this bible: proven skeleton + fresh story seed
[4. AUDIO & BEAT ENGINE] TTS + librosa + FFmpeg: voice, words.json, beats.json, master
[5. VISUAL RENDERER] A: 2D fable (Remotion + SVG rigs + pixelfx); B: 2.5D/3D (Blender MCP + Three.js + Rapier + postprocessing)
[6. QA GATE & EXPORT] motion in 0-2 s, -14 LUFS, caption safe zone, 1080x1920 MP4
```

## 7. Pre-Publish QA Checklist
- [ ] 0–3 s hook: immediate motion and an unanswered question.
- [ ] Mute test: the visual anchor is followable with sound off.
- [ ] Jargon audit: technical terms only in the description.
- [ ] Physics/timing lock: animations stepped at `1 / fps`.
- [ ] Audio mix: narration clear over SFX/BGM at `-14 LUFS`.
- [ ] Safe zone: nothing under the title area or the right-side buttons.
- [ ] Originality: story 100% original; only the beat skeleton is reused.
