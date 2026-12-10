---
name: story-research-agent
description: Research a true-story reel or documentary before writing it - plan sub-questions from several viewpoints, search in parallel, keep only useful context, build a source ledger and a fact table, and stop at a stated depth. Use before scripting any factual reel (survival, crime, business, history) so every claim has a source.
---

# Story research agent (adapted ideas, our own wording)

Run it as: planner -> parallel searchers -> filter -> ledger -> fact table -> `scripts/story_lint.py --facts`.
Free tools only: WebSearch/WebFetch, `scripts/research_media.py` (pictures), Wikimedia Commons (`free-history-assets`).

## Steps
1. **Question tree (STORM, gpt-researcher).** Turn the topic into 6-10 sub-questions asked from different viewpoints: the person involved, an official report, a sceptic, a safety/engineering expert, the aftermath. Write them down before searching.
2. **Breadth then depth (dzhng/deep-research).** Round 1: 3-4 searches per question (breadth 3). Round 2 only for questions whose answers disagree or are thin (depth 2). Stop at depth 2; say what was left unchecked.
3. **Parallel and filtered (gpt-researcher).** Search sub-questions in the same turn. Keep only passages that answer a sub-question; drop the rest. Never paste whole articles into the script.
4. **Source ledger.** One row per claim in `runs/<name>/facts.tsv`: `claim<TAB>source URL<TAB>checked yes/no<TAB>note`. `checked=yes` only when a second independent source agrees. A person's own account is written "X said". Disputed numbers are left out or marked as disputed in the voice line.
5. **Primary first.** Official reports, archives (CBC, NTSB, court records, company filings) before blogs and Wikipedia; Wikipedia only as a pointer to them.
6. **Surprise scan.** List the 3 facts a viewer would not guess (a number, an object, a reversal). The hook comes from here; keep them as the numeric/object hooks that did best on the account.
7. **Pictures in parallel.** For each beat note a real photo/clip need and its licence; no free match -> code-drawn scene or a Flow prompt. Credits go on screen and in `credits.txt`.
8. **Hand-off.** Output `facts.tsv`, a 10-line brief (hook fact, turning point, resolution, cost, one open question), and the image list. Then `story-craft-agent`.

## Tools (all in `scripts/`, tests in `tests/`)
- `net_cache.py`: every download goes through `fetch(url, cache_dir)`: disk cache, spacing per host, Retry-After backoff, no retry on 401/403/404. Never hand-roll `urlopen` loops (Wikimedia answered a burst with 429).
- `source_check.py runs/<name>/facts.tsv [--update]`: opens each source, looks for the row's `keywords` (5th column; write Latin names/figures as the page spells them, needed for Hindi claims), prints PASS/WEAK/FAIL, and with `--update` marks only double-sourced claims (two PASS rows on different sites) `checked=yes`. A PASS means the terms appear, not that the page proves the claim. Sites that reset automated connections (CBC did) show FAIL: read them in a browser and say so; do not list them as checked.
- `research_notes.py`: `import facts.tsv --story NAME`, `add`, `search "units mix-up"`, `list`. A shared SQLite note store in `runs/research/notes.db`; search it before researching a new story, import facts after.

## Hard rules
- No claim without a row in the ledger; no ledger row without a URL.
- Do not state who is to blame unless an official finding says so; use "the report found".
- Never fabricate quotes, numbers, dates; if two sources differ, give the range or skip it.
- Sensitive stories (deaths, crime victims): facts only, no gore, no named private persons beyond the public record.

## What each repo contributed (and what we left out)
| Repo | Taken | Left out |
|---|---|---|
| gpt-researcher | planner -> parallel searchers -> filter -> cited report | its server, UI, paid-API defaults |
| STORM / Co-STORM | multi-viewpoint questions, outline-before-writing | its pipeline code (needs its own LM stack; stale since Sep 2025) |
| dzhng/deep-research | breadth/depth knobs, follow-up questions | the TypeScript loop |
| hyperresearch | notes-as-files memory so research survives a context reset; fetch-search-synthesize split | its CLI/vault tooling (overlaps our `runs/` files) |
| Alibaba DeepResearch | the idea of long-horizon browsing with a stop rule | the model and training stack (needs GPUs) |
