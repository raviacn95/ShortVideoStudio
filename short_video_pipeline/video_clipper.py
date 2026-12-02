"""
video_clipper.py — Emotion-Matched B-Roll & Archive Video Clipper Engine
========================================================================
Discovers and downloads free HD B-roll clips (Mixkit direct MP4 + Wikimedia
Commons filetype:video) and prepares emotion-graded 9:16 vertical cuts
(e.g., celebration_to_danger for the wedding photo trap, danger_siren for
police chases/arrests, and tech_scan for AI forensic breakthroughs).

Note: Dramatized / B-roll clips are explicitly badged as REENACTMENT or
B-ROLL so verified news-channel press images remain clearly distinct.
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Sequence

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def search_mixkit_clips(query: str, max_results: int = 4) -> List[Dict[str, str]]:
    """Fetches direct MP4 B-roll URLs from Mixkit tag pages and DDGS discovery."""
    from ddgs import DDGS

    slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
    pages_to_scan = [f"https://mixkit.co/free-stock-video/{slug}/"]
    # Also scan shorter 2-word slug & Mixkit tag pages via DDGS
    words = slug.split("-")
    if len(words) >= 2:
        pages_to_scan.append(f"https://mixkit.co/free-stock-video/{words[0]}-{words[1]}/")
    try:
        with DDGS(timeout=8) as ddgs:
            for r in ddgs.text(f"site:mixkit.co/free-stock-video {query}", max_results=4):
                href = r.get("href", "")
                if "mixkit.co/free-stock-video/" in href and href not in pages_to_scan:
                    pages_to_scan.append(href)
    except Exception:
        pass

    out: List[Dict[str, str]] = []
    seen_ids = set()
    kw_words = [w for w in re.split(r"\W+", query.lower()) if len(w) > 2]
    scored_cands: List[tuple[int, Dict[str, str]]] = []
    for url in pages_to_scan:
        try:
            html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=10).read().decode("utf-8", "ignore")
            # Pair nearby alt/title text with asset URL so clips match requested emotion/action
            matches = re.findall(r"(?:alt|title)=[\"']([^\"']{4,90})[\"'][^<]{0,400}?(https://assets\.mixkit\.co/videos/(\d+)/\d+-[^\"'\s>]+\.mp4)", html, re.S)
            if not matches:
                matches = [("", u, (re.search(r"/videos/(\d+)/", u) or [None, u])[1]) for u in re.findall(r"https://assets\.mixkit\.co/videos/[^\"'\s>]+?\.mp4", html)]
            for title_txt, u, cid in matches:
                if cid in seen_ids:
                    continue
                seen_ids.add(cid)
                best_u = re.sub(r"-\d+\.mp4$", "-1080.mp4", u)
                tl = title_txt.lower()
                score = sum(2 for w in kw_words if w in tl)
                scored_cands.append((score, {"url": best_u, "fallback_url": u, "title": title_txt.strip(), "source": "Mixkit Free License", "clip_id": cid}))
        except Exception:
            continue
    scored_cands.sort(key=lambda x: x[0], reverse=True)
    for _, item in scored_cands[:max_results]:
        out.append(item)
    return out


def search_wikimedia_videos(query: str, max_results: int = 4) -> List[Dict[str, str]]:
    """Fetches PD / CC-licensed live-action video clips from Wikimedia Commons."""
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrnamespace=6&gsrsearch={urllib.parse.quote(query + ' filetype:video')}"
        f"&gsrlimit={max_results * 2}&prop=imageinfo&iiprop=url|mime|extmetadata&format=json"
    )
    out: List[Dict[str, str]] = []
    try:
        data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio/2.0"}), timeout=12).read().decode("utf-8"))
        for p in data.get("query", {}).get("pages", {}).values():
            info = (p.get("imageinfo") or [{}])[0]
            mime = info.get("mime", "")
            vurl = info.get("url", "")
            if not vurl or ("video/" not in mime and not vurl.lower().endswith((".webm", ".mp4"))):
                continue
            meta = info.get("extmetadata", {})
            lic_raw = str((meta.get("LicenseShortName") or {}).get("value", "CC/PD"))
            out.append({
                "url": vurl,
                "fallback_url": vurl,
                "source": f"Wikimedia Commons ({lic_raw})",
                "title": p.get("title", ""),
                "clip_id": p.get("title", "")[:24],
            })
            if len(out) >= max_results:
                break
    except Exception as exc:
        print(f"  ⚠️ Wikimedia video '{query}' failed: {exc}")
    return out


def download_video_clip(url: str, dest: Path, fallback_url: str = "") -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    for cand in [u for u in (url, fallback_url) if u]:
        try:
            req = urllib.request.Request(cand, headers={"User-Agent": UA, "Referer": "https://mixkit.co/"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = resp.read()
            if len(data) > 50000:
                dest.write_bytes(data)
                # Verify readable by ffprobe
                res = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(dest)],
                    capture_output=True, text=True
                )
                if res.returncode == 0 and float((res.stdout or "0").strip() or "0") >= 1.5:
                    return True
            dest.unlink(missing_ok=True)
        except Exception:
            dest.unlink(missing_ok=True)
    return False


def fetch_emotion_clips(
    specs: Sequence[Dict[str, str]],
    out_dir: Path,
    manifest_out: Path,
) -> List[Dict]:
    """
    specs = [{"name": "shadi_dance", "query": "indian wedding dance", "emotion": "celebration_to_danger"}, ...]
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    results: List[Dict] = []
    for sp in specs:
        name = sp["name"]
        q = sp["query"]
        cands = search_mixkit_clips(q, max_results=4)
        if not cands:
            cands = search_wikimedia_videos(q, max_results=4)
        saved = False
        for c in cands:
            ext = ".webm" if ".webm" in c["url"].lower() else ".mp4"
            dest = out_dir / f"{name}{ext}"
            if download_video_clip(c["url"], dest, c.get("fallback_url", "")):
                # Non-negotiable HD gate: automatically convert sub-HD / 16:9 B-roll to crisp 1080x1920 vertical HD
                from short_video_pipeline.hd_media_enhancer import hd_enhancer
                if not hd_enhancer.check_video_hd(dest).is_hd:
                    hd_mp4 = out_dir / f"{name}.mp4"
                    hd_enhancer.ensure_hd_video_clip(dest, out_clip=hd_mp4, max_seconds=8.0)
                    if dest != hd_mp4 and dest.exists():
                        dest.unlink(missing_ok=True)
                    dest = hd_mp4
                dur = float(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(dest)],
                    text=True
                ).strip())
                results.append({
                    "name": name,
                    "src": str(dest),
                    "query": q,
                    "emotion": sp.get("emotion", "neutral"),
                    "source": c["source"],
                    "duration": round(dur, 2),
                })
                print(f"  🎬 Downloaded clip {dest.name} ({dur:.1f}s, {dest.stat().st_size:,} bytes) <- {c['source']}")
                saved = True
                break
        if not saved:
            print(f"  ❌ Could not download clip for '{name}' ({q})")
    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results
