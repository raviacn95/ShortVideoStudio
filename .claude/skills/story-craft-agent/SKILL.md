---
name: story-craft-agent
description: Write a 30-60 second true-story reel from a researched brief - pick the genre and hook that performed on the account, outline top-down (logline, characters, beats, lines), plant and pay off set-ups, track what the viewer knows, strip AI-sounding filler, then lint. Use after story-research-agent and before voicing/rendering.
---

# Story craft agent (adapted ideas, our own wording)

Input: `facts.tsv` + the 10-line brief from `story-research-agent`. Output: `runs/<name>/script.txt` (one spoken line per row), `story.py` BEATS, `caption.txt`. Check with `python scripts/story_lint.py runs/<name>/script.txt --facts runs/<name>/facts.tsv --target 45`.

## Steps
1. **Genre pick (our data).** Survival-against-the-clock and object-mystery stories with a concrete number beat Hindi business/news explainers on this account (Apollo 513 and 384 views, burnt car 459 vs explainers about 130). Hook wording and posting time moved the same story 10x, so write 3 hook variants and choose with the user. See memory `reel-performance-genres`.
2. **Top-down outline (Dramatron).** Logline (one line) -> characters/objects -> 6-9 beats -> spoken lines. Do not write lines before the beats are fixed.
3. **Beat shape for 45 s.** hook (number or object, 6 s) -> who/when -> cause -> stakes -> turning point -> resolution with the cost -> one comment question. Each beat 3-6 s, one picture change per beat, line at most about 8 s at 2.5 words per second.
4. **Plant and pay off (oh-story foreshadow tracker).** Tag a set-up `[plant:name]` and its payoff `[pay:name]` (Gimli: "the runway is a race track" is planted early as "the old air base", paid when the plane lands among people). The linter fails an unpaid plant.
5. **Author-truth vs viewer-knows (oh-story two timelines).** Keep a 2-column note: what happened vs what the viewer has been told so far. Reveal the cause after the stakes, not before.
6. **Short-drama discipline (shuohao-skills / short-drama-factory).** One character goal per reel, a reversal in the last third, the last line is a question the comment box can answer. Characters and props named once and kept identical in every beat.
7. **De-AI pass (oh-story).** Remove stock openers and filler (the linter has the list), vary line openings, prefer one concrete noun over an adjective, numbers as words for the voice and digits on screen.
8. **Script-to-scene split (stickman-video-director, MoneyPrinterTurbo).** For each line decide: real photo, real clip, code-drawn scene, or Flow prompt; add the credit text. Real media first, drawing only when no free licence exists.
9. **Safe CTA.** The last line must not contain a Meta auto-DM keyword (roadmap, prompt, link, pdf, send, video, yes, info, want, need). Ask a question people answer in their own words.
10. **Lint, then voice.** Fix every ERROR; read WARNs. Then `make.py` with the Rv Hindi voice. Show the user before any posting; posting is only via our headless Instagram script after an explicit yes.

## Human thread (every story needs one)
A true story lands harder when one real person is in one concrete moment: the pilot who also flew gliders, the teenager on a bicycle
who barely got out of the way. Rules:
- The person and the moment come from `facts.tsv`. Tag the line `[f:N] [person]`; `story_lint.py` errors if a `[person]` line cites no fact and
  warns if the script has none.
- Never invent thoughts, quotes, feelings, ages, names or "he looked at his wife". If the source does not say it, the line does not say it.
  A person's own account is told as "X said".
- Research for it on purpose: while researching, search the sources for first officer, crew, passengers, locals, a named witness.
  A named person that only one site gives is allowed but stays single-sourced in facts.tsv and in the caption.
- Prefer a small physical detail (a bicycle, a handover, a sailplane) over an adjective. Put the person before the payoff, not after.
- A creator voice is separate: one `[opinion]` line in the first person ("this part stays with me") is fine, but it must not claim experience the channel does not have.

## Tools (all in `scripts/`, tests in `tests/`)
- `hook_variants.py hooks.txt`: write 3+ candidate hooks, rank them by a checklist (number, odd-object list, clock, loss, length, stock opener). A checklist, not a prediction; pick by taste.
- Tag every script line with the facts it rests on: `[f:1,2]` (rows of facts.tsv), or `[opinion]` / `[cta]`. `fact_cover.py script.txt facts.tsv` fails on an uncited line or a bad row number and warns on unused facts and single-sourced facts. `story_lint.py` ignores these tags.
- Fact-checker pass: after lint and coverage pass, run the `story-fact-checker` agent (`.claude/agents/story-fact-checker.md`) on script.txt + facts.tsv. It judges meaning (overstated, merged, wrong unit) and cannot edit.
- Reels render word-by-word subtitles: `make.py` calls `word_timing.word_times()` per line (estimated from the voice clip's real speech span, good to a fraction of a second) and the page underlines the current word.
- Google Flow slot: drop clips in `runs/<name>/flow/` named `flow_s<beat number>_<name>.mp4` (beat numbers as in `flow_shotlist.txt`). `make.py` extracts frames (`flow_slot.py`), replaces that beat's drawn scene and adds the on-screen label "कलात्मक पुनर्निर्माण · AI-जनित वीडियो". Only the user can generate in Flow.
- After posting: `reel_stats.py snapshot` (read-only, uses the posting script's Instagram sign-in, about once a day), `tag CODE GENRE` to correct a guessed genre, `report` for median/best views per genre. Edit `runs/stats/genre_rules.json` to change the keyword guesses.

## What each repo contributed (and what we left out)
| Repo | Taken | Left out |
|---|---|---|
| Dramatron | logline -> characters -> beats -> lines hierarchy | the original code and prompts; its 2022 model setup |
| oh-story-claudecode | files as memory, foreshadow tracker, two timelines, de-AI scan, trend-chart scan idea | Chinese web-novel platform packs and 36 genre packs (not our market) |
| shuohao-skills / short-drama-factory | single goal + reversal + cliff-end structure, consistent character/prop sheet | 60-100 episode series machinery |
| inkos (AGPL) | idea of separate skills per format and local retrieval over story memory | all code and prompts: AGPL would pull our repo under AGPL, so ideas only |
| stickman-video-director | script -> scene list with a model-vs-code engine choice | stickman art style; we already render in code |
| MoneyPrinterTurbo | topic -> script -> subtitles -> voice flow, words-per-second pacing | the whole app (we have a better-fitted pipeline and Rv voice) |
| crewAI | role split (researcher, writer, fact-checker, editor) as separate passes | the framework itself; adds dependencies and API cost for no gain here |
