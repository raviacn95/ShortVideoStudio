---
name: free-history-assets
description: Fetch free, licence-checked history images from Wikimedia Commons and free map outlines from Natural Earth for videos, with credits and a cartoon-ink version of each image. Also researches a documentary topic (timeline, scenes, licensed pictures, videos, archives, logos, maps, timeline JSON). Use when a video needs real photos, prints, scrolls or maps without paid stock, or when asked to find B-roll or research visuals for a documentary.
---

# Free history assets (runs/japan/assets)

- `search.py "query" ...` lists Commons file titles with licence, size, author (use exact titles afterwards; free-text search is fuzzy). Retries on HTTP 429.
- `fetch.py`: edit `FILES = {key: "Commons file title"}`; it downloads a 1280 px copy to `web/img/<key>.jpg`, accepts only Public domain / CC0 / CC BY / CC BY-SA, writes `credits.json`, and builds `<key>_c.jpg` (bilateral + posterize + ink edges + paper tint) used for the cartoon-to-photo reveal.
- `mapdata.py`: Natural Earth 50m countries -> simplified rings -> `web/map.js` (`const MAP`). Change `KEEP` for other regions; the centroid filter keeps only the east-asia pieces, so adjust it for other maps.
- Always send a User-Agent that names the tool, not the person; throttle (2 s between downloads).
- Credits: show a small line on each card (author + licence) and ship `credits.txt` with the video. CC BY-SA needs the attribution line; never use images with unclear or NC licences.
- Pick sensitive images carefully (war, disaster): documentary photo, respectful crop, no gore.

## Research a whole documentary

```powershell
python scripts/research_media.py "Wadia Group"
```

- `--lang hi` for a Hindi article, `--script script.txt` (one scene per sentence), `--page URL` (repeatable) to
  collect pictures from a site with Crawl4AI, `--scenes N`.
- Output `runs/research/<topic>/`: `report.html` (open and look at every picture), `timeline.json`,
  `research.json`, `credits.txt`. Links only: nothing is downloaded.
- Pictures are matched by article and title, not by looking at them. Replace wrong or wrong-era ones.
- A scene with no free match carries an image prompt instead.
- "check rights" items (archives, crawled pages) never go into the timeline.
- Pexels, Pixabay and Firecrawl are searched only when their key is in `.env`.
