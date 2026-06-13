"""Generate speech MP3 via Microsoft Edge TTS (free, no API key)."""
import asyncio
import sys

import edge_tts


async def main() -> None:
    if len(sys.argv) < 4:
        print("Usage: tts.py <text> <voice> <output.mp3>", file=sys.stderr)
        sys.exit(1)
    text, voice, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(out_path)


if __name__ == "__main__":
    asyncio.run(main())
