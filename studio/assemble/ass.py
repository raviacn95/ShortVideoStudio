from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")


def scenes(script: dict[str, Any]) -> list[dict[str, Any]]:
    cursor = 0.0
    out = []
    for beat in script.get("beats") or []:
        dur = float(beat["duration"])
        out.append({**beat, "start": cursor, "end": cursor + dur, "duration": dur})
        cursor += dur
    return out


def group_words(words: list[dict[str, Any]], lo: int, hi: int) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    i = 0
    while i < len(words):
        take = min(hi, len(words) - i)
        if take < lo and groups and len(groups[-1]) + take <= hi:
            groups[-1].extend(words[i:])
            break
        groups.append(list(words[i : i + max(take, 1)]))
        i += max(take, 1)
    return groups


def build_ass(
    words: list[dict[str, Any]],
    width: int,
    height: int,
    brand: dict[str, Any],
    font_name: str,
    punches: list[dict[str, Any]] | None = None,
) -> str:
    cap = brand.get("captions") or {}
    safe = brand.get("safe_zone") or {}
    scale = height / 1920
    size = max(18, int(int(cap.get("size", 72)) * scale))
    margin_v = max(8, int(int(safe.get("bottom", 150)) * scale))
    margin_h = max(8, int(int(safe.get("sides", 60)) * scale))
    primary_hex = str(cap.get("color", "#FFFFFF"))
    hi_hex = str(cap.get("highlight", "#FFD400"))
    primary = _ass_color(primary_hex)
    hi = _ass_color(hi_hex)
    outline = _ass_color(str(cap.get("stroke", "#0F0F14")))
    outline_w = max(1, int(int(cap.get("stroke_width", 6)) * scale))
    shadow = max(0, int(cap.get("shadow", 3)))
    fade_ms = max(0, int(cap.get("fade_ms", 160)))
    lo = int(cap.get("words_min", 3))
    hi_n = int(cap.get("words_max", 5))
    max_lines = int(cap.get("max_lines", 2))
    upper = bool(cap.get("uppercase", False))
    # position: fraction of frame height for the caption centre (0.62 = lower-middle, clear of
    # the platform UI); unset keeps the old bottom-anchored captions.
    pos = cap.get("position")
    margin_l = margin_r = margin_h
    cx = width // 2
    box = brand.get("caption_box") or {}
    if box:  # VIRAL_SHORTS_BIBLE safe zone in 1080x1920 units: clear of the title (bottom) and buttons (right)
        sx = width / 1080
        margin_l, margin_r = int(float(box["x0"]) * sx), int((1080 - float(box["x1"])) * sx)
        cx = (margin_l + width - margin_r) // 2
    cy = int(height * float(pos)) if pos else 0
    if box and pos:
        cy = min(max(cy, int(float(box["y0"]) * scale) + size), int(float(box["y1"]) * scale) - size)
    place = f"\\an5\\pos({cx},{cy})" if pos else ""
    pop = int(cap.get("pop", 112))
    tones = {"fail": str(cap.get("fail_color") or ""), "fix": str(cap.get("fix_color") or "")}
    header = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {width}\nPlayResY: {height}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Caption,{font_name},{size},{primary},{hi},{outline},&H64000000,1,0,0,0,100,100,0,0,1,{outline_w},{shadow},2,"
        f"{margin_l},{margin_r},{margin_v},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
    groups = group_words(words, lo, hi_n)
    for n, group in enumerate(groups):
        start = float(group[0]["start"])
        end = float(group[-1]["end"])
        if n + 1 < len(groups):  # hold through short pauses so the screen never flickers empty mid-sentence
            end = max(end, min(float(groups[n + 1][0]["start"]), end + 0.35))
        body = _body(group, start, hi_hex, primary_hex, max_lines, upper=upper, pop=pop, tones=tones)
        lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Caption,,0,0,0,,{{{place}\\fad(0,{fade_ms})}}{body}\n")
    for punch in punches or []:
        text = str(punch.get("text") or "").replace("{", "").replace("}", "")
        if not text:
            continue
        y = int(height * 820 / 1920)
        lines.append(
            f"Dialogue: 1,{_ts(float(punch['start']))},{_ts(float(punch['end']))},Caption,,0,0,0,,"
            f"{{\\an5\\pos({width // 2},{y})\\fs{int(170 * scale)}\\fscx60\\fscy60\\t(0,120,\\fscx112\\fscy112)\\t(120,220,\\fscx100\\fscy100)}}{text}\n"
        )
    return "".join(lines)


def reveal_times(ass: str) -> list[tuple[str, float]]:
    found = []
    for line in ass.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(",", 9)
        base = _parse_ts(parts[1])
        body = parts[9]
        for match in re.finditer(r"\\t\((\d+),\d+,\\alpha&H00&\\1c&H[0-9A-Fa-f]+&(?:\\fscx\d+\\fscy\d+)?\)(?:\\t\([^)]*\))*\}(\S+)", body):
            found.append((match.group(2).strip(), base + int(match.group(1)) / 1000))
    return found


def write_caption_txt(script: dict[str, Any], brand: dict[str, Any], ai: bool) -> str:
    hook = script["hook"]["text"] if isinstance(script.get("hook"), dict) else str(script.get("hook", ""))
    hook = _EMOJI.sub("", hook).strip()
    body = [str(b["line"]) for b in script.get("beats") or [] if b.get("role") not in {"hook", "cta"}]
    cta = str(script.get("cta") or "")
    tags = [str(t) for t in (script.get("hashtags") or [])][:8]
    lines = [hook, *body, cta, " ".join(tags)]
    if ai:
        lines.append(str(brand.get("disclosure") or "AI-generated"))
    return "\n".join(line for line in lines if line) + "\n"


def _body(group: list[dict[str, Any]], start: float, hi: str, primary: str, max_lines: int, *, upper: bool = False, pop: int = 112, tones: dict[str, str] | None = None) -> str:
    """Each word appears and pops when spoken, stays in the highlight colour while it is the
    active word, then settles to the primary colour when the next word starts. Failure and
    payoff words (studio/story/viral_rules.py) light up and stay in their own colour."""
    from studio.story.viral_rules import word_tone

    tones = tones or {}
    starts = [max(0, int(round((float(w["start"]) - start) * 1000))) for w in group]
    rendered = []
    index = 0
    fade = 90
    for chunk in _lines(group, max_lines):
        bits = []
        for word in chunk:
            delay = starts[index]
            text = str(word["word"]).replace("{", "(").replace("}", ")")
            text = text.upper() if upper else text
            tone = tones.get(word_tone(text) or "") or ""
            lit, rest = (tone, tone) if tone else (hi, primary)
            settle = ""
            if index + 1 < len(group):
                off = max(delay + fade, starts[index + 1])
                settle = f"\\t({off},{off + 80},\\1c&{_bgr(rest)}&\\fscx100\\fscy100)"
            bits.append(
                f"{{\\alpha&HFF&\\fscx80\\fscy80\\1c&{_bgr(primary)}&"
                f"\\t({delay},{delay + fade},\\alpha&H00&\\1c&{_bgr(lit)}&\\fscx{pop}\\fscy{pop}){settle}}}{text}"
            )
            index += 1
        rendered.append(" ".join(bits))
    return r"\N".join(rendered)


def _lines(group: list[dict[str, Any]], max_lines: int) -> list[list[dict[str, Any]]]:
    if max_lines < 2 or len(group) <= 3:
        return [group]
    mid = (len(group) + 1) // 2
    return [group[:mid], group[mid:]]


def _bgr(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"H00{b}{g}{r}".upper()


def _ass_color(hex_color: str) -> str:
    return f"&{_bgr(hex_color)}&"


def _ts(t: float) -> str:
    cs = max(0, int(round(t * 100)))
    s, cs = divmod(cs, 100)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _parse_ts(raw: str) -> float:
    h, m, rest = raw.split(":")
    s, cs = rest.split(".")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(cs) / 100


def font_file(cfg_root: Path, brand: dict[str, Any]) -> tuple[str, Path | None]:
    fonts = brand.get("fonts") or {}
    key = (brand.get("captions") or {}).get("font") or "heading"
    spec = fonts.get(key) or {}
    rel = spec.get("file")
    if rel:
        path = (cfg_root / rel).resolve()
        if path.is_file():
            return str(spec.get("family") or "Arial"), path
    windir = Path("C:/Windows/Fonts/arialbd.ttf")
    if windir.is_file():
        return "Arial", windir
    return "Arial", None
