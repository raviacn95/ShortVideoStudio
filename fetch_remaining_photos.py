from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
import urllib.parse
import urllib.request
from PIL import Image

REMAINING_SHOTS = [
    (
        "photo_04_photolysis_b",
        "A vertical 9:16 Studio Ghibli meets Kurzgesagt editorial cartoon illustration of glowing golden ATP battery cylinders and glowing turquoise NADPH energy capsules charging up with brilliant biological power inside a plant chloroplast, clean whimsical cartoon style, rich gouache colors, dark bottom 25 percent, no text",
        42,
    ),
    (
        "photo_08_c4_kranz_a",
        "A vertical 9:16 Studio Ghibli meets Kurzgesagt editorial cartoon illustration of a split comparison: on left a wilted drooping C3 plant leaf under harsh blazing desert sun, on right a thriving, lush green sugarcane and maize plant gleaming brightly in full sunlight, rich warm colors, dark bottom 25 percent, no text",
        88,
    ),
    (
        "photo_08_c4_kranz_b",
        "A vertical 9:16 Studio Ghibli meets Kurzgesagt editorial cartoon illustration of a microscopic plant leaf cross-section showing Kranz anatomy: a glowing wreath-like ring of specialized green bundle-sheath cells surrounding a central vein, clean biological art, dark bottom 25 percent, no text",
        99,
    ),
    (
        "photo_09_outro_a",
        "A vertical 9:16 Studio Ghibli meets Kurzgesagt editorial cartoon illustration of an elegant glowing emerald chloroplast emblem with a bright golden bookmark ribbon icon, floating gently amidst soft glowing spores, clean scientific icon badge, dark bottom 25 percent, no text",
        107,
    ),
    (
        "photo_09_outro_b",
        "A vertical 9:16 Studio Ghibli meets Kurzgesagt editorial cartoon illustration of a breathtaking sunlit botanical forest canopy with sunlight filtering through lush layered green leaves, warm cinematic golden hour bokeh, peaceful nature scene, dark bottom 25 percent, no text",
        115,
    ),
]

ARTIFACT_DIR = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")


def fetch_one(item):
    shot_id, prompt, seed = item
    out_path = ARTIFACT_DIR / f"{shot_id}_gen.jpg"
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=768&height=1344&nologo=true&seed={seed}"
    print(f"Fetching {shot_id}...")
    t0 = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=45) as resp, open(out_path, "wb") as f:
        f.write(resp.read())
    # verify valid image
    with Image.open(out_path) as im:
        w, h = im.size
    print(f"  ✓ {shot_id}: {out_path.name} ({w}x{h}) in {time.monotonic() - t0:.1f}s")
    return out_path


def main():
    print("\n--- Generating Remaining 5 Photosynthesis Shots with Pollinations Flux ---")
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(fetch_one, REMAINING_SHOTS))
    print(f"All {len(results)} remaining shots downloaded successfully!")


if __name__ == "__main__":
    main()
