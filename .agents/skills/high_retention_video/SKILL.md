---
name: high_retention_video
description: Production blueprint for generating viral, high-retention 9:16 vertical explainer shorts with hybrid vector infographics, real archival proof, Devanagari safe-zone typography, and pattern interrupts.
---

# High-Retention Video Production Skill

This skill documents the automated assembly of vertical explainer shorts engineered for maximal audience retention, visual punch, and infinite replay loops.

## Core Formula

```text
[0.0-1.5s Instant Hook] -> [Unseen Physics Vector Schematics] -> [5-7s Pattern Interrupts] -> [Archival Proof Punch] -> [Seamless Loop Ending]
```

## Production Pipeline Steps

1. **Audio Synthesis with SSML Prosody:**
   - Model: `hi-IN-MadhurNeural` (or `hi-IN-SwaraNeural`) for standard documentary; Chatterbox-Multilingual or IndicF5 for RV custom voice.
   - Cadence: `rate="+0%"` for natural, deliberate documentary delivery.
   - Micro-pauses: `<break time="250ms"/>` before revelations, punchlines, and numerical facts.
   - Technical phonetics: Acronyms spelled out (`ए-तीन-सौ-अस्सी`, `पी-एस-आई`, `जेट ए-वन`).
   - Music bed ducked to `-14 LUFS` (`-15.4 dB` mean volume, `-1.5 dB` peak volume) with a 120Hz high-pass filter.
   - Infinite loop endings: Final spoken line flows directly back into the opening hook sentence.

2. **Visual Engine (Hybrid Vector × Archival):**
   - 18 sub-shots per video (2 cuts per beat, ~3.5–5s per cut).
   - ~70% multi-stop vector schematics (cross-sections, force vectors, kinetic equations).
   - ~30% authentic archival photography (Wikimedia Commons, 9:16 centered, vignette graded, standard proof badge).
   - Big number callouts: 140–180px bold monospace typography for critical numerical facts (`250 TONNES`, `8 PSI`, `-47°C`, `100,000 V`).
   - Zero emoji in typography overlays: use SVG geometric indicator dots `●`.

3. **Safe Zone Overlay & Typography:**
   - 1080×1920 canvas.
   - Caption card width: 880px, left anchor at `x = 75px` (leaving >125px clear margin from right edge for UI buttons).
   - Card vertical position: `y = 1240px` (leaving bottom 360px completely empty for platform UI).
   - Dual-color word highlighting with HarfBuzz Devanagari rendering.

4. **Hardware Encoding (Intel QSV):**
   - `ffmpeg -c:v h264_qsv -b:v 5500k -preset veryfast` (with `libx264` fallback).
   - Dynamic Ken Burns choreographies (`punch_zoom`, `zoom_in`, `zoom_out`, `pan_up`, `pan_right`, `pan_left`).
   - Pattern interrupts: Quick 0.3s punch zooms or flash cuts at 5–7s boundaries.
   - Turnaround target: Under 90–120 seconds per video.
