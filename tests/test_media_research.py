"""Documentary media researcher (studio/research, adapters/crawl4ai_pages.py). No network, no browser."""
from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import pytest

from adapters import crawl4ai_pages, media_research
from studio.research import plan, sources, topic
from studio.research.sources import Asset


def _commons(licence_name: str, url: str = "https://upload.wikimedia.org/a.jpg", title: str = "File:Hawa Mahal.jpg"):
    return {"query": {"pages": {"1": {"title": title, "imageinfo": [{
        "url": url, "thumburl": url, "descriptionurl": "https://commons.wikimedia.org/wiki/File:A.jpg",
        "mime": "image/jpeg", "extmetadata": {"LicenseShortName": {"value": licence_name},
                                             "Artist": {"value": "<a href='x'>Asha</a>"}}}]}}}}


@pytest.mark.parametrize("name, code, usable", [
    ("Public domain", "pdm", True), ("CC0", "cc0", True), ("CC BY-SA 4.0", "by-sa", True), ("CC BY 2.0", "by", True),
    ("CC BY-NC 4.0", "by-nc 4.0", False), ("CC BY-ND 2.0", "by-nd 2.0", False), ("", "unknown", False),
])
def test_only_licences_that_allow_reuse_are_usable(name, code, usable):
    [asset] = sources.parse_commons(_commons(name), "photo")

    assert (asset.license, asset.usable) == (code, usable)
    assert asset.creator == "Asha"


def test_media_without_a_secure_link_is_dropped():
    assert sources.parse_commons(_commons("CC0", url="http://example.org/a.jpg"), "photo") == []


def test_archive_and_library_hits_are_for_checking_by_hand():
    archive = sources.parse_archive({"response": {"docs": [
        {"identifier": "jaipur1930", "title": "Jaipur 1930", "mediatype": "movies",
         "licenseurl": "http://creativecommons.org/publicdomain/mark/1.0/"}]}})
    library = sources.parse_loc({"results": [{"title": "Jaipur", "url": "https://www.loc.gov/item/1/",
                                             "image_url": ["https://tile.loc.gov/1.jpg"]}]})

    assert [a.kind for a in archive] == ["video"]
    assert not archive[0].usable and not library[0].usable


def test_one_broken_source_is_reported_and_the_rest_still_answer():
    def broken(query):
        raise OSError("HTTP 503")

    def works(query):
        return [Asset("photo", "openverse", "Hawa Mahal", "https://x.org/a.jpg", "https://x.org/a", license="cc0")]

    found, problems = sources.search("Hawa Mahal", [("commons", broken), ("openverse", works)])

    assert [a.source for a in found] == ["openverse"]
    assert problems == ["commons: HTTP 503"]


ARTICLE = ("Hawa Mahal is a palace in Jaipur. It was built in 1799 by Sawai Pratap Singh. "
           "== History ==\nLal Chand Ustad designed it. Restoration was done in 2005 for the City Palace.")


def test_timeline_is_the_dated_sentences_in_order():
    events = topic.timeline("Repairs happened in 2005. It was built in 1799. No date here.")

    assert [(e["year"], e["text"]) for e in events] == [
        (1799, "It was built in 1799."), (2005, "Repairs happened in 2005.")]


def test_timeline_reads_hindi_sentences():
    [event] = topic.timeline("हवा महल जयपुर में है। इसे 1799 में बनवाया गया था। यह लाल है।")

    assert event == {"year": 1799, "text": "इसे 1799 में बनवाया गया था।"}


def test_entities_are_linked_names_the_text_mentions():
    found = topic.entities(ARTICLE, ["Jaipur", "City Palace", "Mumbai", "1799", "Sawai Pratap Singh"])

    assert set(found) == {"Jaipur", "City Palace", "Sawai Pratap Singh"}


def test_scenes_come_from_the_users_script_when_there_is_one():
    research = {"extract": ARTICLE, "timeline": topic.timeline(ARTICLE)}

    assert topic.scenes("One line.\n\nSecond line. Third!", research) == ["One line.", "Second line.", "Third!"]
    assert topic.scenes("", research)[0] == "Hawa Mahal is a palace in Jaipur."


def _asset(title: str, name: str, licence_name: str = "cc0") -> Asset:
    return Asset("photo", "commons", title, f"https://x.org/{name}.jpg", f"https://x.org/{name}", license=licence_name,
                 creator="Asha")


def test_each_scene_gets_its_own_usable_picture_or_a_prompt():
    shelf = {"City Palace": [_asset("City Palace court", "nc", "by-nc"), _asset("City Palace gate", "one")]}

    clips = plan.plan_scenes("Hawa Mahal", ["City Palace is pink.", "City Palace again.", "Nobody knows why."],
                             ["City Palace"], lambda query: shelf.get(query, []))

    assert clips[0]["media"]["url"] == "https://x.org/one.jpg"
    assert clips[1]["media"] is None and "Hawa Mahal" in clips[1]["image_prompt"]  # never reused
    assert clips[2]["media"] is None
    assert [c["start"] for c in clips] == [0.0, clips[0]["duration"], clips[0]["duration"] + clips[1]["duration"]]


def test_a_picture_whose_title_does_not_match_is_not_placed():
    clips = plan.plan_scenes("Hawa Mahal", ["City Palace is pink."], ["City Palace"],
                             lambda query: [_asset("A bowl of fruit", "fruit")])

    assert clips[0]["media"] is None


def test_outputs_list_credits_and_never_run_text_from_the_web(tmp_path):
    clips = plan.plan_scenes("Hawa Mahal", ["City Palace is pink."], ["City Palace"],
                             lambda query: [_asset("City Palace <script>alert(1)</script>", "one", "by-sa")])
    research = {"title": "Hawa Mahal", "title_en": "Hawa Mahal", "page": "https://en.wikipedia.org/wiki/Hawa_Mahal",
                "timeline": [], "entities": ["City Palace"]}
    bad = Asset("page", "web", "click", "javascript:alert(1)", "javascript:alert(1)")

    plan.write_outputs(tmp_path, research, clips, {"web pages": [bad]}, ["pexels: no key"])

    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<script>alert" not in page and "javascript:" not in page
    assert "pexels: no key" in page
    assert "Asha" in (tmp_path / "credits.txt").read_text(encoding="utf-8")
    timeline = json.loads((tmp_path / "timeline.json").read_text(encoding="utf-8"))
    assert timeline["resolution"] == [1080, 1920] and len(timeline["clips"]) == 1


def test_crawler_only_takes_web_addresses():
    with pytest.raises(ValueError, match="file:///"):
        crawl4ai_pages.crawl(["file:///C:/secrets.txt"])


def test_crawled_pictures_are_marked_rights_unknown(monkeypatch):
    out = {"pages": [{"url": "https://example.org/news", "ok": True,
                      "images": [{"src": "https://example.org/a.jpg", "alt": "Opening day"}]},
                     {"url": "https://example.org/x", "ok": False, "error": "blocked by robots.txt", "images": []}]}
    monkeypatch.setattr(crawl4ai_pages, "ready", lambda: [])
    monkeypatch.setattr(crawl4ai_pages.subprocess, "run", lambda command, **kwargs: subprocess.CompletedProcess(
        command, 0, "noise\nCRAWL4AI-JSON:" + json.dumps(out) + "\n", ""))

    found, problems = crawl4ai_pages.crawl(["https://example.org/news", "https://example.org/x"])

    assert [(a.title, a.usable) for a in found] == [("Opening day", False)]
    assert problems == ["https://example.org/x: blocked by robots.txt"]


def test_provider_dry_run_only_records_itself(tmp_path):
    job = SimpleNamespace(params={"research_topic": "Hawa Mahal"}, dir=tmp_path)

    assert media_research.MediaResearch().run(job, None, SimpleNamespace(dry_run=True)) == {"media_research": "ready"}


def test_the_crawler_never_sees_the_studios_keys(monkeypatch):
    """Third-party code runs the pages; .env secrets stay out of its environment."""
    seen = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs["env"])
        return subprocess.CompletedProcess(command, 0, 'CRAWL4AI-JSON:{"pages": []}', "")

    for name in ("FACEBOOK_APP_SECRET", "INSTAGRAM_ACCESS_TOKEN", "PEXELS_API_KEY", "SOME_PASSWORD"):
        monkeypatch.setenv(name, "hidden")
    monkeypatch.setattr(crawl4ai_pages, "ready", lambda: [])
    monkeypatch.setattr(crawl4ai_pages.subprocess, "run", fake_run)

    crawl4ai_pages.crawl(["https://example.org"])

    assert "hidden" not in seen.values()
    assert "PATH" in {name.upper() for name in seen}


@pytest.mark.parametrize("name, title", [
    ("Bombay Dyeing", "A Bombay lady"),  # only half the name
    ("Bombay", "Bombay Katze"),  # one word alone says too little
    ("Britannia Industries", "Britannia Mills, Huddersfield"),
    ("National Peroxide", "Peroxide of Hydrogen - National Drug Co."),  # both words, another company
])
def test_a_search_hit_that_only_shares_a_word_is_not_placed(name, title):
    clips = plan.plan_scenes("Wadia Group", [f"{name} grew."], [name], lambda query: [_asset(title, "x")])

    assert clips[0]["media"] is None


def test_the_picture_from_the_names_own_article_is_trusted():
    own = Asset("photo", "wikipedia", "Dockyard 1890", "https://x.org/d.jpg", "https://x.org/d", license="pdm")

    clips = plan.plan_scenes("Wadia Group", ["Bombay grew."], ["Bombay"],
                             lambda query: [own] if query == "Bombay" else [])

    assert clips[0]["media"]["url"] == "https://x.org/d.jpg"


def test_a_scene_with_no_names_can_use_the_subjects_own_article():
    own = Asset("photo", "wikipedia", "Front", "https://x.org/f.jpg", "https://x.org/f", license="by")

    clips = plan.plan_scenes("Hawa Mahal", ["It has many windows."], [],
                             lambda query: [own] if query == "Hawa Mahal" else [])

    assert clips[0]["media"]["url"] == "https://x.org/f.jpg"


def test_common_words_and_fragments_are_not_entities_or_events():
    assert topic.entities("It is an Indian conglomerate in Surat.", ["Conglomerate", "Surat"]) == ["Surat"]
    assert topic.timeline("Established in 1959.") == []


def test_article_pictures_skip_wiki_furniture():
    furniture = _commons("Public domain", title="File:Commons-logo.svg")

    assert sources.article_assets(furniture) == []
    assert [a.source for a in sources.article_assets(_commons("CC0"))] == ["wikipedia"]


def test_arrows_and_other_tiny_graphics_in_an_article_are_dropped():
    arrow = _commons("Public domain", title="File:Increase2.svg")
    arrow["query"]["pages"]["1"]["imageinfo"][0].update(width=11, height=11)

    assert sources.article_assets(arrow) == []


def test_a_scene_about_something_else_does_not_get_the_subjects_picture():
    own = Asset("photo", "wikipedia", "Aircraft", "https://x.org/p.jpg", "https://x.org/p", license="by")

    clips = plan.plan_scenes("Wadia Group", ["The Bombay Burmah Trading Corporation began."],
                             ["Bombay Burmah Trading Corporation"],
                             lambda query: [own] if query == "Wadia Group" else [])

    assert clips[0]["media"] is None


@pytest.mark.parametrize("shelf, title, kept", [
    ("maps", "Hawa Mahal east facade", False), ("maps", "Map of Jaipur showing Hawa Mahal", True),
    ("logos", "Britannia industries ltd product", False), ("logos", "Britannia Industries logo", True),
    ("videos", "Anything", True),
])
def test_map_and_logo_shelves_hold_maps_and_logos(shelf, title, kept):
    assert plan.belongs(_asset(title, "x"), shelf) is kept


def test_wiki_arrows_are_furniture_whatever_their_size():
    assert sources.article_assets(_commons("Public domain", title="File:Increase2.svg")) == []


def test_wikimedia_requests_are_spaced_out(monkeypatch):
    slept: list[float] = []
    clock = iter([100.0, 100.0, 100.2, 101.0])
    monkeypatch.setattr(sources.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(sources.time, "sleep", slept.append)
    monkeypatch.setattr(sources, "_last_wiki_call", 0.0)

    sources.pace("https://commons.wikimedia.org/w/api.php")
    sources.pace("https://en.wikipedia.org/w/api.php")
    sources.pace("https://api.openverse.org/v1/images/")

    assert slept == [pytest.approx(sources.WIKI_GAP_S - 0.2)]


def test_a_scene_naming_the_subject_shows_the_subject_first():
    def find(query: str) -> list[Asset]:
        return [Asset("photo", "wikipedia", query, f"https://x.org/{query}.jpg", "https://x.org/p", license="by")]

    clips = plan.plan_scenes("Hawa Mahal", ["Hawa Mahal stands in Rajasthan."],
                             ["Rajasthan", "Hawa Mahal"], find)

    assert clips[0]["query"] == "Hawa Mahal"


def test_a_small_logo_is_kept_and_links_carry_no_tracking():
    logo = _commons("", url="https://upload.wikimedia.org/w.png?utm_source=x&utm_campaign=y",
                    title="File:Wadia Group logo.png")
    logo["query"]["pages"]["1"]["imageinfo"][0].update(width=150, height=60)

    [asset] = sources.article_assets(logo)

    assert asset.url == "https://upload.wikimedia.org/w.png" and not asset.usable


def test_a_hindi_name_is_found_however_it_is_spaced():
    def find(query: str) -> list[Asset]:
        return [Asset("photo", "wikipedia", query, f"https://x.org/{query}.jpg", "https://x.org/p", license="by")]

    clips = plan.plan_scenes("Hawa Mahal", ["हवा महल राजस्थान में है।"],
                             {"हवामहल": "Hawa Mahal", "राजस्थान": "Rajasthan"}, find)

    assert clips[0]["query"] == "Hawa Mahal"


def test_a_page_with_no_pictures_says_so(monkeypatch):
    out = {"pages": [{"url": "https://example.org/empty", "ok": True, "images": []}]}
    monkeypatch.setattr(crawl4ai_pages, "ready", lambda: [])
    monkeypatch.setattr(crawl4ai_pages.subprocess, "run", lambda command, **kwargs: subprocess.CompletedProcess(
        command, 0, "CRAWL4AI-JSON:" + json.dumps(out), ""))

    assert crawl4ai_pages.crawl(["https://example.org/empty"]) == (
        [], ["https://example.org/empty: no pictures found on this page"])
