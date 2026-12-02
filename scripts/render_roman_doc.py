"""1080p Roman documentary: Piper narration, word highlights, expanding maps, ambient beds, 3 hooks."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("prepare_roman", ROOT / "scripts" / "prepare_roman_montage.py")
assert _spec and _spec.loader
_prep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_prep)
JOB = _prep.JOB
_fetch_still = _prep._fetch_still
_music = _prep._music
from studio.ffmpeg import ffmpeg_bin, run
from studio.visuals.credits import load, row, write
from studio.voice.align import word_times

MAPS = {21: "wide", 22: "sea", 23: "roads"}
BATTLE = {3, 9, 11}
HOOKS = [
    ("conquered", "How Rome Conquered the Ancient World"),
    ("rise", "Rome's Rise in 69 Seconds"),
    ("continents", "The Empire That Controlled Three Continents"),
]
REGIONS = [
    (0.05, [(0.46, 0.42), (0.52, 0.38), (0.56, 0.48), (0.50, 0.62), (0.44, 0.55)]),
    (0.18, [(0.18, 0.40), (0.30, 0.34), (0.34, 0.48), (0.20, 0.52)]),
    (0.32, [(0.30, 0.22), (0.46, 0.18), (0.48, 0.34), (0.32, 0.36)]),
    (0.46, [(0.36, 0.52), (0.50, 0.50), (0.52, 0.68), (0.34, 0.70)]),
    (0.58, [(0.56, 0.40), (0.68, 0.36), (0.70, 0.50), (0.58, 0.52)]),
    (0.70, [(0.54, 0.58), (0.66, 0.56), (0.64, 0.74), (0.52, 0.72)]),
    (0.82, [(0.36, 0.08), (0.44, 0.06), (0.46, 0.18), (0.38, 0.20)]),
    (0.92, [(0.68, 0.34), (0.84, 0.30), (0.86, 0.46), (0.70, 0.48)]),
]

SCENES: list[tuple[str, str]] = [
    ("Colosseum Rome ancient", "One decision turned a small city into the most feared empire on Earth."),
    ("Caesar portrait", "Caesar crossed one river, and the Republic never recovered."),
    ("Roman legion soldiers historical", "The legions marched. Then the battle began."),
    ("Rome population", "The city swelled from fifty thousand people to one million."),
    ("Roman aqueduct architecture", "Aqueducts carried water farther than any army."),
    ("Augustus portrait", "Augustus ended the civil wars and kept the crown quiet."),
    ("Pantheon Rome interior", "Look at the dome. It still opens to the sky."),
    ("Roman roads fact", "Did you know Rome built four hundred thousand kilometers of roads?"),
    ("gladiator arena rome", "The crowd decided who left the sand alive."),
    ("Hannibal portrait", "Hannibal crossed the Alps, and Rome almost broke."),
    ("Trajan's Column Rome", "Trajan carved an entire war into one stone column."),
    ("Roman army size", "The army grew from ten thousand to one hundred thousand."),
    ("Hadrian's Wall Britain", "Hadrian drew a line and called it the edge of the world."),
    ("Roman bathhouse mosaic", "Baths were where the city actually made decisions."),
    ("soldier load fact", "A Roman soldier carried thirty to forty kilograms every day."),
    ("Roman commander portrait", "One commander could move a legion like a single hand."),
    ("Arch of Constantine Rome", "This arch faces the arena that fed the myth."),
    ("Roman coin gold denarius", "Coins carried an emperor's face farther than his army."),
    ("Roman Senate ruins", "The Senate argued, and then the swords answered."),
    ("Appian Way Rome", "The Appian Way is still a road lined with tombs."),
    ("Roman Empire map 117 AD", "Rome controlled land from Britain all the way to Egypt."),
    ("three continents", "Europe. Africa. Asia. Three continents at once."),
    ("Roman roads map empire", "One mistake almost destroyed everything they had built."),
    ("next empire", "No empire matched that scale for centuries. Which empire should be next?"),
]
STYLE = {
    1: "photo", 2: "portrait", 3: "battle", 4: "stat", 5: "photo", 6: "portrait",
    7: "map", 8: "fact", 9: "battle", 10: "portrait", 11: "photo", 12: "stat",
    13: "map", 14: "photo", 15: "fact", 16: "portrait", 17: "photo", 18: "fact",
    19: "battle", 20: "photo", 21: "map", 22: "stat", 23: "map", 24: "fact",
}
PORTRAIT = {2: "Julius Caesar", 6: "Augustus", 10: "Hannibal", 16: "Roman legion commander"}
STATS = {
    4: ("POPULATION", ["50,000", "100,000", "500,000", "1,000,000"]),
    12: ("ARMY SIZE", ["10,000", "50,000", "100,000"]),
    22: ("TODAY", ["EUROPE", "AFRICA", "ASIA"]),
}
FACTS = {
    8: ("DID YOU KNOW?", "Rome built 400,000 km of roads."),
    15: ("FUN FACT", "A soldier carried 30 to 40 kg daily."),
    18: ("LOOK CLOSE", "Every coin was a traveling portrait."),
    24: ("YOUR TURN", "Which empire should be next?"),
}
MAP_KIND = {7: "sea", 13: "roads"}
PREFIX = "roman_empire"


def use_gupta() -> None:
    """Same cut, Gupta glory plus how the state actually ran."""
    global JOB, HOOKS, SCENES, PORTRAIT, STATS, FACTS, REGIONS, MAP_KIND, PREFIX
    JOB = ROOT / "jobs" / "gupta-empire"
    HOOKS = [
        ("golden", "How the Guptas Built India's Golden Age"),
        ("rise", "The Gupta Empire in 69 Seconds"),
        ("worked", "How the Gupta Empire Actually Worked"),
    ]
    SCENES = [
        ("Kumrahar Pataliputra pillar", "One court in Magadha turned a kingdom into India's golden age."),
        ("Chandragupta I", "Chandragupta the First married into Lichchhavi power and became king of kings."),
        ("Allahabad pillar Samudragupta", "Samudragupta carved his victories into a single stone pillar."),
        ("Gupta years", "The golden run stretched from three twenty to about five fifty."),
        ("Udayagiri caves Gupta", "At Udayagiri the court cut gods into the rock."),
        ("Chandragupta II", "Chandragupta the Second took Ujjain and opened the western sea."),
        ("Gupta empire expanse", "From Magadha the house of Gupta spread across the north."),
        ("Gupta administration", "Princes ruled the provinces. Villages still ran the fields."),
        ("Indian war elephant sculpture", "Elephants, horses, and foot soldiers made the royal army."),
        ("Kalidasa", "Kalidasa wrote for this court, and Sanskrit became the language of glory."),
        ("Gupta gold coin dinar", "Gold dinars carried the king's face and paid a rich court."),
        ("Gupta guilds", "Coins, guilds, and ports kept the markets alive."),
        ("Indian Ocean trade ancient", "Ships left with cloth and ivory for Southeast Asia."),
        ("Ajanta cave painting", "Ajanta's painters covered cave walls with the life of the Buddha."),
        ("Iron pillar Delhi", "Delhi's iron pillar has barely rusted in sixteen hundred years."),
        ("Aryabhata", "Aryabhata tracked the planets and treated zero as a number."),
        ("Nalanda university ruins", "Monasteries taught logic, medicine, and grammar to students from far away."),
        ("Gupta mathematics", "A place value system turned ten digits into every number."),
        ("Eran Varaha sculpture Gupta", "Huna raids cracked the edges after the great kings were gone."),
        ("Dashavatara temple Deogarh", "Stone temples rose around the new images of the gods."),
        ("Gupta empire map", "At its height the core ran from Gujarat to Bengal."),
        ("Gupta heartland", "Magadha, Malwa, and Gujarat formed the working heart."),
        ("Gupta copper plate grant", "Copper-plate land grants paid officials and slowly loosened the center."),
        ("next golden age", "That was the golden age. Which one should we open next?"),
    ]
    PORTRAIT = {
        2: "Chandragupta Gupta gold coin",
        6: "Chandragupta II coin",
        10: "Kalidasa poet statue",
        16: "Aryabhata statue",
    }
    STATS = {
        4: ("THE GOLDEN RUN", ["320 CE", "375 CE", "415 CE"]),
        12: ("HOW IT TRADED", ["COINS", "GUILDS", "PORTS"]),
        22: ("THE CORE", ["MAGADHA", "MALWA", "GUJARAT"]),
    }
    FACTS = {
        8: ("HOW IT RAN", "Princes ruled provinces. Villages ran the fields."),
        15: ("DID YOU KNOW?", "The iron pillar has barely rusted in 1,600 years."),
        18: ("THE MIND", "Zero became a number in this age."),
        24: ("YOUR TURN", "Which golden age should be next?"),
    }
    REGIONS = [
        (0.05, [(0.48, 0.42), (0.58, 0.40), (0.60, 0.50), (0.50, 0.52)]),
        (0.20, [(0.60, 0.42), (0.72, 0.40), (0.74, 0.52), (0.62, 0.54)]),
        (0.35, [(0.38, 0.46), (0.50, 0.44), (0.52, 0.56), (0.40, 0.58)]),
        (0.50, [(0.26, 0.50), (0.38, 0.48), (0.40, 0.60), (0.28, 0.62)]),
        (0.65, [(0.36, 0.28), (0.50, 0.26), (0.52, 0.38), (0.38, 0.40)]),
        (0.80, [(0.40, 0.58), (0.54, 0.56), (0.56, 0.70), (0.42, 0.72)]),
        (0.92, [(0.56, 0.56), (0.68, 0.58), (0.66, 0.70), (0.54, 0.68)]),
    ]
    MAP_KIND = {7: "wide", 13: "sea", 21: "wide", 23: "roads"}
    PREFIX = "gupta_empire"


def use_dog() -> None:
    """Cute park puppy. Catchy misses, then four lessons."""
    global JOB, HOOKS, SCENES, PORTRAIT, STATS, FACTS, REGIONS, MAP_KIND, PREFIX
    JOB = ROOT / "jobs" / "cute-dog"
    HOOKS = [
        ("missed", "This Puppy Missed Nine Times"),
        ("rise", "The Dog Who Learned in 69 Seconds"),
        ("lessons", "One Ball. Four Big Lessons."),
    ]
    SCENES = [
        ("golden retriever puppy", "Momo missed the red ball nine times, and the park went quiet."),
        ("corgi puppy face", "Lesson one. Missing is just practice wearing a muddy coat."),
        ("puppy running grass", "He ran again. Paws too fast. Eyes on the ball."),
        ("puppy tries", "One try. Then four. Then nine. The number was never the point."),
        ("puppy and ball", "The ball bounced left. Momo still jumped right."),
        ("beagle puppy portrait", "Lesson two. Brave dogs ask a friend for help."),
        ("dog park path", "The park got bigger the moment he stopped running alone."),
        ("ask for help", "A friend can see the bounce you keep missing."),
        ("two puppies playing", "Nia nudged the ball back and waited. She did not laugh."),
        ("poodle puppy face", "Lesson three. Rest is part of learning, not a pause from it."),
        ("sleeping puppy", "Momo lay in the shade and let his breath slow down."),
        ("small wins", "A sip of water. A wag. A smaller jump that finally landed."),
        ("sunny dog park", "After the rest, the same park felt kind again."),
        ("puppy catching ball", "The tenth throw stayed in his mouth."),
        ("kindness lesson", "Lesson four. Kindness makes you brave enough to try."),
        ("labrador puppy smile", "Nia got the next turn. Heroes share the catch."),
        ("puppy friends", "They raced to the gate, muddy and proud."),
        ("celebrate small", "Cheer the tenth try louder than the miss."),
        ("happy dog running", "Momo still misses sometimes. He just comes back faster."),
        ("dog and child playing park", "The park clapped in barks. That was enough."),
        ("park grows", "One brave puppy can make a whole path feel shorter."),
        ("try ask rest kind", "Try. Ask. Rest. Be kind. Then throw again."),
        ("dogs walking home", "Home smelled like grass and a job well done."),
        ("your turn puppy", "Your ball is waiting. Which try will you cheer?"),
    ]
    PORTRAIT = {2: "corgi puppy", 6: "beagle puppy", 10: "poodle puppy", 16: "labrador puppy"}
    STATS = {
        4: ("TRIES", ["1", "4", "9", "10"]),
        12: ("SMALL WINS", ["WATER", "WAG", "CATCH"]),
        22: ("REMEMBER", ["TRY", "ASK", "REST", "KIND"]),
    }
    FACTS = {
        8: ("LESSON 2", "Ask a friend. They can see your blind side."),
        15: ("LESSON 4", "Kindness makes the next try easier."),
        18: ("CHEER THIS", "The tenth try matters more than the miss."),
        24: ("YOUR TURN", "Which try will you cheer today?"),
    }
    REGIONS = [
        (0.05, [(0.42, 0.55), (0.52, 0.50), (0.54, 0.62), (0.44, 0.64)]),
        (0.22, [(0.50, 0.42), (0.62, 0.40), (0.64, 0.52), (0.52, 0.54)]),
        (0.40, [(0.34, 0.46), (0.46, 0.42), (0.48, 0.56), (0.36, 0.58)]),
        (0.55, [(0.28, 0.34), (0.40, 0.30), (0.42, 0.42), (0.30, 0.44)]),
        (0.70, [(0.46, 0.28), (0.58, 0.24), (0.60, 0.36), (0.48, 0.38)]),
        (0.84, [(0.36, 0.62), (0.50, 0.58), (0.52, 0.72), (0.38, 0.74)]),
        (0.94, [(0.55, 0.60), (0.68, 0.56), (0.70, 0.70), (0.56, 0.72)]),
    ]
    MAP_KIND = {7: "wide", 13: "roads", 21: "wide", 23: "sea"}
    PREFIX = "cute_dog"


def use_chhath() -> None:
    """Chhathi Maiya: the four-day sun festival kept across Bihar."""
    global JOB, HOOKS, SCENES, PORTRAIT, STATS, FACTS, REGIONS, MAP_KIND, PREFIX, FORMATS, STYLE
    JOB = ROOT / "jobs" / "chhath"
    HOOKS = [
        ("river", "They Stop Drinking for the Sun"),
        ("rise", "Chhath in 69 Seconds"),
        ("dawn", "The Offering Happens at Dawn"),
    ]
    SCENES = [
        ("Chhath", "They walk into the river. And they will not drink."),
        ("not yet", "But the fast has not started yet."),
        ("Gandhi Ghat Patna", "Day one they bathe, then eat one meal."),
        ("last meal", "That meal is the last one."),
        ("Chhath Puja Prasad", "Kharna ends with thekua. Then the water stops."),
        ("still not the hard part", "And that is still not the hard part."),
        ("sugarcane", "Next they carry a basket to the water."),
        ("still fasting", "No food. No water. The sun is not done."),
        ("sunset Ganges", "At dusk they offer water to the setting sun."),
        ("the soop", "Cane. Fruit. One small lamp."),
        ("bamboo basket", "The basket is a soop."),
        ("chhathi maiya", "The vow is kept for Chhathi Maiya."),
        ("diya lamp", "Lamps fill the ghat. The fast stays shut."),
        ("hours in the dark", "Hours pass in the dark. Still no water."),
        ("before dawn", "Then they return before dawn."),
        ("sunrise Ganges", "The real offering is for the rising sun."),
        ("usha arghya", "Usha Arghya. Dawn ends the wait."),
        ("Ganges river", "Only then can the fast open."),
        ("prasad hands", "Prasad passes from hand to hand."),
        ("your ghat", "Which ghat would you stand in at dawn?"),
    ]
    STYLE = {
        1: "photo", 2: "stat", 3: "photo", 4: "fact", 5: "photo", 6: "map",
        7: "photo", 8: "fact", 9: "photo", 10: "stat", 11: "photo", 12: "fact",
        13: "photo", 14: "map", 15: "stat", 16: "photo", 17: "fact", 18: "photo",
        19: "stat", 20: "fact",
    }
    PORTRAIT = {}
    STATS = {
        2: ("NOT YET", ["BATH", "ONE MEAL", "THEN WAIT"]),
        10: ("THE SOOP", ["CANE", "FRUIT", "LAMP"]),
        15: ("THE TWIST", ["DUSK", "DARK", "DAWN"]),
        19: ("PRASAD", ["THEKUA", "HANDS", "HOME"]),
    }
    FACTS = {
        4: ("LAST MEAL", "Kharna is the last food."),
        8: ("STILL FASTING", "No food. No water."),
        12: ("CHHATHI MAIYA", "The vow is for her and the sun."),
        17: ("USHA ARGHYA", "Dawn is the offering that ends it."),
        20: ("YOUR TURN", "Which ghat at dawn?"),
    }
    REGIONS = [
        (0.08, [(0.40, 0.46), (0.52, 0.44), (0.54, 0.54), (0.42, 0.56)]),
        (0.22, [(0.22, 0.48), (0.36, 0.46), (0.38, 0.56), (0.24, 0.58)]),
        (0.36, [(0.54, 0.46), (0.70, 0.44), (0.72, 0.55), (0.56, 0.57)]),
        (0.50, [(0.36, 0.32), (0.48, 0.30), (0.50, 0.42), (0.38, 0.44)]),
        (0.64, [(0.40, 0.58), (0.54, 0.56), (0.56, 0.68), (0.42, 0.70)]),
        (0.78, [(0.68, 0.36), (0.82, 0.34), (0.84, 0.46), (0.70, 0.48)]),
        (0.90, [(0.58, 0.60), (0.74, 0.58), (0.76, 0.70), (0.60, 0.72)]),
    ]
    MAP_KIND = {6: "wide", 14: "sea", 19: "roads"}
    PREFIX = "chhath"
    FORMATS = {"vertical": (1080, 1920)}

FPS = 30
FORMATS = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}
FONT = Path(r"C:\Windows\Fonts\arial.ttf")


def _dur(path: Path) -> float:
    probe = shutil.which("ffprobe") or shutil.which("ffprobe.exe")
    if not probe:
        raise RuntimeError("ffprobe not on PATH")
    out = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return float(out or "3")


def _reveal(progress: float) -> list[list[tuple[float, float]]]:
    return [poly for gate, poly in REGIONS if progress + 1e-9 >= gate]


def _piper() -> tuple[Path, Path]:
    root = ROOT / "voice" / "piper"
    exe = next(root.rglob("piper.exe"), None)
    model = next(root.rglob("en_US-lessac-medium.onnx"), None)
    if exe is None or model is None:
        raise RuntimeError("Piper voice missing under voice/piper")
    return exe, model


def _narrate(text: str, dest: Path) -> float:
    if not dest.is_file() or dest.stat().st_size < 1000:
        exe, model = _piper()
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [str(exe), "--model", str(model), "--output_file", str(dest)],
            input=text, text=True, check=True, cwd=exe.parent,
        )
    return _dur(dest)


def _kind(scene: int) -> str:
    style = STYLE[scene]
    if style == "battle" and PREFIX != "cute_dog":
        return "battle"
    if style == "map":
        return "map"
    return "city"


def _bed(kind: str, dest: Path, seconds: float) -> None:
    if dest.is_file() and dest.stat().st_size > 100:
        return
    if kind == "battle":
        src, af = "anoisesrc=color=brown:amplitude=0.6:sample_rate=48000", "lowpass=900,tremolo=5:0.75,volume=0.55"
    elif kind == "city":
        src, af = "anoisesrc=color=pink:amplitude=0.4:sample_rate=48000", "highpass=160,lowpass=1600,volume=0.32"
    else:
        src, af = "sine=frequency=82:sample_rate=48000", "lowpass=220,volume=0.12"
    run(["-f", "lavfi", "-t", f"{seconds:.3f}", "-i", src, "-af", af, str(dest)])


def _map_clip(dest: Path, w: int, h: int, seconds: float, kind: str) -> None:
    from PIL import Image, ImageDraw

    frames = max(int(round(seconds * FPS)), FPS)
    cmd = [
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
        "-t", f"{seconds:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-an",
        str(dest),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(frames):
        progress = i / max(frames - 1, 1)
        im = Image.new("RGB", (w, h), (18, 42, 74))
        draw = ImageDraw.Draw(im, "RGBA")

        def px(poly: list[tuple[float, float]]) -> list[tuple[float, float]]:
            return [(x * w, y * h) for x, y in poly]

        for _gate, poly in REGIONS:
            draw.polygon(px(poly), fill=(196, 164, 106, 255))
        shown = _reveal(progress)
        for poly in shown:
            draw.polygon(px(poly), fill=(166, 42, 42, 220))
        if kind == "roads" and len(shown) > 1:
            centers = [tuple(sum(c) / len(poly) for c in zip(*poly)) for poly in shown]
            draw.line(px(centers), fill=(244, 208, 120, 255), width=max(4, w // 180))
        if kind == "sea":
            radius = int(min(w, h) * (0.06 + 0.28 * progress))
            draw.ellipse((w / 2 - radius, h / 2 - radius, w / 2 + radius, h / 2 + radius), outline=(230, 230, 240, 200), width=8)
        proc.stdin.write(im.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"map encode failed: {dest.name}")


def _portrait(name: str, dest: Path) -> str:
    # Pollinations blocks up to 45s per face. A Commons bust is free and already sharp.
    if dest.is_file() and dest.stat().st_size > 4000:
        return "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)
    query = name if any(word in name.lower() for word in ("coin", "statue", "painting", "puppy", "dog")) else f"{name} marble bust"
    _prep._wikimedia(query, dest)
    return "wikimedia"


def _glide(still: Path, dest: Path, seconds: float, w: int, h: int, zoom: float) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    z = min(max(zoom, 1.04), 1.18)
    sw, sh = int(w * z) // 2 * 2, int(h * z) // 2 * 2
    run([
        "-loop", "1", "-i", str(still),
        "-vf",
        f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,crop={sw}:{sh},"
        f"crop={w}:{h}:x='(in_w-{w})*t/{seconds:.3f}':y='(in_h-{h})*0.42',format=yuv420p",
        "-t", f"{seconds:.3f}", "-r", str(FPS), "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(dest),
    ])


def _layer(still: Path, dest: Path, seconds: float, w: int, h: int, move: str) -> None:
    """One still, two speeds: blurred plate plus a tighter crop. CPU only."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    sw, sh = int(w * 1.34) // 2 * 2, int(h * 1.34) // 2 * 2
    fg_w, fg_h = int(w * 0.82) // 2 * 2, int(h * 0.82) // 2 * 2
    span = f"{max(seconds, 0.4):.3f}"
    if move == "left":
        bg, fg = f"(in_w-{w})*(1-t/{span})*0.35", f"(in_w-{fg_w})*(1-t/{span})"
        by, fy = f"(in_h-{h})*0.42", f"(in_h-{fg_h})*0.4"
    elif move == "up":
        bg, fg = f"(in_w-{w})*0.4", f"(in_w-{fg_w})*0.45"
        by, fy = f"(in_h-{h})*(1-t/{span})*0.45", f"(in_h-{fg_h})*(1-t/{span})"
    elif move == "down":
        bg, fg = f"(in_w-{w})*0.55", f"(in_w-{fg_w})*0.5"
        by, fy = f"(in_h-{h})*t/{span}*0.45", f"(in_h-{fg_h})*t/{span}"
    else:
        bg, fg = f"(in_w-{w})*t/{span}*0.35", f"(in_w-{fg_w})*t/{span}"
        by, fy = f"(in_h-{h})*0.4", f"(in_h-{fg_h})*0.38"
    graph = (
        f"[0:v]scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=bilinear,crop={sw}:{sh},split[a][b];"
        f"[a]crop={w}:{h}:x='{bg}':y='{by}',boxblur=6:1[bg];"
        f"[b]crop={fg_w}:{fg_h}:x='{fg}':y='{fy}'[fg];"
        f"[bg][fg]overlay=(main_w-overlay_w)/2:(main_h-overlay_h)/2,vignette=PI/4,format=yuv420p"
    )
    run([
        "-loop", "1", "-i", str(still), "-filter_complex", graph,
        "-t", span, "-r", str(FPS), "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        str(dest),
    ])


def _whoosh(dest: Path) -> None:
    if dest.is_file() and dest.stat().st_size > 100:
        return
    run([
        "-f", "lavfi", "-t", "0.32", "-i", "anoisesrc=color=white:amplitude=0.8:sample_rate=48000",
        "-af", "highpass=700,afade=t=in:st=0:d=0.02,afade=t=out:st=0.08:d=0.22,volume=0.8",
        str(dest),
    ])


def _card_clip(dest: Path, w: int, h: int, seconds: float, paint) -> None:
    from PIL import Image

    frames = max(int(round(seconds * FPS)), FPS)
    proc = subprocess.Popen([
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
        "-t", f"{seconds:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-an",
        str(dest),
    ], stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(frames):
        proc.stdin.write(paint(i / max(frames - 1, 1), w, h).convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"card encode failed: {dest.name}")


def _stat_clip(dest: Path, w: int, h: int, seconds: float, title: str, values: list[str]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_b = ImageFont.truetype(str(FONT), 72 if h > 1200 else 54)
    font_n = ImageFont.truetype(str(FONT), 120 if h > 1200 else 84)

    def paint(progress: float, width: int, height: int):
        image = Image.new("RGB", (width, height), (16, 10, 8))
        draw = ImageDraw.Draw(image)
        value = values[min(int(progress * len(values)), len(values) - 1)]
        draw.text((80, height * 0.38), title, font=font_b, fill=(255, 213, 106))
        draw.text((80, height * 0.48), value, font=font_n, fill=(255, 248, 230))
        return image

    _card_clip(dest, w, h, seconds, paint)


def _fact_clip(dest: Path, w: int, h: int, seconds: float, kicker: str, body: str) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_k = ImageFont.truetype(str(FONT), 48 if h > 1200 else 36)
    font_b = ImageFont.truetype(str(FONT), 64 if h > 1200 else 46)

    def paint(progress: float, width: int, height: int):
        image = Image.new("RGB", (width, height), (28, 16, 12))
        draw = ImageDraw.Draw(image)
        draw.rectangle((60, height * 0.36, width - 60, height * 0.36 + 8), fill=(196, 42, 42))
        draw.text((80, height * 0.40), kicker, font=font_k, fill=(255, 213, 106))
        y = height * 0.48
        line = ""
        for word in body.split():
            nxt = f"{line} {word}".strip()
            if len(nxt) > 18 and line:
                draw.text((80, y), line, font=font_b, fill=(255, 248, 230))
                y += 78
                line = word
            else:
                line = nxt
        if line:
            draw.text((80, y), line, font=font_b, fill=(255, 248, 230))
        return image

    _card_clip(dest, w, h, seconds, paint)


def _burn(clip: Path, voice: Path, text: str, dest: Path, width: int, height: int, seconds: float, bed: Path, shake: bool, hit: Path | None = None) -> None:
    y = height - (220 if height > 1200 else 120)
    shake_vf = f"crop=in_w-24:in_h-24:12+10*sin(t*16):12+8*sin(t*13),scale={width}:{height}," if shake else ""
    font = voice.parent / "arial.ttf"
    if not font.is_file():
        font.write_bytes(FONT.read_bytes())
    words = word_times(text, max(0.2, _dur(voice) - 0.05), voice)
    filters = []
    (voice.parent / "line.txt").write_text(text, encoding="utf-8")
    for index, word in enumerate(words):
        token = voice.parent / f"w{index}.txt"
        token.write_text(word["word"], encoding="utf-8")
        filters.append(
            f"drawtext=fontfile=arial.ttf:textfile={token.name}:fontsize=52:fontcolor=0xFFD56A:borderw=3:bordercolor=black:"
            f"x=(w-text_w)/2:y={y - 80}:enable='between(t,{word['start']},{word['end']})'"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    mix = (
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={seconds:.3f}[v];"
        f"[2:a]aformat=sample_rates=48000:channel_layouts=stereo[b];"
    )
    if hit is None:
        mix += "[v][b]amix=inputs=2:duration=first:dropout_transition=0[a]"
        extra = []
    else:
        mix += (
            f"[3:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={seconds:.3f},volume=0.45[h];"
            "[v][b][h]amix=inputs=3:duration=first:dropout_transition=0[a]"
        )
        extra = ["-i", str(hit)]
    subprocess.run([
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(clip), "-i", str(voice), "-i", str(bed), *extra,
        "-vf", shake_vf + ",".join(filters),
        "-filter_complex", mix,
        "-map", "0:v", "-map", "[a]",
        "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "-ac", "2",
        str(dest),
    ], cwd=voice.parent, check=True)


def _concat(parts: list[Path], dest: Path, music: Path) -> None:
    listing = dest.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    silent = dest.with_name(dest.stem + "_silent.mp4")
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)])
    seconds = _dur(silent)
    run([
        "-i", str(silent), "-stream_loop", "-1", "-i", str(music),
        "-filter_complex",
        f"[1:a]volume=0.12,atrim=0:{seconds:.3f}[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest",
        str(dest),
    ])


def _hook_png(dest: Path, title: str, w: int, h: int) -> None:
    from PIL import Image, ImageDraw, ImageFont

    words = title.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        nxt = f"{cur} {word}".strip()
        if len(nxt) > 22 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    image = Image.new("RGB", (w, h), (20, 12, 9))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(FONT), 64 if h > 1200 else 48)
    y = h / 2 - 40 * len(lines)
    for line in lines:
        box = draw.textbbox((0, 0), line, font=font)
        draw.text(((w - (box[2] - box[0])) / 2, y), line, font=font, fill=(255, 248, 230))
        y += 84
    image.save(dest)


def _with_hook(body: Path, dest: Path, title: str, w: int, h: int) -> None:
    card = dest.with_suffix(".png")
    _hook_png(card, title, w, h)
    run([
        "-i", str(body), "-i", str(card),
        "-filter_complex", "[1:v]format=rgb24[t];[0:v][t]overlay=enable='lte(t,1.6)'",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(dest),
    ])


def main() -> int:
    assert len(SCENES) >= 20 and len(HOOKS) == 3
    if PREFIX == "chhath":
        told = " ".join(line for _, line in SCENES)
        assert "not started" in told and "rising sun" in told
    assert len(_reveal(0.1)) < len(_reveal(1.0)) == len(REGIONS)
    assert all(STYLE[i] != STYLE[i + 1] for i in range(1, len(SCENES)))
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    stills = JOB / "stills"
    doc = JOB / "doc"
    voice_dir = doc / "retain"
    stills.mkdir(parents=True, exist_ok=True)
    prior = {int(item.get("id", -1)): item for item in load(JOB / "credits.json")}
    credits = []
    made: list[tuple[int, str, float]] = []
    for i, (query, line) in enumerate(SCENES, start=1):
        still = stills / f"{i:02d}.jpg"
        if STYLE[i] == "portrait":
            still = stills / f"portrait_{i:02d}.jpg"
            credits.append(row(i, PORTRAIT[i], _portrait(PORTRAIT[i], still), "generated", "", "", PORTRAIT[i]))
        elif STYLE[i] in {"stat", "fact", "map"}:
            credits.append(row(i, query, "original", "original", "", "", query))
        elif not still.is_file() or still.stat().st_size < 1000:
            try:
                if PREFIX != "roman_empire":
                    _prep._wikimedia(query, still)
                    credits.append(row(i, query, "wikimedia", "see-page", "", "", query))
                else:
                    hit = _fetch_still(query, still, key)
                    credits.append(row(i, query, hit.source, hit.license, hit.creator, hit.page, hit.title))
            except OSError as exc:
                print(f"skip {query!r}: {exc}", file=sys.stderr)
                continue
        else:
            credits.append(prior.get(i) or row(i, query, "cached", "pdm", "", "", query))
        text = voice_dir / f"{i:02d}.txt"
        wav = voice_dir / f"{i:02d}.wav"
        text.parent.mkdir(parents=True, exist_ok=True)
        prior_line = text.read_text(encoding="utf-8") if text.is_file() else ""
        text.write_text(line, encoding="utf-8")
        if prior_line != line and wav.is_file():
            wav.unlink()
        seconds = max(2.4, _narrate(line, wav) + 0.35)
        _bed(_kind(i), voice_dir / f"bed_{i:02d}.wav", seconds)
        made.append((i, line, seconds))
    assert len(made) >= 20, f"need 20 scenes, got {len(made)}"
    music = _music()
    if PREFIX == "chhath":
        drone = ROOT / "jobs" / "raga-tunes" / "yaman_loop.wav"
        if drone.is_file():
            music = drone
        _whoosh(voice_dir / "whoosh.wav")
    outputs = {}
    for name, (w, h) in FORMATS.items():
        parts = []
        raw = doc / "fast_cut" / name / "raw"
        burned = doc / "fast_cut" / name / "burned"
        for i, line, seconds in made:
            clip = raw / f"{i:02d}.mp4"
            out = burned / f"{i:02d}.mp4"
            raw.mkdir(parents=True, exist_ok=True)
            style = STYLE[i]
            if not clip.is_file() or clip.stat().st_size < 1000:
                if style == "map":
                    _map_clip(clip, w, h, seconds, MAP_KIND.get(i, "wide"))
                elif style == "stat":
                    title, values = STATS[i]
                    _stat_clip(clip, w, h, seconds, title, values)
                elif style == "fact":
                    kicker, body_line = FACTS[i]
                    _fact_clip(clip, w, h, seconds, kicker, body_line)
                else:
                    shot = stills / (f"portrait_{i:02d}.jpg" if style == "portrait" else f"{i:02d}.jpg")
                    if PREFIX == "chhath":
                        _layer(shot, clip, seconds, w, h, ("right", "up", "left", "down")[i % 4])
                    else:
                        _glide(shot, clip, seconds, w, h, 1.08 if style == "battle" and PREFIX != "cute_dog" else 1.06)
            if not out.is_file() or out.stat().st_size < 1000:
                shake = style == "battle" and PREFIX != "cute_dog"
                hit = voice_dir / "whoosh.wav" if PREFIX == "chhath" and style in {"photo", "map", "stat"} else None
                _burn(clip, voice_dir / f"{i:02d}.wav", line, out, w, h, seconds, voice_dir / f"bed_{i:02d}.wav", shake, hit)
            parts.append(out)
        body = doc / "fast_cut" / f"{name}_body.mp4"
        _concat(parts, body, music)
        picked = HOOKS[:1] if PREFIX == "chhath" else (HOOKS if name == "vertical" else HOOKS[1:2])
        outputs[name] = []
        runtime = str(int(round(_dur(body) if PREFIX == "chhath" else _dur(body) + 1.6)))
        for hook_id, title in picked:
            title = title.replace("69", runtime)
            final = JOB / f"{PREFIX}_{name}_{hook_id}.mp4"
            if PREFIX == "chhath":
                shutil.copyfile(body, final)
            else:
                _with_hook(body, final, title, w, h)
            outputs[name].append({"hook": hook_id, "title": title, "file": str(final), "seconds": round(_dur(final), 1)})
    write(JOB / "doc_credits.json", credits)
    meta = {
        "scenes": len(made),
        "outputs": outputs,
        "music": "original yaman tanpura loop" if PREFIX == "chhath" else "Kevin MacLeod — Impact Moderato — CC BY 4.0",
        "narration": "piper en_US-lessac-medium",
        "words": "one word pops at a time",
        "pattern": "no two neighboring scenes share a visual style",
    }
    (JOB / "doc.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    from studio.learner import record
    record(PREFIX, {"scenes": len(made), "continuity": "separate_stills", "fault": "separate_photos" if PREFIX == "chhath" else ""})
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "gupta":
        use_gupta()
    elif len(sys.argv) > 1 and sys.argv[1] == "dog":
        use_dog()
    elif len(sys.argv) > 1 and sys.argv[1] == "chhath":
        from studio.visuals.chhath_photo import render
        raise SystemExit(render())
    raise SystemExit(main())
