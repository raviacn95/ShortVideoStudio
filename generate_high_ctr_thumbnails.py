from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")


def build_story2_high_ctr_cover(out_path: Path):
    """
    PAPA CALLING... 20 YEARS AFTER HIS DEATH
    Phone taking 70% of screen. Pure black background. Red/Green incoming-call indicator.
    """
    w, h = 1080, 1920
    im = Image.new("RGB", (w, h), (5, 5, 8))
    draw = ImageDraw.Draw(im)

    # Ambient spotlight in center
    spotlight = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(spotlight)
    s_draw.ellipse([(140, 400), (940, 1500)], fill=(20, 35, 60, 180))
    im = Image.alpha_composite(im.convert("RGBA"), spotlight).convert("RGB")
    draw = ImageDraw.Draw(im)

    # 1. Phone body taking 70% of screen width & height
    px0, py0 = 150, 460
    px1, py1 = 930, 1580
    # Phone outer chassis (metallic blue-black)
    draw.rounded_rectangle([(px0, py0), (px1, py1)], radius=60, fill=(18, 24, 38), outline=(60, 80, 120), width=6)
    # Screen bezel
    draw.rounded_rectangle([(px0 + 40, py0 + 80), (px1 - 40, py1 - 220)], radius=30, fill=(7, 12, 22), outline=(30, 45, 70), width=4)

    # Screen contents: Incoming Call
    sx0, sy0 = px0 + 40, py0 + 80
    sx1, sy1 = px1 - 40, py1 - 220
    # Incoming call banner
    draw.rounded_rectangle([(sx0 + 30, sy0 + 40), (sx1 - 30, sy0 + 110)], radius=14, fill=(239, 68, 68), outline=(255, 255, 255), width=2)
    draw.text((sx0 + 130, sy0 + 55), "● INCOMING CALL...", fill=(255, 255, 255))

    # Giant Caller ID: PAPA
    draw.rounded_rectangle([(sx0 + 30, sy0 + 160), (sx1 - 30, sy0 + 420)], radius=24, fill=(15, 23, 42), outline=(56, 189, 248), width=3)
    draw.text((sx0 + 210, sy0 + 190), "DAD / पापा", fill=(56, 189, 248))
    draw.text((sx0 + 100, sy0 + 280), "UNKNOWN LINE", fill=(148, 163, 184))
    draw.text((sx0 + 70, sy0 + 340), "TIME-LOCKED VOICEMAIL", fill=(250, 204, 21))

    # Accept / Decline glowing call buttons
    # Decline (Red)
    draw.rounded_rectangle([(sx0 + 50, sy1 - 180), (sx0 + 260, sy1 - 60)], radius=30, fill=(220, 38, 38), outline=(255, 100, 100), width=3)
    draw.text((sx0 + 90, sy1 - 135), "DECLINE", fill=(255, 255, 255))
    # Accept (Green)
    draw.rounded_rectangle([(sx1 - 260, sy1 - 180), (sx1 - 50, sy1 - 60)], radius=30, fill=(22, 163, 74), outline=(100, 255, 150), width=3)
    draw.text((sx1 - 220, sy1 - 135), "ANSWER", fill=(255, 255, 255))

    # Vintage keypad area below screen
    for r in range(3):
        for c in range(3):
            kx = px0 + 140 + c * 190
            ky = py1 - 180 + r * 50
            draw.rounded_rectangle([(kx, ky), (kx + 150, ky + 36)], radius=10, fill=(28, 36, 52))

    # 2. TOP HEADLINE BANNER (Huge High-CTR Text)
    draw.rounded_rectangle([(60, 80), (1020, 400)], radius=24, fill=(0, 0, 0, 240), outline=(239, 68, 68), width=4)
    draw.text((100, 110), "PAPA CALLING...", fill=(255, 255, 255))
    draw.text((100, 220), "20 YEARS", fill=(239, 68, 68))
    draw.text((100, 305), "AFTER HIS DEATH", fill=(255, 255, 255))

    # 3. BOTTOM SUB-HOOK
    draw.rounded_rectangle([(60, 1640), (1020, 1840)], radius=20, fill=(11, 19, 30), outline=(56, 189, 248), width=3)
    draw.text((90, 1670), "WHAT HAPPENED WHEN HE ANSWERED?", fill=(250, 204, 21))
    draw.text((90, 1750), "THE RECORDED MESSAGE THAT SHOOK HIM", fill=(241, 245, 249))

    im.save(out_path, format="JPEG", quality=95)
    print(f"  ✓ High-CTR Cover Generated: {out_path.name}")


def build_story1_high_ctr_cover(out_path: Path):
    """
    ₹28 CRORE FOUND IN TRASH
    Garbage dump background, shocked faces, winning lottery ticket.
    """
    w, h = 1080, 1920
    im = Image.new("RGB", (w, h), (15, 12, 10))
    draw = ImageDraw.Draw(im)

    # Load real landfill image if available as backdrop
    landfill_raw = Path("real_story_assets/l_07a_landfill.jpg")
    if landfill_raw.exists():
        with Image.open(landfill_raw) as bg:
            bg_fit = ImageOps.fit(bg.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
            bg_dark = Image.new("RGBA", (w, h), (15, 12, 10, 180))
            im = Image.alpha_composite(bg_fit.convert("RGBA"), bg_dark).convert("RGB")
            draw = ImageDraw.Draw(im)

    # 1. GIANT TOP HEADLINE BANNER
    draw.rounded_rectangle([(60, 80), (1020, 440)], radius=24, fill=(11, 19, 30, 245), outline=(245, 158, 11), width=4)
    draw.text((100, 110), "₹28 CRORE", fill=(250, 204, 21))
    draw.text((100, 240), "FOUND IN TRASH", fill=(255, 255, 255))
    draw.text((100, 350), "THE FATAL FAMILY MISTAKE", fill=(239, 68, 68))

    # 2. CENTER GRAPHIC: THE DISCARDED TICKET & WALLET
    draw.rounded_rectangle([(100, 520), (980, 1200)], radius=28, fill=(18, 24, 38, 240), outline=(250, 204, 21), width=4)
    # Lottery ticket card
    draw.rounded_rectangle([(140, 560), (940, 840)], radius=18, fill=(254, 240, 138), outline=(217, 119, 6), width=3)
    draw.text((180, 590), "GOVERNMENT LOTTERY BUMPER", fill=(180, 83, 9))
    draw.text((180, 660), "JACKPOT: ₹28,00,00,000", fill=(220, 38, 38))
    draw.text((180, 750), "TICKET NO: #7829-9182 WINNER", fill=(15, 23, 42))

    # Old Wallet & Shock callout
    draw.rounded_rectangle([(140, 870), (940, 1150)], radius=18, fill=(30, 41, 59), outline=(148, 163, 184), width=2)
    draw.text((180, 900), "THROWN IN DUMPSTER AFTER FUNERAL", fill=(239, 68, 68))
    draw.text((180, 970), "FAMILY HIRED BULLDOZERS TO SEARCH", fill=(241, 245, 249))
    draw.text((180, 1050), "BUT A SANITATION WORKER CLAIMED IT!", fill=(52, 211, 153))

    # 3. BOTTOM HOOK BANNER
    draw.rounded_rectangle([(60, 1620), (1020, 1840)], radius=20, fill=(11, 19, 30), outline=(245, 158, 11), width=3)
    draw.text((90, 1650), "WHO DESERVED THE FORTUNE?", fill=(250, 204, 21))
    draw.text((90, 1740), "THE GREEDY RELATIVES OR THE WORKER?", fill=(241, 245, 249))

    im.save(out_path, format="JPEG", quality=95)
    print(f"  ✓ High-CTR Cover Generated: {out_path.name}")


def build_story3_high_ctr_cover(out_path: Path):
    """
    EVERYONE CALLED HIM A FAILURE -> 5 YEARS LATER...
    Split-screen: Left side failed report card (red marks), Right side millionaire founder at podium.
    """
    w, h = 1080, 1920
    im = Image.new("RGB", (w, h), (10, 14, 24))
    draw = ImageDraw.Draw(im)

    # 1. TOP HEADER BANNER
    draw.rounded_rectangle([(60, 80), (1020, 380)], radius=24, fill=(11, 19, 30, 245), outline=(239, 68, 68), width=4)
    draw.text((90, 110), "EVERYONE CALLED HIM", fill=(255, 255, 255))
    draw.text((90, 200), "A FAILURE", fill=(239, 68, 68))
    draw.text((90, 300), "5 YEARS LATER... THE REVENGE", fill=(250, 204, 21))

    # 2. SPLIT SCREEN COMPARISON (y=440 to 1540)
    # Left Half: The Failure (x=80 to 520)
    draw.rounded_rectangle([(80, 440), (520, 1540)], radius=20, fill=(30, 15, 20), outline=(239, 68, 68), width=3)
    draw.text((100, 470), "THEN: ZERO MARKS", fill=(239, 68, 68))
    draw.line([(100, 520), (500, 520)], fill=(239, 68, 68), width=2)
    draw.text((110, 560), "MATHS: 02/100", fill=(255, 100, 100))
    draw.text((110, 640), "SCIENCE: 00/100", fill=(255, 100, 100))
    draw.text((110, 720), "ENGLISH: 05/100", fill=(255, 100, 100))
    draw.rounded_rectangle([(110, 830), (490, 980)], radius=12, fill=(220, 38, 38))
    draw.text((150, 880), "FAILED", fill=(255, 255, 255))
    draw.text((110, 1040), "'YOU WILL NEVER", fill=(148, 163, 184))
    draw.text((110, 1110), "SUCCEED AT THIS RATE'", fill=(148, 163, 184))
    draw.text((110, 1180), "- TEACHER", fill=(239, 68, 68))

    # Right Half: The Millionaire (x=560 to 1000)
    draw.rounded_rectangle([(560, 440), (1000, 1540)], radius=20, fill=(10, 35, 25), outline=(52, 211, 153), width=3)
    draw.text((580, 470), "NOW: TECH FOUNDER", fill=(52, 211, 153))
    draw.line([(580, 520), (980, 520)], fill=(52, 211, 153), width=2)
    draw.text((590, 560), "APP ACQUIRED", fill=(250, 204, 21))
    draw.text((590, 640), "FOR MILLIONS", fill=(250, 204, 21))
    draw.text((590, 720), "CHIEF GUEST", fill=(241, 245, 249))
    draw.rounded_rectangle([(590, 830), (970, 980)], radius=12, fill=(22, 163, 74))
    draw.text((610, 880), "STANDING OVATION", fill=(255, 255, 255))
    draw.text((590, 1040), "'NO ONE EVER ASKED", fill=(241, 245, 249))
    draw.text((590, 1110), "WHAT I COULD DO'", fill=(52, 211, 153))
    draw.text((590, 1180), "- RAHUL", fill=(250, 204, 21))

    # 3. BOTTOM HOOK BANNER
    draw.rounded_rectangle([(60, 1620), (1020, 1840)], radius=20, fill=(11, 19, 30), outline=(52, 211, 153), width=3)
    draw.text((90, 1650), "THE HISTORIC REDEMPTION", fill=(250, 204, 21))
    draw.text((90, 1740), "WHAT'S ONE THING PEOPLE UNDERESTIMATED?", fill=(241, 245, 249))

    im.save(out_path, format="JPEG", quality=95)
    print(f"  ✓ High-CTR Cover Generated: {out_path.name}")


def main():
    print("=" * 75)
    print(" GENERATING HIGH-CTR REEL COVERS (CTR-OPTIMIZED)")
    print("=" * 75)
    covers = [
        ("lottery", build_story1_high_ctr_cover),
        ("voice20", build_story2_high_ctr_cover),
        ("failed_exam", build_story3_high_ctr_cover),
    ]

    for vkey, func in covers:
        out_local = Path(f"out_viral_stories/{vkey}/thumbnails/cover_high_ctr.jpg")
        out_local.parent.mkdir(parents=True, exist_ok=True)
        func(out_local)

        # Mirror as top cover_01.jpg as well
        cov1 = Path(f"out_viral_stories/{vkey}/thumbnails/cover_01.jpg")
        cov1.write_bytes(out_local.read_bytes())

        art_cov = artifact_dir / f"{vkey}_cover_high_ctr.jpg"
        art_cov.write_bytes(out_local.read_bytes())
        (artifact_dir / f"{vkey}_cover_01.jpg").write_bytes(out_local.read_bytes())
        (workspace_dir / f"{vkey}_cover_high_ctr.jpg").write_bytes(out_local.read_bytes())

    print("\nAll 3 High-CTR Thumbnails Generated & Deployed!")


if __name__ == "__main__":
    main()
