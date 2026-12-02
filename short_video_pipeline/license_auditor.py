"""
license_auditor.py — Wikimedia & NASA Archival Photo License Verifier
=====================================================================
Queries Wikimedia Commons extmetadata to verify LicenseShortName, Artist,
and AttributionRequired for every archival photo, saving licenses_manifest.json.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List


class LicenseAuditor:
    @staticmethod
    def check_wikimedia_license(query: str) -> Dict:
        q = urllib.parse.quote(query)
        url = (
            f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
            f"&gsrnamespace=6&gsrsearch={q}&gsrlimit=3&prop=imageinfo&iiprop=url|extmetadata&format=json"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio-LicenseAudit/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})
            for p in pages.values():
                info = (p.get("imageinfo") or [{}])[0]
                meta = info.get("extmetadata", {})
                lic = (meta.get("LicenseShortName") or {}).get("value", "Unknown")
                attr_req = (meta.get("AttributionRequired") or {}).get("value", "true")
                artist = (meta.get("Artist") or {}).get("value", "Wikimedia Commons")
                return {
                    "title": p.get("title", ""),
                    "url": info.get("url", ""),
                    "license": lic,
                    "attribution_required": str(attr_req).lower() == "true",
                    "artist_raw": str(artist)[:120],
                }
        except Exception as exc:
            return {"title": query, "license": f"CheckError: {exc}", "attribution_required": True}
        return {"title": query, "license": "NotFound", "attribution_required": True}

    def audit_batch_manifest(self, queries_map: Dict[str, List[tuple]], out_path: Path) -> Dict:
        report: Dict[str, List[Dict]] = {}
        for topic, items in queries_map.items():
            report[topic] = []
            for fname, query in items:
                res = self.check_wikimedia_license(query)
                res["local_file"] = fname
                report[topic].append(res)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report


license_auditor = LicenseAuditor()
