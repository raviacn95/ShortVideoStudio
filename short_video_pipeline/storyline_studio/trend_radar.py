"""
trend_radar.py — Multi-Platform No-Key Trend Discovery (last30days-skill pattern)
=================================================================================
Discovers trending topics (topic-less OR topic-scoped over the last 30 days)
across zero-key live sources:
1. Hacker News (Algolia front_page + 30-day search)
2. Reddit (hot JSON + 30-day search JSON across crime, India, science, space, tech)
3. Polymarket (Gamma API live 24h volume & crowd probability odds)
4. Google News RSS (live breaking journalism & India/world surges)
5. Wikimedia Pageviews Top API (real-world spike validation)
6. Optional YouTube search/transcripts via local `yt-dlp` (zero API key)

Flags cross-platform convergence via token-overlap clustering, classifies best-fit
ShortVideoStudio niche preset, and extracts quotable "Best Takes" + source URLs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import re
from typing import Any, Dict, List, Optional
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


STOP_WORDS = {
    "about", "after", "again", "against", "because", "before", "being", "between",
    "could", "first", "found", "from", "have", "here", "into", "just", "more",
    "most", "other", "over", "said", "says", "some", "such", "than", "that",
    "their", "them", "then", "there", "these", "they", "this", "those", "through",
    "under", "very", "what", "when", "where", "which", "while", "with", "would",
    "year", "years", "will", "were", "india", "indian",
}

NICHE_SUBREDDITS: dict[str, tuple[str, ...]] = {
    "all": ("science", "space", "technology", "TrueCrime", "india", "Damnthatsinteresting"),
    "crime": ("TrueCrime", "UnresolvedMysteries", "india", "LegalAdviceIndia"),
    "science": ("science", "space", "engineering", "Damnthatsinteresting"),
    "tech": ("technology", "MachineLearning", "singularity", "cybersecurity"),
    "sports": ("Cricket", "sports", "IPL"),
}


@dataclass
class TrendTopic:
    topic: str
    platforms: List[str]
    velocity_score: float
    convergence_flag: bool
    best_takes: List[str] = field(default_factory=list)
    source_urls: List[str] = field(default_factory=list)
    niche_hint: str = "cosmic_documentary"
    engagement_raw: float = 0.0
    polymarket_odds: Optional[str] = None


def _keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{4,}", text.lower())
    return {w for w in words if w not in STOP_WORDS}


def _classify_niche(title: str, platform: str) -> str:
    low = f"{title} {platform}".lower()
    if any(k in low for k in ("murder", "police", "arrest", "scam", "fraud", "crime", "court", "fir", "truecrime")):
        return "investigative_crime_hindi"
    if any(k in low for k in ("cricket", "ipl", "wickets", "century", "stadium", "kohli", "bumrah")):
        return "cricket_thriller"
    if any(k in low for k in ("ai ", "gpu", "chip", "model", "llm", "cyber", "hack", "quantum", "robot", "hackernews")):
        return "tech_breakthrough"
    if any(k in low for k in ("moon", "mars", "nasa", "isro", "space", "black hole", "galaxy", "rocket")):
        return "cosmic_documentary"
    if any(k in low for k in ("war", "196", "197", "198", "ancient", "history", "rescue", "trapped")):
        return "history_survival"
    return "tech_breakthrough"


class TrendRadar:
    @staticmethod
    def _fetch_json(url: str, timeout: int = 6) -> Any:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "ShortVideoStudio-TrendRadar/2.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    @staticmethod
    def _fetch_text(url: str, timeout: int = 6) -> str:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "ShortVideoStudio-TrendRadar/2.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")

    def _collect_hackernews(self, topic: Optional[str] = None) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        try:
            if topic:
                ts_30d = int((datetime.now(timezone.utc) - timedelta(days=30)).timestamp())
                q = urllib.parse.quote(topic)
                url = (
                    f"https://hn.algolia.com/api/v1/search?query={q}"
                    f"&tags=story&numericFilters=created_at_i>{ts_30d}&hitsPerPage=12"
                )
            else:
                url = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=12"
            hn = self._fetch_json(url)
            for h in hn.get("hits", []):
                title = (h.get("title") or "").strip()
                if not title:
                    continue
                pts = float(h.get("points") or 40)
                cmts = float(h.get("num_comments") or 10)
                out.append({
                    "title": title,
                    "platform": "hackernews",
                    "score": pts + cmts * 1.5,
                    "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                    "take": f"HN ({int(pts)} pts, {int(cmts)} comments): {title}",
                })
        except Exception:
            pass
        return out

    def _collect_reddit(self, niche: str = "all", topic: Optional[str] = None) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        if topic:
            try:
                q = urllib.parse.quote(topic)
                rd = self._fetch_json(f"https://www.reddit.com/search.json?q={q}&sort=top&t=month&limit=10")
                for child in rd.get("data", {}).get("children", []):
                    d = child.get("data", {})
                    title = (d.get("title") or "").strip()
                    sub = d.get("subreddit") or "all"
                    if title:
                        sc = float(d.get("score") or 50)
                        cmts = float(d.get("num_comments") or 10)
                        out.append({
                            "title": title,
                            "platform": f"reddit/r/{sub}",
                            "score": sc * 0.25 + cmts * 1.2,
                            "url": f"https://reddit.com{d.get('permalink', '')}",
                            "take": f"r/{sub} ({int(sc)} upvotes, {int(cmts)} comments): {title}",
                        })
            except Exception:
                pass
            return out

        subs = NICHE_SUBREDDITS.get(niche, NICHE_SUBREDDITS["all"])
        for sub in subs:
            try:
                rd = self._fetch_json(f"https://www.reddit.com/r/{sub}/hot.json?limit=5")
                for child in rd.get("data", {}).get("children", []):
                    d = child.get("data", {})
                    title = (d.get("title") or "").strip()
                    if title and not d.get("stickied"):
                        sc = float(d.get("score") or 80)
                        cmts = float(d.get("num_comments") or 15)
                        out.append({
                            "title": title,
                            "platform": f"reddit/r/{sub}",
                            "score": sc * 0.25 + cmts * 1.2,
                            "url": f"https://reddit.com{d.get('permalink', '')}",
                            "take": f"Top on r/{sub} ({int(sc)} upvotes): {title}",
                        })
            except Exception:
                continue
        return out

    def _collect_polymarket(self, topic: Optional[str] = None) -> List[Dict[str, Any]]:
        """Pulls active real-money prediction markets from Polymarket Gamma API (no key)."""
        out: List[Dict[str, Any]] = []
        try:
            url = (
                "https://gamma-api.polymarket.com/markets"
                "?active=true&closed=false&order=volume24hr&ascending=false&limit=18"
            )
            markets = self._fetch_json(url)
            if not isinstance(markets, list):
                return out
            topic_terms = _keywords(topic) if topic else set()
            for m in markets:
                q = (m.get("question") or "").strip()
                if not q:
                    continue
                if topic_terms and not (_keywords(q) & topic_terms):
                    continue
                vol24 = float(m.get("volume24hr") or 0.0)
                prices_raw = m.get("outcomePrices") or "[]"
                odds_str = ""
                try:
                    prices = json.loads(prices_raw) if isinstance(prices_raw, str) else prices_raw
                    if prices:
                        yes_pct = round(float(prices[0]) * 100.0, 1)
                        odds_str = f"YES {yes_pct}%"
                except Exception:
                    pass
                slug = m.get("slug") or ""
                out.append({
                    "title": q,
                    "platform": "polymarket",
                    "score": min(1200.0, vol24 / 1000.0 + 120.0),
                    "url": f"https://polymarket.com/event/{slug}" if slug else "https://polymarket.com",
                    "take": f"Polymarket (${int(vol24):,} 24h vol, {odds_str or 'live odds'}): {q}",
                    "polymarket_odds": odds_str,
                })
        except Exception:
            pass
        return out

    def _collect_google_news_rss(self, topic: Optional[str] = None, niche: str = "all") -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        try:
            if topic:
                q = urllib.parse.quote(topic)
                url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
            elif niche == "crime":
                url = "https://news.google.com/rss/search?q=India+police+arrested+case+murder+scam+when:30d&hl=en-IN&gl=IN&ceid=IN:en"
            else:
                url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
            xml_txt = self._fetch_text(url)
            root = ET.fromstring(xml_txt)
            for idx, item in enumerate(root.findall(".//item")[:10]):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                source = (item.findtext("source") or "Google News").strip()
                if title:
                    out.append({
                        "title": title,
                        "platform": "google_news",
                        "score": max(60.0, 260.0 - idx * 18.0),
                        "url": link,
                        "take": f"{source}: {title}",
                    })
        except Exception:
            pass
        return out

    def _collect_wikipedia_top(self) -> List[Dict[str, Any]]:
        """Pulls yesterday's highest-traffic Wikipedia articles (validates mass curiosity)."""
        out: List[Dict[str, Any]] = []
        try:
            day = datetime.now(timezone.utc) - timedelta(days=2)
            url = (
                f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
                f"en.wikipedia/all-access/{day:%Y/%m/%d}"
            )
            data = self._fetch_json(url)
            articles = data.get("items", [{}])[0].get("articles", [])
            for a in articles[:25]:
                art = (a.get("article") or "").replace("_", " ").strip()
                if not art or art.startswith(("Main Page", "Special:", "Wikipedia:", "Portal:")):
                    continue
                views = int(a.get("views") or 0)
                out.append({
                    "title": art,
                    "platform": "wikipedia_top",
                    "score": min(900.0, views / 800.0),
                    "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(art.replace(' ', '_'))}",
                    "take": f"Wikipedia traffic spike ({views:,} views/day): {art}",
                })
        except Exception:
            pass
        return out

    def cluster_and_score(self, raw_items: List[Dict[str, Any]], limit: int = 10) -> List[TrendTopic]:
        """Clusters cross-platform items using keyword Jaccard overlap and computes velocity."""
        clusters: List[tuple[set[str], TrendTopic]] = []
        for item in raw_items:
            title = item["title"]
            kws = _keywords(title)
            matched: Optional[TrendTopic] = None
            for c_kws, topic_obj in clusters:
                if not kws or not c_kws:
                    continue
                overlap = len(kws & c_kws)
                union = len(kws | c_kws)
                if overlap >= 2 or (union > 0 and (overlap / union) >= 0.38):
                    matched = topic_obj
                    c_kws.update(kws)
                    break

            if matched is not None:
                if item["platform"] not in matched.platforms:
                    matched.platforms.append(item["platform"])
                    matched.convergence_flag = len(matched.platforms) >= 2
                matched.velocity_score = round(min(10.0, matched.velocity_score + 1.25), 2)
                matched.engagement_raw += float(item.get("score") or 0.0)
                if item.get("take") and item["take"] not in matched.best_takes:
                    matched.best_takes.append(item["take"])
                if item.get("url") and item["url"] not in matched.source_urls:
                    matched.source_urls.append(item["url"])
                if item.get("polymarket_odds") and not matched.polymarket_odds:
                    matched.polymarket_odds = item["polymarket_odds"]
            else:
                raw_sc = float(item.get("score") or 80.0)
                vel = round(min(9.6, 5.0 + min(4.6, raw_sc / 180.0)), 2)
                t = TrendTopic(
                    topic=title,
                    platforms=[item["platform"]],
                    velocity_score=vel,
                    convergence_flag=False,
                    best_takes=[item["take"]] if item.get("take") else [],
                    source_urls=[item["url"]] if item.get("url") else [],
                    niche_hint=_classify_niche(title, item["platform"]),
                    engagement_raw=raw_sc,
                    polymarket_odds=item.get("polymarket_odds"),
                )
                clusters.append((set(kws), t))

        topics = [t for _, t in clusters]
        topics.sort(key=lambda x: (x.convergence_flag, len(x.platforms), x.velocity_score), reverse=True)
        return topics[:limit]

    def discover_trending(
        self,
        limit: int = 10,
        topic: Optional[str] = None,
        niche: str = "all",
        include_polymarket: bool = True,
        include_wikipedia: bool = False,
    ) -> List[TrendTopic]:
        """
        Runs topic-less OR topic-scoped 30-day discovery across HN, Reddit, Polymarket,
        Google News RSS, and optionally Wikipedia Pageviews (zero API keys needed).
        Falls back to curated high-velocity topics when offline.
        """
        raw_items: List[Dict[str, Any]] = []
        raw_items.extend(self._collect_hackernews(topic=topic))
        raw_items.extend(self._collect_reddit(niche=niche, topic=topic))
        raw_items.extend(self._collect_google_news_rss(topic=topic, niche=niche))
        if include_polymarket:
            raw_items.extend(self._collect_polymarket(topic=topic))
        if include_wikipedia and not topic:
            raw_items.extend(self._collect_wikipedia_top())

        if not raw_items:
            return self._offline_curated_trends()[:limit]
        return self.cluster_and_score(raw_items, limit=limit)

    @staticmethod
    def _offline_curated_trends() -> List[TrendTopic]:
        return [
            TrendTopic(
                topic="First AI Supercomputer Operating Autonomously on the Moon",
                platforms=["reddit/r/space", "hackernews"],
                velocity_score=9.4,
                convergence_flag=True,
                best_takes=["384,000 km away, Earth signal lag makes real-time human driving impossible."],
                niche_hint="cosmic_documentary",
            ),
            TrendTopic(
                topic="Latur Rs 1 Crore Fake-Death Insurance Murder Cracked By Single SMS",
                platforms=["google_news", "reddit/r/india"],
                velocity_score=9.3,
                convergence_flag=True,
                best_takes=["Police cyber trace on one new SIM message caught the 'dead' accused alive."],
                niche_hint="investigative_crime_hindi",
            ),
            TrendTopic(
                topic="NASA 40 kW Nuclear Fission Reactor Plan for Lunar South Pole Base",
                platforms=["reddit/r/space", "reddit/r/science"],
                velocity_score=9.1,
                convergence_flag=True,
                best_takes=["14-day lunar nights freeze solar panels; nuclear fission keeps the base alive."],
                niche_hint="cosmic_documentary",
            ),
            TrendTopic(
                topic="Deep-Sea Oxygen Discovery Without Sunlight ('Dark Oxygen')",
                platforms=["reddit/r/science", "hackernews"],
                velocity_score=8.9,
                convergence_flag=True,
                best_takes=["Polymetallic nodules on the ocean floor split seawater like natural batteries."],
                niche_hint="tech_breakthrough",
            ),
        ]


trend_radar = TrendRadar()
