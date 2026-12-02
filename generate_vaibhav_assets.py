import os
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

out_dir = Path("v7/assets/vaibhav")
out_dir.mkdir(parents=True, exist_ok=True)

w, h = 1080, 1920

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

f_giant = get_font(140, bold=True)
f_huge = get_font(88, bold=True)
f_title = get_font(52, bold=True)
f_sub = get_font(32, bold=False)
f_bold = get_font(36, bold=True)
f_body = get_font(24, bold=False)
f_badge = get_font(24, bold=True)

def create_card_base(accent="#FFC812"):
    im = Image.new("RGB", (w, h), "#111827")
    draw = ImageDraw.Draw(im)
    # Background tech grid
    for y in range(0, h, 64):
        draw.line([(0, y), (w, y)], fill="#1E293B", width=1)
    for x in range(0, w, 64):
        draw.line([(x, 0), (x, h)], fill="#1E293B", width=1)
    # Luminous center spotlight (ensures Gate-I luma >= 22.0)
    spotlight = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sp_draw = ImageDraw.Draw(spotlight)
    sp_draw.ellipse([(120, 260), (960, 1120)], fill=(45, 65, 105, 160))
    spotlight = spotlight.filter(ImageFilter.GaussianBlur(radius=85))
    im.paste(spotlight, (0, 0), spotlight)
    draw = ImageDraw.Draw(im)
    return im, draw

# ==============================================================================
# CARD 1: Hook Stats (204 RUNS / 53 BALLS / 28 SIXES / AGE 15)
# ==============================================================================
def make_card_hook():
    im, draw = create_card_base("#FFC812")
    
    # Top badge
    draw.rectangle([(75, 128), (560, 174)], fill="#111827", outline="#FFC812", width=3)
    draw.text((95, 136), "[ WORLD RECORD INNINGS ]", font=f_badge, fill="#FFC812")
    
    # Big Number Callouts
    draw.text((75, 260), "204", font=f_giant, fill="#FFFFFF")
    draw.text((430, 310), "RUNS", font=f_huge, fill="#FFC812")
    
    draw.rectangle([(75, 460), (1005, 466)], fill="#1E293B")
    
    draw.text((75, 520), "53 BALLS", font=f_huge, fill="#38BDF8")
    draw.text((75, 660), "28 SIXES", font=f_huge, fill="#EF4444")
    
    # Highlight Box for AGE 15
    draw.rectangle([(75, 830), (1005, 1020)], fill="#1E1B4B", outline="#818CF8", width=4)
    draw.text((115, 860), "THE BATTER IS ONLY", font=f_bold, fill="#A5B4FC")
    draw.text((115, 910), "15 YEARS OLD!", font=f_huge, fill="#FFFFFF")
    
    # Footer context
    draw.text((75, 1100), "DOHA • LIST A CRICKET • STRIKE RATE: 384.9", font=f_bold, fill="#94A3B8")
    
    out_p = out_dir / "card_01_hook.png"
    im.save(out_p)
    print("Saved", out_p.name)

# ==============================================================================
# CARD 2: Scoreboard (Target 250 -> Chased in 14.2 Overs)
# ==============================================================================
def make_card_scoreboard():
    im, draw = create_card_base("#38BDF8")
    
    draw.rectangle([(75, 128), (540, 174)], fill="#111827", outline="#38BDF8", width=3)
    draw.text((95, 136), "[ THE IMPOSSIBLE CHASE ]", font=f_badge, fill="#38BDF8")
    
    draw.text((75, 240), "TARGET: 250", font=f_huge, fill="#E2E8F0")
    draw.text((75, 360), "CHASED IN 14.2 OVERS!", font=f_huge, fill="#38BDF8")
    
    # Scorecard Box
    draw.rectangle([(75, 520), (1005, 960)], fill="#0F172A", outline="#334155", width=3)
    draw.rectangle([(75, 520), (1005, 600)], fill="#1E293B")
    draw.text((110, 540), "INDIA A vs UAE • DOHA SCORECARD", font=f_bold, fill="#F8FAFC")
    
    draw.text((110, 640), "TOTAL TARGET:", font=f_sub, fill="#94A3B8")
    draw.text((620, 630), "250 RUNS", font=f_bold, fill="#FFFFFF")
    
    draw.text((110, 720), "OVERS TAKEN:", font=f_sub, fill="#94A3B8")
    draw.text((620, 710), "14.2 OVERS", font=f_bold, fill="#38BDF8")
    
    draw.text((110, 800), "VAIBHAV'S SHARE:", font=f_sub, fill="#94A3B8")
    draw.text((620, 790), "204 RUNS (82%)", font=f_bold, fill="#FFC812")
    
    draw.text((110, 880), "BOUNDARY RUNS:", font=f_sub, fill="#94A3B8")
    draw.text((620, 870), "196 RUNS (96%)", font=f_bold, fill="#EF4444")
    
    draw.text((75, 1020), "FASTEST TEAM CHASE OF 250 IN LIST A HISTORY", font=f_bold, fill="#A3E635")
    
    out_p = out_dir / "card_02_scoreboard.png"
    im.save(out_p)
    print("Saved", out_p.name)

# ==============================================================================
# CARD 3: Sacrifice (Farmer's Son / Farmland Sold / 100km to Patna)
# ==============================================================================
def make_card_sacrifice():
    im, draw = create_card_base("#F59E0B")
    
    draw.rectangle([(75, 128), (560, 174)], fill="#111827", outline="#F59E0B", width=3)
    draw.text((95, 136), "[ THE PRICE OF A DREAM ]", font=f_badge, fill="#F59E0B")
    
    draw.text((75, 230), "FARMER'S SON", font=f_huge, fill="#FFFFFF")
    draw.text((75, 330), "FROM BIHAR", font=f_huge, fill="#F59E0B")
    
    # Box 1: Land Sold
    draw.rectangle([(75, 480), (1005, 680)], fill="#1C1917", outline="#78350F", width=3)
    draw.text((110, 510), "FATHER SOLD FARMLAND", font=f_title, fill="#FDE68A")
    draw.text((110, 580), "To fund his cricket gear, kit and coaching.", font=f_sub, fill="#D6D3D1")
    
    # Box 2: 100 KM Travel
    draw.rectangle([(75, 720), (1005, 920)], fill="#1E1B4B", outline="#4338CA", width=3)
    draw.text((110, 750), "100 KM TO PATNA", font=f_title, fill="#A5B4FC")
    draw.text((110, 820), "3 times a week, waking at 4 AM for 4 years.", font=f_sub, fill="#C7D2FE")
    
    draw.text((75, 990), "AGAIN AND AGAIN. ZERO SPONSORS. PURE BELIEF.", font=f_bold, fill="#CBD5E1")
    
    out_p = out_dir / "card_03_sacrifice.png"
    im.save(out_p)
    print("Saved", out_p.name)

# ==============================================================================
# CARD 4: Rise (Age 12, 13, 14, 15 Progression)
# ==============================================================================
def make_card_rise():
    im, draw = create_card_base("#10B981")
    
    draw.rectangle([(75, 128), (520, 174)], fill="#111827", outline="#10B981", width=3)
    draw.text((95, 136), "[ METEORIC RISE ]", font=f_badge, fill="#10B981")
    
    draw.text((75, 230), "THE PRODIGY TIMELINE", font=f_title, fill="#FFFFFF")
    
    steps = [
        ("AT 12 YEARS", "FIRST-CLASS DEBUT", "Youngest modern Indian player", "#94A3B8"),
        ("AT 13 YEARS", "1.1 CRORE IPL AUCTION", "Youngest player bought in IPL history", "#FFC812"),
        ("AT 14 YEARS", "FIRST BALL IN IPL: 6", "Followed by 100 off 35 balls (2nd fastest ever)", "#38BDF8"),
        ("AT 15 YEARS", "204 OFF 53 BALLS", "Fastest List A double-ton in world history", "#10B981")
    ]
    
    y = 330
    for age, title, note, col in steps:
        draw.rectangle([(75, y), (1005, y + 140)], fill="#0F172A", outline=col, width=2)
        draw.text((105, y + 20), age, font=f_badge, fill=col)
        draw.text((320, y + 15), title, font=f_bold, fill="#FFFFFF")
        draw.text((320, y + 70), note, font=f_body, fill="#94A3B8")
        y += 165
        
    out_p = out_dir / "card_04_rise.png"
    im.save(out_p)
    print("Saved", out_p.name)

# ==============================================================================
# CARD 5: Record Comparison (103 Balls vs 52 Balls)
# ==============================================================================
def make_card_records():
    im, draw = create_card_base("#EF4444")
    
    draw.rectangle([(75, 128), (540, 174)], fill="#111827", outline="#EF4444", width=3)
    draw.text((95, 136), "[ WORLD RECORDS BROKEN ]", font=f_badge, fill="#EF4444")
    
    draw.text((75, 230), "FASTEST DOUBLE HUNDRED", font=f_title, fill="#FFFFFF")
    
    # Old Record Bar
    draw.rectangle([(75, 340), (1005, 470)], fill="#1E293B")
    draw.rectangle([(75, 340), (950, 470)], fill="#475569")
    draw.text((105, 360), "PREVIOUS RECORD: CHAD BOWES", font=f_badge, fill="#CBD5E1")
    draw.text((105, 400), "103 BALLS", font=f_bold, fill="#F1F5F9")
    
    # New Record Bar (Smashed by 51 balls!)
    draw.rectangle([(75, 510), (1005, 660)], fill="#1E293B", outline="#22C55E", width=3)
    draw.rectangle([(75, 510), (520, 660)], fill="#22C55E")
    draw.text((105, 530), "VAIBHAV SURYAVANSHI (AGE 15)", font=f_badge, fill="#052E16")
    draw.text((105, 570), "52 BALLS!", font=f_giant, fill="#FFFFFF")
    
    # 28 Sixes Box
    draw.rectangle([(75, 730), (1005, 960)], fill="#1C1917", outline="#EF4444", width=4)
    draw.text((105, 760), "28 SIXES IN ONE INNINGS", font=f_title, fill="#EF4444")
    draw.text((105, 830), "MOST SIXES IN ANY PROFESSIONAL MATCH EVER", font=f_bold, fill="#FFFFFF")
    draw.text((105, 890), "(Old List A Record: 23 by D'Arcy Short)", font=f_sub, fill="#A8A29E")
    
    out_p = out_dir / "card_05_records.png"
    im.save(out_p)
    print("Saved", out_p.name)

# ==============================================================================
# CARD 6: Father's Quote & Punchline
# ==============================================================================
def make_card_punchline():
    im, draw = create_card_base("#FFC812")
    
    draw.rectangle([(75, 128), (520, 174)], fill="#111827", outline="#FFC812", width=3)
    draw.text((95, 136), "[ THE REAL VERDICT ]", font=f_badge, fill="#FFC812")
    
    # Quote Box
    draw.rectangle([(75, 240), (1005, 560)], fill="#18181B", outline="#F59E0B", width=3)
    draw.text((105, 270), '"HE IS NOT A BIG CRICKETER', font=f_title, fill="#FBBF24")
    draw.text((105, 340), 'UNTIL HE PLAYS TESTS."', font=f_title, fill="#FBBF24")
    draw.text((105, 450), "— SANJIV SURYAVANSHI (HIS FATHER)", font=f_bold, fill="#E2E8F0")
    draw.text((105, 500), "GROUNDED. HUNGRY. UNSTOPPABLE.", font=f_badge, fill="#94A3B8")
    
    # Vaibhav Name Hero Block
    draw.rectangle([(75, 620), (1005, 900)], fill="#0B1322", outline="#38BDF8", width=3)
    draw.text((105, 660), "REMEMBER THE NAME:", font=f_bold, fill="#38BDF8")
    draw.text((105, 720), "VAIBHAV", font=f_giant, fill="#FFFFFF")
    draw.text((105, 820), "SURYAVANSHI • 15", font=f_huge, fill="#FFC812")
    
    out_p = out_dir / "card_06_punchline.png"
    im.save(out_p)
    print("Saved", out_p.name)

make_card_hook()
make_card_scoreboard()
make_card_sacrifice()
make_card_rise()
make_card_records()
make_card_punchline()
