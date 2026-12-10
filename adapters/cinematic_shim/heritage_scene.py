"""Scene for a vertical heritage film (copied into each project as scene.py).

One tall board: a title, then a living print of each monument, joined by red thread. The camera
lands on each print as its line is spoken, pushes in, and pulls back over the whole journey.
"""
import json
import pathlib

import skia
from engine import BigText, Film, PenMark, Print, StringLine, text_width

STEP = 5600          # world units between prints (the frame shows 3840 x 6827 at zoom 1)
PRINT_W = 2950
HERE = pathlib.Path(__file__).resolve().parent


class LivePrint(Print):
    """A print whose picture is a looping animation: swap the cached image, then draw as usual."""

    def __init__(self, key, frames, fps, *args, **kwargs):
        super().__init__(key, *args, **kwargs)
        self.frames, self.frame_rate = frames, fps

    def draw(self, c, res, t):
        path = self.frames[int(t * self.frame_rate) % len(self.frames)]
        res.imgs[self.key] = skia.Image.open(str(path))
        super().draw(c, res, t)


def build_film(doc):
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    lines = [line for take in script["takes"] for line in take["lines"]]
    sites = [line for line in lines if line.get("site")]
    film = Film(doc.duration, fps=30, look="charcoal")
    res = doc.res()
    title = script["title"]
    size = min(520.0, 3300 / max(1.0, text_width(res, title, 1.0, "cond", 0.04)))
    film.add(BigText(title, 0, -2850, size, 0.1, rgb=(246, 206, 46), grunge=False, type_on=0.8))
    film.add(PenMark("underline", 0, -2850 + size * 0.45, 2700, 60, t_in=1.0, dur=0.6, width=30))

    places = []
    for index, line in enumerate(sites):
        x, y = (-170 if index % 2 else 170), index * STEP
        frames = sorted((HERE / "assets" / "live" / line["site"]).glob("*.jpg"))
        land = doc.L(line["id"])
        shown = 0.3 if index == 0 else land - 1.1
        picture = LivePrint(line["site"], frames, script["live_fps"], x, y, PRINT_W, rot=1.4 if index % 2 else -1.4,
                            t_in=shown, label=line["label"], label_t=land + 0.3)
        if places:
            before = places[-1]
            film.add(StringLine((before[0], before[1] + 2150), (x, y - 2050), t_in=land - 0.9, dur=0.8, width=16))
        film.add(picture)
        places.append((x, y))

    film.shot(0.0, 0, -1500, 0.82)
    for (x, y), line in zip(places, sites):
        film.shot(doc.L(line["id"]) + 0.35, x, y + 120, 1.06)
        film.shot(doc.E(line["id"]), x, y + 260, 1.17, rot=0.5)
    span = (len(places) - 1) * STEP
    outro = lines[-1]["id"]
    wide = min(0.82, 6827 / (span + 8200))
    # Stay on the last print while the closing line is read: its caption would cover the overview.
    last_x, last_y = places[-1]
    film.shot(doc.E(outro), last_x, last_y + 260, 1.12)
    film.shot(min(doc.E(outro) + 0.9, film.duration - 0.2), 0, span / 2 - 500, wide, radius=40000, strength=0.0)
    film.shot(film.duration, 0, span / 2 - 500, wide * 0.94, radius=40000, strength=0.0)
    return film
