# ShortVideoStudio Agent Guidelines & Quality Rules (Comprehensive Living Playbook)

All automated video generation pipelines in this workspace must adhere strictly to the following standards codifying all user feedback and architectural decisions:

1. **Immediate Hook (0.0-1.5s):** Start with the strongest visual, spoken hook, and primary on-screen keyword simultaneously. No introductory title cards or logos.
2. **Dual Sub-Shot Pacing (18 Cuts per Video):** Split each beat into 2 sub-shots (`_a` wide/context, `_b` macro/cutaway, ~3.5–5s/cut). Never allow a static frame to stay on screen for >5s.
3. **Pattern Interrupts (5-7s):** Introduce a camera punch (`punch_zoom`), scale pulse, sound whoosh, or color flash every 5–7 seconds to maintain dopamine engagement and prevent audience drop-off.
4. **Loop Endings:** End videos on a seamless line that connects directly back into the opening hook to encourage infinite replay loops.
5. **Safe Zone Compliance:**
   - Keep bottom 22% (y > 1500px) and right edge 14% (x > 930px) completely clear of subtitles and essential UI.
   - Position Devanagari caption cards between `y = 1200px` and `y = 1480px` with a maximum width of `880px` and left anchor at `x = 75px`.
6. **No Unicode Emojis in Text Renderers:** Never use emojis in PIL/HarfBuzz overlays without an emoji font (they cause tofu boxes `[]`). Use clean ASCII tags `[ EVIDENCE ]` with colored geometric SVG dots `●`.
7. **Big Number Treatments:** Key metrics (`8 PSI`, `100,000 V`, `-47°C`, `250 TONNES`) must receive full-screen 140-180px bold monospace typography callouts.
8. **Hybrid Visual Balance (50-60% Real Photographic Evidence):** Exactly 50% to 60% of visual cuts (10 out of 18 cuts = 55.6%) must be verified real-world photographs or archival evidence from Wikimedia Commons, harmonized with vector schematics via a unified slate vignette (`#0B131E`) and identical top-left badge geometry `(x=70, y=90)`.
9. **Voice Prosody & Audio Mastering:** 
   - Use SSML micro-pauses (`<break time="250ms"/>`) before reveals and phoneticize technical acronyms (`ए-तीन-सौ-अस्सी`, `पी-एस-आई`, `जेट ए-वन`).
   - Clean 120Hz HPF, ducked background music, mastered to `-14 LUFS` (`-15.4 dB` mean volume, `-1.5 dB` peak volume, zero clipping).
   - Voice choices: **STRICT `Rv Audio` ONLY** (`voices/rv_audio/`, sub-minute parallel OpenVoice v2 + Indian neural prosody, or VoiceStudio `366cef60`) for ALL videos with **zero fallbacks** to generic stock neural voices (`strict_rv_only=True`).
10. **Scientific Precision & Hedging:** State fuel types specifically (`Jet A-1` at -47°C), hedge variable figures (`typically 1.5m spacing`, `about thousands`), and frame retention optimization as testable A/B hypotheses.
11. **Speed & Parallelism:** Use Intel QSV hardware encoding (`h264_qsv`), batch multi-threading (`ThreadPoolExecutor`), and single-panel motion compositing to finish full 18-cut videos in under 2–3 minutes total.
12. **Knowledge-Driven Architecture:** Query procedural filmmaking rules dynamically from `knowledge/*.yaml` via `KnowledgeEngine` rather than hardcoding static rules.
13. **Rule 14: Visual Evidence Validation:** Every factual beat must have at least one verifiable matching evidence asset with confidence score >= 0.85. No evidence = fail QA.
14. **Rule 15: Thumbnail Intelligence:** Score candidate frames across Curiosity, Object Prominence, Contrast, and Readability; automatically export top 5 covers (`cover_01.jpg` to `cover_05.jpg`).
15. **Rule 16: Story Arc Validation:** Scripts must follow `Mystery -> Context -> Escalation -> Reveal -> Payoff`. Reject flat "Fact Fact Fact" scripts.
16. **Rule 17: Evidence Over Aesthetics:** Correct authentic historical/scientific image > Sleek generic or AI-hallucinated image.
17. **Rule 18: Mandatory Multi-Media Real Asset Minimums:** Every generated video must include a strict minimum of **7–10 verified real photographs/archival images** AND **at least 2 real short video clips** (e.g. live-action archival footage, dynamic timelapses, or physical phenomenon recordings). All real media must be framed for 9:16 vertical delivery, color-harmonized with the dark slate vignette (`#0B131E`), and badged with top-left documentary HUD tags `(x=70, y=90)`.
18. **Rule 19: Non-Negotiable True 9:16 HD Media & Clips Mandate (`hd_media_enhancer` + QA `RULE-13`):** Every photo and video clip entering the pipeline must deliver at least **`1080x1920` effective pixels inside a 9:16 vertical crop** (`height >= 2000px` for 16:9 photos; native `1080x1920` for video clips). Sub-HD downloads must be automatically restored via Real-ESRGAN (`SRVGGNetCompact` DNI for stills, `realesrgan-ncnn-vulkan` `realesr-animevideov3` + `hqdn3d` for video frames, identity-safe face check, and Contrast Adaptive Sharpening `CAS`), and `HybridVideoQACritic` `RULE-13` blocks rendering if any asset fails HD verification.
