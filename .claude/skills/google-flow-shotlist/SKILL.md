---
name: google-flow-shotlist
description: Prepare free Google Flow (Veo) shot prompts and a character reference for key moments of a video, so the user can generate a few AI clips with their own free daily credits and drop them into the film. Use when the user wants Google Flow, Veo, or AI video shots for story binding while keeping creation free.
---

# Google Flow shot list (free tier only, user runs it)

Facts checked Dec 2026 (support.google.com/flow/answer/16526234): non-subscribers get **50 credits/day free**; Veo 3.1 Lite costs ~10 credits per generation, so expect ~5 short clips a day; paid plans are not needed and not assumed. Prices and models change, so recheck that page before promising anything.

Rules
- Claude cannot sign in to the user's Google account (no credentials), so the **user** generates clips in Flow; Claude prepares prompts and the reference image and places the downloaded mp4s.
- Spend credits only on moments the code-drawn comic cannot show: storm over the Mongol fleet, black ships entering Edo bay, first Shinkansen, Tokyo night. Never generate bombings or victims; use the Hiroshima peace flame / memorial instead.
- Keep character binding: give Flow the Taro reference sheet (`web/hero_test.html` sheet export) as an Ingredient image and repeat the same 2-line style block in every prompt ("flat ukiyo-e inspired cartoon, thick ink outlines, warm paper palette, 16:9, no text").
- Prompt shape: subject + action + camera + light + sound cue, 8 s max. Put the scene index in the file name (`flow_s6_storm.mp4`) and keep the scene's narration length in mind (clip is overlaid as a card or intercut, 3-6 s).
- Output rule: label such scenes "artistic reconstruction" on screen or in the description.
