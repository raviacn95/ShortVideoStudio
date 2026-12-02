import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

out_dir = Path("v7/assets/kongo_gumi")
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "kongo_timeline_infographic.jpg"

w, h = 1080, 1920
canvas = Image.new("RGB", (w, h), "#070B14")
draw = ImageDraw.Draw(canvas)

# Fonts
font_dir = Path("v7/fonts")
def get_font(size: int, bold: bool = True):
    names = ["Montserrat-Black.ttf", "segoeuib.ttf", "arialbd.ttf", "arial.ttf"] if bold else ["Montserrat-Regular.ttf", "segoeui.ttf", "arial.ttf"]
    for name in names:
        p = font_dir / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
        win_p = Path("C:/Windows/Fonts") / name
        if win_p.exists():
            return ImageFont.truetype(str(win_p), size)
    return ImageFont.load_default()

f_title = get_font(50, bold=True)
f_sub = get_font(24, bold=False)
f_era = get_font(34, bold=True)
f_date = get_font(26, bold=True)
f_body = get_font(22, bold=False)
f_badge = get_font(20, bold=True)

# 1. Header
draw.rectangle([(0, 0), (w, 190)], fill="#0B1322")
draw.line([(0, 190), (w, 190)], fill="#F59E0B", width=4)

# Top badge
draw.rectangle([(60, 36), (490, 72)], fill="#1E293B", outline="#F59E0B", width=2)
draw.text((75, 42), "[ 1,400-YEAR TIMELINE & LOGO EVOLUTION ]", font=f_badge, fill="#FBBF24")

draw.text((60, 88), "KONGŌ GUMI: 578 AD TO TODAY", font=f_title, fill="#FFFFFF")
draw.text((60, 148), "WORLD'S OLDEST COMPANY • SACRED TEMPLE MIYADAIKU ARCHITECTURE", font=f_sub, fill="#94A3B8")

# Timeline Spine
spine_x = 80
draw.line([(spine_x, 230), (spine_x, 1780)], fill="#334155", width=4)

eras = [
    {
        "era": "FOUNDING & FIRST TEMPLE",
        "date": "578 AD • ASUKA ERA",
        "desc": "Prince Shotoku invites master builder Shigemitsu Kongo from Baekje to build Shitenno-ji in Osaka.",
        "mark_title": "MARK: Guild Chisel Symbol (Bansho)",
        "product": "PRODUCT: Shitenno-ji 5-Story Pagoda",
        "img": out_dir / "pagoda_shitenno-ji_temple_osaka_13382944064.jpg",
        "is_logo": False,
        "y": 230,
        "h": 340,
        "accent": "#F59E0B"
    },
    {
        "era": "EDO GOLDEN AGE & SCROLL",
        "date": "1603-1868 • EDO ERA",
        "desc": "3-meter genealogical scroll records 40 unbroken generations. 16-clause Shokuka Kokoroe carpenter creed codified.",
        "mark_title": "MARK: Family Guild Circle Mon Crest",
        "product": "PRODUCT: Zero-Nail Interlocking Kumimono",
        "img": out_dir / "nikko_taiyuin_brackets_flat.jpg",
        "is_logo": False,
        "y": 610,
        "h": 340,
        "accent": "#10B981"
    },
    {
        "era": "MEIJI CRISIS & SURVIVAL",
        "date": "1868-1945 • MEIJI & SHOWA",
        "desc": "Survived anti-Buddhist decrees & WW2. 38th head Yoshie Kongo becomes first female leader to preserve the craft.",
        "mark_title": "MARK: Kongo Clan Workshop Banner",
        "product": "PRODUCT: Sacred Heritage Restorations",
        "img": out_dir / "kongo_workers_1900s.jpg",
        "is_logo": False,
        "y": 990,
        "h": 340,
        "accent": "#EF4444"
    },
    {
        "era": "MODERN PRESERVATION ERA",
        "date": "2006 TO TODAY • REIWA ERA",
        "desc": "Acquired by Takamatsu Construction to clear debt while preserving 100+ master craftsmen (Miyadaiku) intact.",
        "mark_title": "LOGO: Circular Diamond Go (Indestructible)",
        "product": "PRODUCT: Shinto Shrines & Buddhist Pagodas",
        "img": out_dir / "kongo_logo.png",
        "is_logo": True,
        "y": 1370,
        "h": 340,
        "accent": "#38BDF8"
    }
]

for item in eras:
    y = item["y"]
    acc = item["accent"]
    
    # Node on spine
    draw.ellipse([(spine_x - 14, y + 25), (spine_x + 14, y + 53)], fill=acc, outline="#FFFFFF", width=3)
    
    # Card Background
    card_box = [(120, y), (1020, y + item["h"])]
    draw.rectangle(card_box, fill="#0F172A", outline="#1E293B", width=2)
    # Accent top border
    draw.rectangle([(120, y), (1020, y + 6)], fill=acc)
    
    # Card Content
    draw.text((145, y + 18), item["date"], font=f_date, fill=acc)
    draw.text((145, y + 54), item["era"], font=f_era, fill="#FFFFFF")
    
    # Description lines
    desc = item["desc"]
    words = desc.split()
    lines = []
    curr = []
    for w_word in words:
        curr.append(w_word)
        if len(" ".join(curr)) > 35:
            lines.append(" ".join(curr))
            curr = []
    if curr:
        lines.append(" ".join(curr))
    
    cur_y = y + 104
    for line in lines[:3]:
        draw.text((145, cur_y), line, font=f_body, fill="#CBD5E1")
        cur_y += 28
        
    draw.text((145, y + 232), f"[MARK] {item['mark_title']}", font=f_body, fill="#FCD34D")
    draw.text((145, y + 268), f"[CORE] {item['product']}", font=f_body, fill="#93C5FD")
    
    # Thumbnail Image on right side of card
    img_p = item["img"]
    if img_p.exists():
        try:
            with Image.open(img_p) as thumb_src:
                if item["is_logo"]:
                    # Logo has transparent background and black letters -> put on clean white badge
                    badge_im = Image.new("RGB", (270, 290), "#FFFFFF")
                    logo_rgba = thumb_src.convert("RGBA")
                    # Fit logo proportionally inside badge
                    logo_rgba.thumbnail((250, 270), Image.Resampling.LANCZOS)
                    lx = (270 - logo_rgba.width) // 2
                    ly = (290 - logo_rgba.height) // 2
                    badge_im.paste(logo_rgba, (lx, ly), logo_rgba)
                    canvas.paste(badge_im, (730, y + 25))
                    draw.rectangle([(730, y + 25), (1000, y + 315)], outline=acc, width=3)
                else:
                    fitted = ImageOps.fit(thumb_src.convert("RGB"), (270, 290), method=Image.Resampling.LANCZOS)
                    canvas.paste(fitted, (730, y + 25))
                    draw.rectangle([(730, y + 25), (1000, y + 315)], outline=acc, width=2)
        except Exception as e:
            print("Error thumbnailing:", img_p, e)

# Footer
draw.rectangle([(0, 1830), (w, 1920)], fill="#050811")
draw.line([(0, 1830), (w, 1830)], fill="#334155", width=2)
draw.text((60, 1855), "KONGŌ GUMI CO., LTD. • 40 GENERATIONS OF SACRED JAPANESE ARCHITECTURE", font=f_sub, fill="#64748B")

canvas.save(out_path, quality=95)
print(f"Generated Clean Timeline Infographic: {out_path} ({out_path.stat().st_size} bytes)")
