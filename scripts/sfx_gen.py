"""Procedural SFX (whoosh, riser, boom). No bundled samples."""
from __future__ import annotations

import math
import json
import os
import random
import struct
import sys
import wave

SR = 48000


def _write_stereo(path: str, samples: list[tuple[float, float]]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        buf = bytearray()
        for left, right in samples:
            il = max(-32767, min(32767, int(left * 32767)))
            ir = max(-32767, min(32767, int(right * 32767)))
            buf += struct.pack("<hh", il, ir)
        w.writeframes(buf)


def gen_whoosh(path: str, dur: float = 0.36) -> None:
    n = int(SR * dur)
    lp = 0.0
    out: list[tuple[float, float]] = []
    for i in range(n):
        t = i / n
        env = math.sin(math.pi * t) ** 1.7
        cutoff = 0.04 + 0.35 * math.sin(math.pi * t)
        noise = random.uniform(-1.0, 1.0)
        lp += cutoff * (noise - lp)
        pan = 0.5 + 0.35 * (t * 2 - 1)
        val = lp * env * 0.85
        out.append((val * (1 - pan * 0.5), val * (0.5 + pan * 0.5)))
    _write_stereo(path, out)


def gen_boom(path: str, dur: float = 0.55) -> None:
    n = int(SR * dur)
    phase = 0.0
    out: list[tuple[float, float]] = []
    for i in range(n):
        t = i / SR
        freq = 32.0 + 78.0 * math.exp(-t * 9.5)
        phase += 2 * math.pi * freq / SR
        env = math.exp(-t * 3.8) * min(1.0, t / 0.008)
        sub = math.sin(phase) * env
        punch = random.uniform(-1.0, 1.0) * math.exp(-t * 45.0) * 0.35
        val = max(-0.95, min(0.95, (sub + punch) * 0.9))
        out.append((val, val))
    _write_stereo(path, out)


def gen_riser(path: str, dur: float = 1.1) -> None:
    n = int(SR * dur)
    phase = 0.0
    lp = 0.0
    out: list[tuple[float, float]] = []
    for i in range(n):
        t = i / n
        freq = 110.0 * (4.2**t)
        phase += 2 * math.pi * freq / SR
        env = (t**2.2) * (1.0 - max(0.0, (t - 0.94) / 0.06))
        noise = random.uniform(-1.0, 1.0)
        lp += (0.03 + 0.25 * t) * (noise - lp)
        val = (0.45 * math.sin(phase) + 0.55 * lp) * env * 0.72
        out.append((val, val))
    _write_stereo(path, out)


def main() -> None:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "assets/sfx"
    targets = (
        (os.path.join(out_dir, "whoosh.wav"), gen_whoosh),
        (os.path.join(out_dir, "boom.wav"), gen_boom),
        (os.path.join(out_dir, "riser.wav"), gen_riser),
    )
    for path, fn in targets:
        created = not os.path.exists(path)
        if created:
            fn(path)
        lic = os.path.splitext(path)[0] + ".license.json"
        if created and not os.path.exists(lic):
            with open(lic, "w", encoding="utf-8") as fh:
                json.dump({"source": "procedural: scripts/sfx_gen.py", "license": "original", "commercial_use": True}, fh, indent=2)


if __name__ == "__main__":
    main()