---
name: history-story-binding
description: Bind a history/explainer video into one felt story: a named narrator persona, a mood on every line, a chapter arc with a turning point, second-person "imagine" beats, and a "how this was made" disclosure. Use when scripting or revising a documentary so it feels personal and not like a list of dates.
---

# Story binding (what turned runs/japan from a date list into a story)

1. **Persona**: the hero is a named guide (Taro, "अपने देश की कहानी"). Introduce him once in scene 0 with a nameplate; he changes dress per era (say so in one line: "हर दौर में उसी ज़माने के कपड़े").
2. **Arc, not list**: one question in the hook (what survived?), 3-4 turning points (Mongol storm, closed doors, atom bombs, recovery), each with a before-feeling and an after-feeling. Close by answering the hook and handing the viewer one comment prompt.
3. **Mood per line** (vo.py 4th tuple field): calm curious awe proud worry fear grief determined hope joy shock wistful. Alternate: never more than 3 lines of the same mood in a row; follow grief with hope; put `shock` on betrayals/arrivals, `wistful` on culture beats. The mood drives the hero's face and the "भाव" chip on the timeline.
4. **Second-person beats**: at least one "सोचिए ..." line per 3 scenes that puts the viewer at human scale (a village at the first rice harvest, people on the shore before the Mongol fleet). Frame guesses as guesses ("होगा", "रहा होगा").
5. **Character beats beat dates**: three unifiers become three nameplated heroes + the cuckoo saying, which carries more than three dates would. Flag sayings as "मशहूर कहावत".
6. **Honest balance**: add one line of nuance where historians disagree (typhoon's real role), and one cost line after a triumph (Meiji: samurai lost their status; Russo-Japanese win: empire's price).
7. **Hard subjects**: facts first, one grief line, one memory line (Hiroshima peace flame), no gore, low rumble not explosion sfx.
8. **Disclosure block** for the description (true to this pipeline): researched/written with Claude; narration is a free offline AI voice (Kokoro) reading the script; images are credited Wikimedia Commons photos cartoonised locally, plus code-drawn comic scenes; some scenes are artistic reconstructions; list `credits.txt`; books are *further reading* unless each fact was actually checked against them.
9. Save a `description.txt` next to the video with chapter timestamps (from `timeline.json` scene starts) and the disclosure.
