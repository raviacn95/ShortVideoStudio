# Video Creation Standards & High-Retention Guidelines (Comprehensive Living Playbook)

This document codifies all feedback, architectural decisions, and performance benchmarks established from the project's inception to the present date. All automated video creation workflows must adhere strictly to these principles.

---

## 1. Retention & Hook Architecture (The Viral Rhythm)
- **0.0–1.5s Immediate Hook:**
  - Never open on a channel logo, title card, or slow black-to-transparent fade.
  - The strongest visual, spoken hook, and primary on-screen keyword slam must hit simultaneously at `t = 0.0s`.
  - Use high-curiosity or counter-intuitive framing.
- **Pattern Interrupts Every 5–7 Seconds:**
  - Attention drops sharply after 4–5 seconds of monotonic footage.
  - Inject a pattern interrupt every 5–7 seconds: rapid zoom punch (`punch_zoom`, 0.3s scale jump), camera direction flip (`zoom_in`, `zoom_out`, `pan_up`, `pan_right`, `pan_left`), sound whoosh/riser hit, or keyword color slam.
- **Seamless Infinite Loop Ending:**
  - Never conclude with a generic "Thanks for watching" or trailing silence.
  - End on a spoken line that rhythmically and syntactically leads directly back into the opening hook sentence. This maximizes replay loops and algorithmic watch-time scoring.
- **Dual Sub-Shot Pacing (The 2-Cut Rule):**
  - Divide every script beat (~10–12s) into 2 distinct visual cuts (`_a` wide/context, `_b` macro/cutaway, ~3.5–5.0s per cut).
  - Never allow any single static graphic to stay on screen for more than 5 seconds (18 cuts per ~60–120s video).

---

## 2. Hybrid Visual Engine (50-60% Real Photographic Evidence × 40-50% Vector Physics)
- **Real Photographic Evidence Ratio (50%–60%):**
  - Exactly 10 out of 18 cuts per video (55.6%) must be verified real-world photographs or archival evidence from Wikimedia Commons.
  - Placed at: Hook (Beat 1a), Real-world maintenance/inspection, Context view, Macro proof, Historical/Safety escalation, and Real Test Operations.
- **Physics Schematics (40%–50%):**
  - Use rich, multi-layered Kurzgesagt/Ghibli-style vector artwork for concepts invisible to the naked eye (internal fuel lines, force vectors, pressure arrows, molecular equations, voltage loops).
  - Full-bleed multi-stop atmospheric radial and linear gradients (`#071526`, `#F59E0B`, `#38BDF8`).
- **Unified Photographic Styling & Zero Emoji:**
  - Grade all real photos with matching slate vignette (`#0B131E` base tone) to eliminate patchy aesthetic clashes.
  - Identical top-left documentary badge positioning: `(x=70, y=90)`.
  - NEVER pass Unicode emojis (`📸`, `✈️`, `⚡`, `🛠️`, `🛡️`) to HarfBuzz/PIL/Canvas text engines (they render as empty tofu boxes `[]`). Use clean ASCII tags (`● ACTUAL AIRCRAFT`, `● ARCHIVAL 1954`, `● REAL MACRO`, `● LIVE TEST`) with SVG geometric indicator dots.
- **Big Number Full-Screen Treatments:**
  - When key physical metrics occur (`8 PSI`, `100,000 V`, `-47°C`, `250 TONNES`), give them full-screen 140–180px bold monospace typography with glowing energy rings and force arrows.

---

## 3. Safe Zone Compliance (Social Platform UI Protection)
- **Vertical 9:16 Canvas (1080×1920):**
  - **Top 12% (0 to 230px):** Kept clear of body text (reserved for subtle documentary badges or platform status headers).
  - **Bottom 22% (1500 to 1920px):** CRITICAL SAFE ZONE. Keep 100% clear of all subtitles and essential visual focal points. This area is occluded by platform UI (creator username, caption description, audio track title, and seek bar).
  - **Right Edge 14% (930 to 1080px):** Keep 100% clear of subtitles. This area is occluded by platform interaction buttons (Like, Comment, Share, Bookmark, Audio Disc).
  - **Subtitle Placement:** Subtitle cards must be anchored between `y = 1200px` and `y = 1480px` with a maximum width of `880px` and left anchor at `x = 75px` (leaving >125px clear margin on the right).

---

## 4. Audio Synthesis, Mastering & Voice Options
- **Voice Models & Clones:**
  - **Documentary Production (Standard):** `edge_tts` `hi-IN-MadhurNeural` (or `hi-IN-SwaraNeural`) with natural documentary cadence (`rate="+0%"`).
  - **Custom Clone (RV Voice):** Chatterbox-Multilingual (500M) or AI4Bharat IndicF5 (~330M) using reference wavs in `voices/rv_hindi.wav` and `voices/rv_english.wav`.
- **SSML Prosody & Micro-Pauses:**
  - Inject `<break time="250ms"/>` to `<break time="350ms"/>` before major reveals, punchlines, and numerical callouts.
  - Phoneticize technical acronyms (e.g. `ए-तीन-सौ-अस्सी` for A380, `पी-एस-आई` for PSI, `जेट ए-वन` for Jet A-1).
- **Mastering & Loudness Standards:**
  - Clean 120Hz high-pass filter (HPF) on speech to remove low-end rumble and proximity effect.
  - Duck background music bed by `-18 dB` to `-20 dB` under voiceovers.
  - Master overall mix to broadcast standard `-14 LUFS` (`mean_volume` around `-15.4 dB`, `max_volume` at `-1.5 dB`, zero digital clipping).

---

## 5. Performance, Parallelism & Turnaround Standards
- **Hardware Acceleration:**
  - Always encode via Intel QSV (`ffmpeg -c:v h264_qsv -b:v 5500k -preset veryfast`) with automatic fallback to `libx264`.
  - Concurrently render multi-video batches using `ThreadPoolExecutor(max_workers=3)`.
- **Single-Panel Motion Compositing:**
  - Avoid 1,500+ PNG browser screenshot loops; composite single high-resolution panels with FFmpeg dynamic scale/crop motion filters to produce complete 18-cut videos in under **70–90 seconds total**.

---

## 6. Scientific Precision & Content Hedging
- Explicitly name specific grades and materials (e.g. `Jet A-1` fuel freezing at `-47°C`).
- Always hedge variable or estimated metrics (e.g. *"लगभग हज़ारों"* / "about thousands" for wildlife impacts, *"आमतौर पर लगभग डेढ़ मीटर"* / "typically about 1.5m" for transmission line spacing).
- Treat viral retention strategies as testable engineering hypotheses to be benchmarked against completion rate, average percentage viewed (APV), and loop rate.

---

## 7. Knowledge-Driven Filmmaking Engine & Rules 14–17
- **Dynamic Knowledge Queries:**
  - Query procedural rules dynamically from `knowledge/*.yaml` via `KnowledgeEngine`:
    - `knowledge.camera_move("curiosity")`
    - `knowledge.retention_pattern("engineering")`
    - `knowledge.thumbnail_strategy("aviation")`
- **Rule 14: Visual Evidence Validation:**
  - Every factual beat must have at least one verifiable matching evidence asset with confidence score >= 0.85. No evidence = fail QA.
- **Rule 15: Thumbnail Intelligence:**
  - Do not merely pick the sharpest frame. Score candidate frames across Curiosity (35%), Object Prominence (25%), Contrast (20%), and Readability (20%).
  - Automatically export top 5 covers: `cover_01.jpg`, `cover_02.jpg`, `cover_03.jpg`, `cover_04.jpg`, `cover_05.jpg`.
- **Rule 16: Story Arc Validation:**
  - Every script must pass: `Mystery -> Context -> Escalation -> Reveal -> Payoff`.
  - Reject flat "Fact Fact Fact" scripts.
- **Rule 17: Evidence Over Aesthetics:**
  - Correct authentic historical/scientific image > Sleek generic or AI-hallucinated image.
