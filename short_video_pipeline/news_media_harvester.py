"""
news_media_harvester.py — Editorial News Channel & Blogger Image Harvester
==========================================================================
Integrates open-source GitHub extraction packages:
- AndyTheFactory/newspaper4k (lead top_image + article metadata parsing)
- adbar/trafilatura (robust og:image / metadata fallback)
- ranahaani/GNews + SSujitX/google-news-url-decoder + deedy5/ddgs
  (discovers & decodes live Indian/global news channels, regional portals & blogs)

Key safeguards:
- Multi-threaded extraction (ThreadPoolExecutor) for fast harvesting.
- Lead-image-only extraction (top_image / og:image / twitter:image) so sidebar
  ads and unrelated thumbnails are excluded.
- Strict domain denylist, stock-watermark rejection, relevance keyword gate,
  MD5 deduplication, and victim-identity filename exclusion.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import warnings
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Sequence
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from gnews import GNews
from googlenewsdecoder import gnewsdecoder
from newspaper import Article, Config as NewspaperConfig
from PIL import Image, ImageDraw, ImageFont, ImageOps
import trafilatura

warnings.filterwarnings("ignore")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

BAD_DOMAINS = (
    "answers.com", "quora.com", "pinterest.", "facebook.com", "instagram.com",
    "x.com", "twitter.com", "youtube.com", "youtu.be", "tiktok.com",
    "linkedin.com", "maps.google", "google.com", "bing.com", "amazon.",
    "flipkart.", "justdial.", "indiamart.", "shutterstock.", "gettyimages.",
    "alamy.", "istockphoto.", "dreamstime.", "123rf.", "depositphotos.",
)

BAD_IMG_PATTERNS = re.compile(
    r"(logo|avatar|icon|favicon|sprite|placeholder|default[-_]|blank|spacer|1x1|"
    r"shutterstock|gettyimages|alamy|istockphoto|dreamstime|123rf|depositphotos|rawpixel|"
    r"chatgpt|dall[-_]?e|midjourney|ai[-_]?generated|"
    r"subscribe|whatsapp|telegram|facebook|twitter|share|banner-ad|doubleclick|googlesyndication|"
    r"fallback|no[-_]?image|breaking[-_]?news[-_]?default|\.svg)",
    re.IGNORECASE,
)


def _domain_of(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _is_blocked_domain(url: str) -> bool:
    d = _domain_of(url)
    return not d or any(b in d for b in BAD_DOMAINS)


def _decode_gnews_url(g_url: str) -> str:
    if "news.google.com" not in g_url:
        return g_url
    try:
        dec = gnewsdecoder(g_url, interval=0.2)
        if dec and dec.get("status") and dec.get("decoded_url"):
            return dec["decoded_url"]
    except Exception:
        pass
    return ""


def _fetch_bing_news_rss(query: str, max_items: int = 8) -> List[Dict]:
    out: List[Dict] = []
    rss_url = f"https://www.bing.com/news/search?q={urllib.parse.quote(query)}&format=rss"
    try:
        r = requests.get(rss_url, headers={"User-Agent": UA}, timeout=8)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:max_items]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            # Bing news RSS wraps target URL in &url=...
            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
            real_u = parsed.get("url", [link])[0]
            pub = (item.findtext("{http://schemas.microsoft.com/news/2017}Source") or _domain_of(real_u)).strip()
            date = (item.findtext("pubDate") or "")[:16]
            if real_u and not _is_blocked_domain(real_u):
                out.append({
                    "article_url": real_u,
                    "direct_image": "",
                    "title": title,
                    "publisher": pub,
                    "date": date,
                    "kind": "bing_news_rss",
                })
    except Exception:
        pass
    return out


def discover_reporting_sources(
    news_queries: Sequence[str],
    image_queries: Sequence[str] = (),
    max_per_query: int = 8,
) -> List[Dict]:
    """Discovers news articles and direct editorial/blog images via DDGS + GNews + Bing RSS."""
    items: List[Dict] = []
    seen_urls: set[str] = set()

    def _add(entry: Dict) -> None:
        key = entry.get("direct_image") or entry.get("article_url") or ""
        if key and key not in seen_urls:
            seen_urls.add(key)
            items.append(entry)

    # 1. Google News (English + Hindi) with fast parallel googlenewsdecoder (capped)
    gnews_raw: List[Dict] = []
    for lang in ("en", "hi"):
        try:
            gn = GNews(language=lang, country="IN", max_results=min(5, max_per_query))
            for q in news_queries[:2]:
                for g in gn.get_news(q) or []:
                    raw_u = (g.get("url") or "").strip()
                    if raw_u:
                        gnews_raw.append({
                            "raw_u": raw_u,
                            "title": (g.get("title") or "").strip(),
                            "pub": (g.get("publisher") or {}).get("title") or "",
                            "date": (g.get("published date") or "")[:16],
                            "kind": f"gnews_{lang}",
                        })
        except Exception as exc:
            print(f"  ⚠️ GNews({lang}) note: {exc}")

    def _resolve_gn(entry: Dict) -> Dict | None:
        raw_u = entry["raw_u"]
        decoded = _decode_gnews_url(raw_u) if "news.google.com" in raw_u else raw_u
        if not decoded or _is_blocked_domain(decoded):
            return None
        return {
            "article_url": decoded,
            "direct_image": "",
            "title": entry["title"],
            "publisher": entry["pub"] or _domain_of(decoded),
            "date": entry["date"],
            "kind": entry["kind"],
        }

    with ThreadPoolExecutor(max_workers=6) as gpool:
        for resolved in gpool.map(_resolve_gn, gnews_raw[:16]):
            if resolved:
                _add(resolved)

    # 2. Bing News RSS
    for q in news_queries:
        for b in _fetch_bing_news_rss(q, max_items=max_per_query):
            _add(b)

    # 3. DDGS News + Editorial Images (channels & blogs)
    try:
        with DDGS() as ddgs:
            for q in news_queries[:4]:
                try:
                    for res in ddgs.news(q, region="in-en", max_results=max_per_query):
                        u = (res.get("url") or "").strip()
                        if not u or _is_blocked_domain(u):
                            continue
                        _add({
                            "article_url": u,
                            "direct_image": (res.get("image") or "").strip(),
                            "title": (res.get("title") or "").strip(),
                            "publisher": (res.get("source") or _domain_of(u)).strip(),
                            "date": (res.get("date") or "")[:10],
                            "kind": "ddgs_news",
                        })
                except Exception:
                    pass

            for iq in image_queries:
                try:
                    for res in ddgs.images(iq, region="in-en", safesearch="moderate", max_results=max_per_query):
                        img_u = (res.get("image") or "").strip()
                        src_u = (res.get("url") or "").strip()
                        if not img_u or _is_blocked_domain(src_u or img_u):
                            continue
                        if BAD_IMG_PATTERNS.search(img_u):
                            continue
                        _add({
                            "article_url": src_u or img_u,
                            "direct_image": img_u,
                            "title": (res.get("title") or iq).strip(),
                            "publisher": (res.get("source") or _domain_of(src_u or img_u)).strip(),
                            "date": "",
                            "kind": "ddgs_press_blog_img",
                        })
                except Exception:
                    pass
    except Exception as exc:
        print(f"  ⚠️ DDGS note: {exc}")

    return items


def _extract_lead_image_newspaper_trafilatura(entry: Dict) -> Dict | None:
    """Uses newspaper4k + trafilatura + og:image to pull ONLY the verified lead editorial photo."""
    img_url = entry.get("direct_image") or ""
    art_url = entry.get("article_url") or ""
    title = entry.get("title") or ""
    pub_date = entry.get("date") or ""
    domain = _domain_of(art_url) or _domain_of(img_url)

    if not img_url and art_url:
        cfg = NewspaperConfig()
        cfg.browser_user_agent = UA
        cfg.request_timeout = 8
        cfg.fetch_images = False
        try:
            art = Article(art_url, config=cfg)
            art.download()
            art.parse()
            title = title or (art.title or "")
            if art.publish_date:
                pub_date = pub_date or str(art.publish_date)[:10]
            if art.top_image and not BAD_IMG_PATTERNS.search(art.top_image):
                img_url = art.top_image
        except Exception:
            pass

    if not img_url and art_url:
        try:
            html = trafilatura.fetch_url(art_url) or ""
            if html:
                meta = trafilatura.extract(html, output_format="json", with_metadata=True)
                if meta:
                    mj = json.loads(meta)
                    title = title or mj.get("title", "")
                    if mj.get("image") and not BAD_IMG_PATTERNS.search(mj["image"]):
                        img_url = mj["image"]
                if not img_url:
                    soup = BeautifulSoup(html, "lxml")
                    for attr in [{"property": "og:image"}, {"name": "twitter:image"}]:
                        tag = soup.find("meta", attrs=attr)
                        if tag and tag.get("content"):
                            cand = urllib.parse.urljoin(art_url, tag["content"].strip())
                            if not BAD_IMG_PATTERNS.search(cand):
                                img_url = cand
                                break
        except Exception:
            pass

    if not img_url or not img_url.startswith("http") or BAD_IMG_PATTERNS.search(img_url):
        return None
    if _is_blocked_domain(img_url):
        return None

    return {
        "article_url": art_url,
        "img_url": img_url,
        "domain": domain,
        "publisher": entry.get("publisher") or domain,
        "title": title.strip(),
        "date": pub_date,
        "kind": entry.get("kind", "news_channel"),
    }


def harvest_news_and_blog_images(
    news_queries: Sequence[str],
    image_queries: Sequence[str],
    out_dir: Path,
    manifest_out: Path,
    sheet_out: Path | None = None,
    max_images: int = 24,
    relevance_keywords: Sequence[str] = (),
    exclude_terms: Sequence[str] = (),
) -> List[Dict]:
    """Parallel harvest from news channels & blogs with deduplication & contact sheet QA."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("press_*.jpg"):
        old.unlink()

    discovered = discover_reporting_sources(news_queries, image_queries, max_per_query=8)
    print(f"🔎 Discovered {len(discovered)} reporting channel & blogger leads (GNews + Bing RSS + DDGS)")

    with ThreadPoolExecutor(max_workers=10) as pool:
        extracted = [r for r in pool.map(_extract_lead_image_newspaper_trafilatura, discovered) if r is not None]

    rel_re = re.compile("|".join(re.escape(k) for k in relevance_keywords), re.IGNORECASE) if relevance_keywords else None
    ex_re = re.compile("|".join(re.escape(t) for t in exclude_terms), re.IGNORECASE) if exclude_terms else None

    seen_hashes: set[str] = set()
    seen_imgs: set[str] = set()
    harvested: List[Dict] = []
    idx = 1

    for cand in extracted:
        if len(harvested) >= max_images:
            break
        img_u = cand["img_url"]
        if img_u in seen_imgs:
            continue
        if ex_re and ex_re.search(img_u):
            continue
        blob_txt = f"{cand['title']} {cand['article_url']} {img_u}"
        if rel_re and not rel_re.search(blob_txt):
            continue

        try:
            resp = requests.get(img_u, headers={"User-Agent": UA, "Referer": cand["article_url"]}, timeout=8)
            if resp.status_code != 200 or len(resp.content) < 20000:
                continue
            md5 = hashlib.md5(resp.content).hexdigest()
            if md5 in seen_hashes:
                continue

            dest = out_dir / f"press_{idx:02d}.jpg"
            dest.write_bytes(resp.content)
            with Image.open(dest) as im:
                w, h = im.size
                if w < 640 or h < 360 or (w / max(1, h)) > 3.0:
                    dest.unlink(missing_ok=True)
                    continue
                im.convert("RGB").save(dest, format="JPEG", quality=92)

            # Non-negotiable HD gate: automatically restore/upscale sub-HD press photos
            from short_video_pipeline.hd_media_enhancer import hd_enhancer
            hd_enhancer.ensure_hd_image(dest, out_path=dest, min_height=2000)
            with Image.open(dest) as im_hd:
                w, h = im_hd.size

            seen_hashes.add(md5)
            seen_imgs.add(img_u)
            pub_label = cand["publisher"] or cand["domain"]
            harvested.append({
                "src": str(dest),
                "title": cand["title"],
                "license": "press_editorial",
                "license_raw": f"Courtesy: {cand['domain']}",
                "attribution": f"{pub_label} ({cand['domain']})",
                "artist": pub_label,
                "source_url": cand["article_url"],
                "url": img_u,
                "date": cand["date"],
                "kind": cand["kind"],
                "width": w,
                "height": h,
                "hd_enhanced": True,
            })
            print(f"  ✓ [{len(harvested)}/{max_images}] {dest.name} <- {cand['domain']} ({w}x{h}) | {cand['title'][:45]}")
            idx += 1
        except Exception:
            continue

    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.write_text(json.dumps(harvested, indent=2), encoding="utf-8")

    if sheet_out and harvested:
        cols = 4
        rows = max(1, (len(harvested) + cols - 1) // cols)
        tw, th = 360, 270
        sheet = Image.new("RGB", (cols * tw, rows * th), (15, 20, 28))
        d = ImageDraw.Draw(sheet)
        font = ImageFont.load_default()
        for i, h_item in enumerate(harvested):
            x = (i % cols) * tw
            y = (i // cols) * th
            try:
                with Image.open(h_item["src"]) as im:
                    fit = ImageOps.fit(im.convert("RGB"), (tw - 8, th - 40))
                sheet.paste(fit, (x + 4, y + 4))
            except Exception:
                pass
            lbl = f"{Path(h_item['src']).name} | {h_item['attribution']}"
            d.text((x + 8, y + th - 32), lbl[:44], fill=(240, 248, 255), font=font)
        sheet.save(sheet_out, format="JPEG", quality=92)
        print(f"🖼️ Press contact sheet saved to {sheet_out}")

    return harvested
