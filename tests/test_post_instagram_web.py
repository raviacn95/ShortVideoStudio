"""Rehearsal of the website upload against a fake instagram.com in headless Chrome. Nothing real is posted."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("playwright")

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("post_instagram_web", ROOT / "scripts" / "post_instagram_web.py")
web = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(web)

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

CAPTION = "टाटा की कहानी\n\nAI-generated voice\n#Tata"

FAKE = """<!doctype html><meta charset="utf-8"><body>
<svg aria-label="New post" width="40" height="40" onclick="pick()"><rect width="40" height="40"/></svg>
<div role="dialog" id="d"></div>
<script>
const d = document.getElementById('d');
function pick() { d.innerHTML = '<input type="file" onchange="crop()">'; }
function crop() {
  d.innerHTML = '<svg aria-label="Select crop" width="40" height="40" onclick="o.hidden=false">'
    + '<rect width="40" height="40"/></svg><div id="o" hidden onclick="v.style.width=\\'__W__px\\';'
    + 'v.style.height=\\'__H__px\\'">Original</div>'
    + '<video id="v" style="display:block;width:300px;height:300px"></video>'
    + '<div role="button" onclick="cover()">Next</div>';
}
function cover() {
  d.innerHTML = '<input type="file" accept="image/jpeg" onchange="window.cover=this.files[0].name">'
    + '<div role="button" onclick="details()">Next</div>';
}
function details() {
  d.innerHTML = '<div id="c" contenteditable="true" style="white-space:pre-wrap;min-height:40px"></div>'
    + '<div><span>Add AI label</span><input type="checkbox" id="ai"></div>'
    + '<div><span>Explainer Baniya Facebook · Public</span><input type="checkbox" id="fb" checked></div>'
    + '<div role="button" onclick="share()">Share</div>';
}
async function share() {
  await fetch('/__shared', {method: 'POST', body: JSON.stringify(
    {caption: c.innerText, ai: ai.checked, facebook: fb.checked, cover: window.cover || null})});
  d.innerHTML = 'Your reel has been shared.';
}
</script>"""


class FakeInstagram:
    def __init__(self) -> None:
        self.shared: list[dict] = []
        self.account = "explainit60"
        self.signed_in = True
        self.original = (320, 180)

    def __call__(self, context) -> None:
        context.route("https://www.instagram.com/**", self._answer)
        if self.signed_in:
            context.add_cookies([{"name": "sessionid", "value": "x", "domain": ".instagram.com", "path": "/"}])

    def _answer(self, route) -> None:
        url = route.request.url
        if url.endswith("/__shared"):
            self.shared.append(json.loads(route.request.post_data))
            route.fulfill(body="ok")
        elif "/accounts/edit/" in url:
            route.fulfill(content_type="text/html; charset=utf-8", body=f"<span>{self.account}</span>")
        else:
            page = FAKE.replace("__W__", str(self.original[0])).replace("__H__", str(self.original[1]))
            route.fulfill(content_type="text/html; charset=utf-8", body=page)


@pytest.fixture
def instagram(monkeypatch, tmp_path):
    fake = FakeInstagram()
    monkeypatch.setattr(web, "_prepare", fake)
    monkeypatch.setattr(web, "PROFILE", tmp_path / "profile")
    monkeypatch.setattr(web, "PACE", 0.05)
    monkeypatch.setattr(web, "ACCOUNT_WAIT_MS", 3000)
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    for name in ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_IG_USER_ID"):
        monkeypatch.delenv(name, raising=False)
    return fake


def _files(tmp_path: Path, size: str = "320x180", caption: str = CAPTION) -> list[str]:
    video, text = tmp_path / "story.mp4", tmp_path / "caption.txt"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=size={size}:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    text.write_text(caption, encoding="utf-8")
    return [str(video), "--caption-file", str(text), "--cover-at", "0.5"]


def test_yes_shares_once_with_caption_cover_ai_label_and_no_facebook(tmp_path, instagram):
    args = _files(tmp_path)

    assert web.run([*args, "--yes"]) == 0
    assert web.run([*args, "--yes"]) == 1

    assert len(instagram.shared) == 1
    sent = instagram.shared[0]
    assert "".join(sent["caption"].split()) == "".join(CAPTION.split())
    assert sent["ai"] is True and sent["facebook"] is False and sent["cover"].endswith(".jpg")


def test_a_vertical_reel_keeps_its_shape_and_no_ai_label_without_the_words(tmp_path, instagram):
    instagram.original = (180, 320)

    assert web.run([*_files(tmp_path, "180x320", "A plain caption"), "--yes"]) == 0

    assert instagram.shared[0]["ai"] is False


def test_without_yes_it_stops_before_share(tmp_path, instagram):
    assert web.run(_files(tmp_path)) == 0

    assert instagram.shared == []


def test_a_cropped_preview_is_never_shared(tmp_path, instagram, capsys):
    instagram.original = (300, 300)

    assert web.run([*_files(tmp_path), "--yes"]) == 1

    assert instagram.shared == [] and "crop" in capsys.readouterr().out


def test_another_account_is_never_posted_to(tmp_path, instagram, capsys):
    instagram.account = "someoneelse"

    assert web.run([*_files(tmp_path), "--yes"]) == 1

    assert instagram.shared == [] and "explainit60" in capsys.readouterr().out


def test_headless_without_a_sign_in_says_how_to_sign_in(tmp_path, instagram, capsys):
    instagram.signed_in = False

    assert web.run([*_files(tmp_path), "--yes"]) == 1

    assert instagram.shared == [] and "--show" in capsys.readouterr().out
