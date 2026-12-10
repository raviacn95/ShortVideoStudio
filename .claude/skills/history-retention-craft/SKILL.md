---
name: history-retention-craft
description: Production and retention techniques taken from two reference creators (Genius History's Japan film, Nitish Rajput's Hindi explainer): cold-open hooks, on-screen evidence, sound design, pacing, credibility and sponsor handling. Use when scripting or editing an explainer/documentary video and you want it to hold attention.
---

# Retention craft (checklist)

Reference analysis (Dec 2026; observations of the videos, not guarantees of results):
- Genius History "The ENTIRE History of Japan in 20 Minutes" (1.4M views): faceless, illustrated scenes + maps, cinematic AI voice over the author's own script, era chapters (Jomon 0:59 ... modern 18:41), music that changes with the era, diegetic sfx (thunder, swords, trains), colour shift muted -> neon for modernisation, discloses AI use and lists books in the description.
- Nitish Rajput "How Israel Changed Gaza Forever" (47 min, 6.7M views in 3 days): on-camera Hindi presenter in a dim studio cut with 3D maps, document close-ups with the key clause highlighted, source names on screen, a running date timeline, glitch/whoosh/stamp sfx, open-loop teases, a mid-roll sponsor segment, no standard like/subscribe outro.

## Apply
1. Hook in the first 5-9 s: a concrete, visceral claim, then 3-4 hard-cut real images with a flash and a caption each (see `HOOK` in runs/japan overlay). Numbers in the first 30 s.
2. Anchor the viewer in time: a persistent era strip plus a duration line that counts up.
3. Show evidence: real photos/prints/maps with a visible credit; stamps for turning points (thud sfx); a "further reading" line (not "sources" unless verified).
4. Change the picture every 3-6 s (card, map pin, pan, zoom, scene change); never hold a static frame longer than ~8 s.
5. Sound: whoosh on every scene change, paper/shutter on cards, pop on map pins, stamp thud, tick per callout character, era-specific diegetic cue (sword = samurai, thunder = Mongol storm, steam = Meiji), era-specific music with 2.5 s crossfades; music ducked under voice.
6. Open loops: end a scene on the question the next scene answers ("लेकिन ...").
7. Close with a callback to the hook line, not a begging CTA; put the loop line right before the replay.
8. Sponsors: if any, one clearly separated segment; do not blur it into the facts.
9. Disclose: AI/synthetic voice, reconstructions, and image licences (credits file).

## Added after the v4 Japan pass (personal feeling + structure)
- Chapter arc to copy from long-form Japan films: Jomon/Yayoi -> Yamato state -> Buddhism + Shinto -> Heian court -> samurai/Kamakura -> Mongol invasions -> Nobunaga/Hideyoshi/Ieyasu -> Tokugawa closure -> Meiji (feudal to industrial in one generation) -> Russo-Japanese war -> WWII -> Hiroshima/Nagasaki -> postwar miracle. Give each chapter one human-scale line and one mood tag.
- Show the feeling on screen: hero face follows the line's mood, and a "भाव" chip on the timeline names it. Alternate light and heavy moods so grief never runs unbroken.
- Timeline = era boxes (name + kanji) + dated milestone rail + a moving sun marker; years count up when an era starts.
- Prompt template for the writer (Claude): "Write N lines for scene S in Hindi; each line = (spoken with years as words, caption with digits, mood from the 12). Include one 'सोचिए' line per three scenes, one nuance line where historians disagree, one cost line after each triumph. Return Python tuples."
