"""Generate speech MP3 via Microsoft Edge TTS (free, no API key)."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path


def _usage() -> None:
    sys.stderr.write("Usage: tts.py <text> <voice> <output.mp3> [words.json]\n")
    sys.stderr.write("   or: tts.py <text.txt> <voice> <rate> <output.mp3> <words.json>\n")


async def _stream(text: str, voice: str, rate: str, out_audio: str, out_json: str | None) -> None:
    import edge_tts

    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, voice, rate=rate)
    words = []
    with open(out_audio, "wb") as handle:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                handle.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "text": chunk["text"],
                    "start": chunk["offset"] / 1e7,
                    "end": (chunk["offset"] + chunk["duration"]) / 1e7,
                })
    if out_json:
        Path(out_json).write_text(json.dumps(words), encoding="utf-8")


async def main() -> None:
    args = sys.argv[1:]
    if len(args) == 5:
        text = Path(args[0]).read_text(encoding="utf-8")
        voice, rate, out_audio, out_json = args[1], args[2], args[3], args[4]
    elif len(args) in {3, 4}:
        text, voice, out_audio = args[0], args[1], args[2]
        rate, out_json = "+0%", args[3] if len(args) == 4 else None
    else:
        _usage()
        raise SystemExit(1)
    await _stream(text, voice, rate, out_audio, out_json)


if __name__ == "__main__":
    asyncio.run(main())
