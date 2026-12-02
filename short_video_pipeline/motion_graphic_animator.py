"""Render clean, story-specific documentary motion graphics with Pillow + FFmpeg."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG = (11, 19, 30)
PANEL = (20, 32, 48)
WHITE = (239, 244, 250)
MUTED = (150, 166, 184)
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_MONO = "C:/Windows/Fonts/consolab.ttf"


def _font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _ease(v: float) -> float:
    v = max(0.0, min(1.0, v))
    return v * v * (3.0 - 2.0 * v)


def _label(d: ImageDraw.ImageDraw, text: str, xy: Tuple[int, int], color, size=28):
    d.text(xy, text.upper(), fill=color, font=_font(FONT_MONO, size))


def _draw_scene(im: Image.Image, topic: str, scene: int, t: float, accent):
    d = ImageDraw.Draw(im)
    pulse = 0.5 + 0.5 * math.sin(t * math.tau)
    reveal = _ease(min(1.0, t * 1.5))
    # Editorial frame system: generous negative space, clear hierarchy, consistent slate palette.
    d.rounded_rectangle([58, 300, 1022, 1120], radius=32, fill=PANEL, outline=(42, 58, 78), width=2)
    d.line([(92, 1060), (988, 1060)], fill=(42, 58, 78), width=2)

    if scene >= 5:
        if scene > 5:
            stories = {
                "apollo_12_lightning": ("12", "APOLLO 12", ("SCE NORMAL", "AUX SELECTED"), ["LIGHTNING", "SIGNAL LOSS", "SWITCH", "SAFE RETURN"], "MISSION CONTROL / SWITCH LOG"),
                "bear_ww3_1962": ("1962", "COLD WAR ALERT", ("UNKNOWN CONTACT", "BEAR IDENTIFIED"), ["RADAR", "ALERT", "FIGHTERS", "STAND DOWN"], "ALASKA / PERIMETER REPORT"),
                "west_ford_needles": ("480M", "COPPER NEEDLES", ("RADIO LIMIT", "ORBITAL LINK"), ["CONCEPT", "LAUNCH", "ORBIT", "RESULT"], "PROJECT WEST FORD / 1963"),
                "principia_1_plus_1": ("300+", "PAGES TO PROVE 1 + 1", ("DEFINITIONS", "THEOREM"), ["SYMBOLS", "SETS", "LOGIC", "PROOF"], "PRINCIPIA / VOLUME I"),
                "christmas_catalog_1975": ("247–263", "WISH BOOK PAGES", ("BROWSE", "CIRCLE"), ["OPEN BOOK", "FIND TOY", "MARK PAGE", "CHRISTMAS"], "1975 / HOLIDAY CATALOG"),
            }
            metric, headline, compare, events, evidence = stories[topic]
            if scene == 6:  # A bold key number, with editorial scale markers.
                d.text((145, 590), metric, fill=accent, font=_font(FONT_BOLD, 150))
                _label(d, headline, (165, 810), WHITE, 30)
                d.line([(165, 920), (915, 920)], fill=(66, 82, 103), width=4)
                for i in range(7):
                    x=170+i*120
                    d.line([(x,900),(x,940 if i in (0,3,6) else 925)], fill=accent if i<=int(reveal*6) else MUTED, width=3)
                _label(d, "THE DETAIL THAT CHANGED THE STORY", (175, 990), MUTED, 22)
                return
            if scene == 7:  # Before/after contrast.
                for i, label in enumerate(compare):
                    x=125+i*445
                    col= MUTED if i==0 else accent
                    d.rounded_rectangle([x,610,x+385,900],radius=24,fill=BG,outline=col,width=4)
                    _label(d, "BEFORE" if i==0 else "AFTER", (x+32,650), col, 25)
                    d.text((x+28,735),label,font=_font(FONT_BOLD,30),fill=WHITE)
                d.line([(510,755),(570,755)],fill=accent,width=7)
                d.polygon([(570,755),(545,738),(545,772)],fill=accent)
                _label(d, "ONE TURNING POINT", (330, 1000), WHITE, 30)
                return
            if scene == 8:  # Four-step timeline.
                d.line([(150,770),(930,770)],fill=(63,80,101),width=7)
                for i,event in enumerate(events):
                    x=165+i*245
                    col=accent if i<=int(reveal*3) else MUTED
                    d.ellipse([x-16,754,x+16,786],fill=col)
                    d.line([(x,770),(x,680 if i%2==0 else 865)],fill=col,width=3)
                    _label(d,event,(x-58,635 if i%2==0 else 880),col,17)
                _label(d, "FOUR BEATS / ONE STORY", (320, 1000), WHITE, 28)
                return
            # Archival evidence card, designed like a catalogued document rather than a sketch.
            d.rounded_rectangle([165,500,915,1010],radius=20,fill=(225,221,207),outline=(148,144,130),width=3)
            _label(d,"CONTEXT CARD",(215,550),(68,79,82),24)
            d.text((215,640),evidence,font=_font(FONT_BOLD,37),fill=(25,38,48))
            for i in range(4):
                y=745+i*48
                d.line([(220,y),(840-(i%2)*90,y)],fill=(126,132,129),width=3)
            d.rounded_rectangle([675,895,850,960],radius=12,outline=(175,48,44),width=4)
            _label(d,"CONTEXT",(695,915),(175,48,44),19)
            return
        # A second, distinct visual treatment for each story: process map, timeline,
        # scale comparison, proof tree, and catalog index. These complement scenes 1-5.
        if topic == "apollo_12_lightning":
            cards = [("12:33", "LIGHTNING"), ("SCE", "OFFLINE"), ("AUX", "SELECTED"), ("GUIDANCE", "RESTORED")]
            for i, (top, bottom) in enumerate(cards):
                x = 95 + i * 230
                active = i <= int(reveal * 3)
                color = accent if active else MUTED
                d.rounded_rectangle([x, 610, x + 195, 830], radius=20, fill=BG, outline=color, width=4)
                d.text((x + 18, 660), top, fill=WHITE, font=_font(FONT_BOLD, 32))
                _label(d, bottom, (x + 18, 735), color, 19)
                if i < 3: d.line([(x + 195, 720), (x + 226, 720)], fill=color, width=5)
            _label(d, "RECOVERY SEQUENCE", (250, 940), WHITE, 30)
        elif topic == "bear_ww3_1962":
            _label(d, "OCTOBER 25 / 1962", (190, 465), WHITE, 34)
            d.line([(170, 760), (910, 760)], fill=(65, 84, 106), width=8)
            events = [("PERIMETER", 220), ("RADAR", 440), ("FIGHTERS", 660), ("IDENTIFIED", 880)]
            for i, (label, x) in enumerate(events):
                color = (255, 105, 105) if i < 2 else accent
                y = 760 - (115 if i % 2 == 0 else -115)
                d.ellipse([x-17, 743, x+17, 777], fill=color)
                d.line([(x, 760), (x, y)], fill=color, width=3)
                _label(d, label, (x-85, y-45 if y < 760 else y+22), color, 17)
            _label(d, "A FALSE ALARM NEAR THE NUCLEAR EDGE", (130, 1000), WHITE, 23)
        elif topic == "west_ford_needles":
            _label(d, "A NEEDLE, MAGNIFIED", (260, 440), WHITE, 34)
            d.rounded_rectangle([190, 620, 880, 720], radius=50, fill=(176, 105, 52), outline=(255, 192, 112), width=3)
            d.polygon([(190, 620), (110, 670), (190, 720)], fill=(220, 151, 81))
            for x in range(300, 850, 95): d.line([(x, 635), (x+35, 705)], fill=(255, 219, 165), width=3)
            d.line([(220, 850), (860, 850)], fill=accent, width=4)
            d.polygon([(220, 850), (245, 838), (245, 862)], fill=accent)
            d.polygon([(860, 850), (835, 838), (835, 862)], fill=accent)
            _label(d, "480 MILLION / ORBITAL EXPERIMENT", (155, 960), WHITE, 25)
        elif topic == "principia_1_plus_1":
            _label(d, "A PROOF BUILT IN LAYERS", (210, 450), WHITE, 32)
            nodes=[(540,600,"1"),(330,790,"SET"),(750,790,"NUMBER"),(540,990,"2")]
            for i,(x,y,text) in enumerate(nodes):
                d.rounded_rectangle([x-100,y-55,x+100,y+55],radius=18,fill=BG,outline=accent if i<=int(reveal*3) else MUTED,width=4)
                d.text((x-42,y-32),text,font=_font(FONT_BOLD,38),fill=WHITE)
            for a,b in [((500,655),(380,735)),((580,655),(700,735)),((380,845),(500,935)),((700,845),(580,935))]:
                d.line([a,b],fill=accent,width=5)
            _label(d, "DEFINITIONS  →  THEOREM", (245, 1065), MUTED, 23)
        else:
            _label(d, "THE WISH BOOK INDEX", (240, 450), WHITE, 34)
            d.rounded_rectangle([180, 570, 900, 960], radius=18, fill=(233, 224, 202), outline=(176, 148, 109), width=4)
            for i in range(5):
                y=635+i*58
                d.line([(230,y),(820,y)],fill=(171,158,133),width=2)
                d.text((245,y-31),f"PAGE {247+i*4}",font=_font(FONT_MONO,25),fill=(50,59,67))
                d.rounded_rectangle([650,y-25,800,y+22],radius=10,outline=(190,55,48) if i==3 else (130,130,122),width=4)
            _label(d, "CLUES LED TO PAGES 247–263", (195, 1020), accent, 27)
        return

    if topic == "apollo_12_lightning":
        mode = scene % 5
        if mode == 0:  # Launch + electrical strike
            cx = 540
            d.ellipse([150, 390, 930, 1030], outline=(38, 55, 76), width=3)
            d.polygon([(cx, 420), (cx-42, 520), (cx+42, 520)], fill=WHITE)
            d.rounded_rectangle([cx-42, 520, cx+42, 880], radius=12, fill=(210, 220, 232))
            d.polygon([(cx-42, 810), (cx-120, 960), (cx-42, 920)], fill=(172, 190, 208))
            d.polygon([(cx+42, 810), (cx+120, 960), (cx+42, 920)], fill=(172, 190, 208))
            d.polygon([(cx-26, 880), (cx+26, 880), (cx, 990+int(pulse*35))], fill=(255, 174, 66))
            bolt = [(230, 440), (385, 590), (325, 600), (480, 740)]
            d.line(bolt[:int(1 + reveal*3)], fill=accent, width=18, joint="curve")
            _label(d, "LIGHTNING / T+00", (120, 990), accent)
        elif mode == 1:  # SCE switch transition
            d.rounded_rectangle([220, 480, 860, 930], radius=28, fill=(32, 43, 57), outline=(105, 125, 148), width=4)
            _label(d, "SIGNAL CONDITIONING", (300, 520), WHITE, 30)
            _label(d, "POWER MODE", (380, 610), MUTED)
            for x, label in ((370, "NORMAL"), (710, "AUX")):
                d.ellipse([x-74, 700, x+74, 848], fill=BG, outline=accent if label == "AUX" else MUTED, width=5)
                _label(d, label, (x-65, 872), accent if label == "AUX" else MUTED, 24)
            sx = int(370 + 340 * reveal)
            d.line([(370, 774), (sx, 774)], fill=accent, width=10)
            d.ellipse([sx-25, 749, sx+25, 799], fill=WHITE, outline=accent, width=4)
            _label(d, "SCE  →  AUX", (380, 990), accent, 34)
        elif mode == 2:  # Telemetry returns
            _label(d, "TELEMETRY", (130, 390), MUTED)
            d.line([(120, 760), (960, 760)], fill=(53, 73, 96), width=3)
            pts=[]
            for x in range(130, 950, 5):
                u=(x-130)/820
                env=min(1.0, max(0.12, (u*5)))
                y=760+int(math.sin(u*42+t*4)*95*env)
                pts.append((x,y))
            n=max(2, int(len(pts)*reveal))
            d.line(pts[:n], fill=accent, width=8)
            _label(d, "SIGNALS RESTORED", (130, 920), WHITE, 34)
        elif mode == 3:  # Failure chain
            labels=["LIGHTNING", "SCE OFFLINE", "AUX", "CONTROL BACK"]
            for i, label in enumerate(labels):
                x=105+i*230
                x2=x+180
                color=accent if i <= int(reveal*3) else MUTED
                d.rounded_rectangle([x, 650, x2, 820], radius=18, fill=BG, outline=color, width=4)
                _label(d, label, (x+12, 710), color, 19)
                if i < 3:
                    d.line([(x2,735),(x2+40,735)], fill=color, width=5)
            _label(d, "A SWITCH SAVED THE MISSION", (145, 930), WHITE, 29)
        else:  # Signal path
            points=[(190,850),(420,850),(520,700),(720,700),(850,570)]
            n=max(2,int(len(points)*reveal)+1)
            d.line(points[:n], fill=accent, width=12, joint="curve")
            for x,y in points[:n]: d.ellipse([x-13,y-13,x+13,y+13], fill=WHITE)
            _label(d, "POWER  →  SIGNAL  →  GUIDANCE", (145, 980), WHITE, 25)
    elif topic == "bear_ww3_1962":
        mode=scene%5
        if mode in (0,1):
            cx,cy=540,735
            for r in (120,240,360): d.ellipse([cx-r,cy-r,cx+r,cy+r], outline=(35,91,73), width=3)
            d.line([(cx-390,cy),(cx+390,cy)], fill=(35,91,73), width=2)
            d.line([(cx,cy-390),(cx,cy+390)], fill=(35,91,73), width=2)
            ang=(t*360+scene*24)%360
            end=(cx+int(360*math.cos(math.radians(ang))),cy+int(360*math.sin(math.radians(ang))))
            d.line([(cx,cy),end], fill=(54,211,137), width=8)
            bx,by=690,580
            d.ellipse([bx-18,by-18,bx+18,by+18], fill=(255,87,87), outline=WHITE, width=3)
            d.ellipse([bx-35,by-35,bx+35,by+35], outline=(255,87,87), width=2)
            _label(d, "RADAR CONTACT", (140, 990), (255,105,105), 32)
        elif mode == 2:
            # Clean schematic of the Alaskan perimeter and unexpected approach.
            d.polygon([(180,560),(390,470),(580,530),(760,475),(920,570),(850,850),(640,930),(450,860),(250,920)], fill=(28,53,68), outline=(93,127,151))
            d.line([(790,520),(640,660),(510,700),(380,830)], fill=(255,105,105), width=10)
            for x,y in [(790,520),(640,660),(510,700),(380,830)]: d.ellipse([x-12,y-12,x+12,y+12],fill=WHITE)
            _label(d,"ALASKA / ALERT ROUTE",(130,990),accent,30)
        elif mode == 3:
            d.polygon([(220,770),(710,610),(650,760),(710,910)], fill=(46,77,101), outline=accent)
            d.line([(170,770),(790,770)], fill=accent, width=5)
            d.ellipse([790,730,870,810], outline=(255,105,105), width=5)
            _label(d,"F-106 SCRAMBLE",(210,960),WHITE,34)
        else:
            labels=["BEAR", "RADAR", "ALERT", "STAND DOWN"]
            for i,label in enumerate(labels):
                x=105+i*230; color=(255,105,105) if i==2 and pulse>.35 else accent
                d.rounded_rectangle([x,650,x+180,820],radius=18,fill=BG,outline=color,width=4)
                _label(d,label,(x+14,710),color,22)
                if i<3: d.line([(x+180,735),(x+225,735)],fill=MUTED,width=4)
    elif topic == "west_ford_needles":
        mode=scene%5
        cx,cy=540,720
        d.ellipse([cx-210,cy-210,cx+210,cy+210], fill=(29,78,138), outline=(86,177,230), width=5)
        d.arc([cx-165,cy-100,cx+165,cy+95],190,350,fill=(206,230,242),width=6)
        if mode in (0,1,2):
            rx=350
            d.ellipse([cx-rx,cy-125,cx+rx,cy+125],outline=(202,129,61),width=8)
            for i in range(46):
                a=math.tau*i/46+t*0.12
                x=cx+int(rx*math.cos(a)); y=cy+int(125*math.sin(a))
                d.ellipse([x-4,y-4,x+4,y+4],fill=(255,190,108))
            if mode==1:
                for r in (255,310,365): d.arc([cx-r,cy-r,cx+r,cy+r],210,330,fill=accent,width=4)
            _label(d,"PROJECT WEST FORD",(250,990),accent,30)
        elif mode==3:
            _label(d,"480,000,000",(155,590),WHITE,72)
            _label(d,"COPPER DIPOLE NEEDLES",(195,710),accent,29)
            d.rectangle([180,820,900,852], fill=(196,117,54))
            for x in range(200,900,85): d.line([(x,800),(x+35,870)],fill=(255,197,119),width=4)
        else:
            for k in range(4):
                r=90+k*65+int((t*90)%65)
                d.arc([cx-r,cy-r,cx+r,cy+r],195,345,fill=accent,width=4)
            _label(d,"RADIO LINK AROUND EARTH",(150,990),WHITE,28)
    elif topic == "principia_1_plus_1":
        mode=scene%5
        if mode in (0,1):
            for i in range(7):
                y=850-i*28-int(reveal*30 if i==6 else 0)
                d.rounded_rectangle([250+i*3,y,830+i*3,y+24],radius=5,fill=(219,213,197),outline=(131,124,109),width=2)
            _label(d,"PRINCIPIA MATHEMATICA",(270,470),WHITE,31)
            _label(d,"VOLUME I  •  1910",(340,970),accent)
        elif mode in (2,3):
            stages=[("1",190),("+",390),("1",560),("=",740),("2",880)]
            n=max(1,int(reveal*len(stages)))
            for i,(txt,x) in enumerate(stages[:n]):
                col=accent if i==len(stages)-1 else WHITE
                d.text((x,640),txt,font=_font(FONT_BOLD,140),fill=col)
            _label(d,"DEFINED THROUGH FORMAL LOGIC",(155,900),MUTED,25)
        else:
            d.rounded_rectangle([180,520,900,930],radius=20,fill=(226,220,202),outline=(150,141,121),width=3)
            _label(d,"*54.43",(240,580),(65,72,80),38)
            for i in range(5):
                y=690+i*42
                d.line([(245,y),(800-int(i*23),y)],fill=(98,103,107),width=4)
            d.rounded_rectangle([630,825,840,910],radius=14,fill=BG,outline=accent,width=3)
            d.text((655,830),"1 + 1 = 2",font=_font(FONT_BOLD,34),fill=accent)
            _label(d,"THEOREM / PAGE 379",(260,990),WHITE,26)
    else:  # christmas_catalog_1975
        mode=scene%5
        if mode in (0,1):
            y=455+int(pulse*12)
            d.rounded_rectangle([125,y,955,970],radius=18,fill=(234,225,202),outline=(181,155,112),width=4)
            d.line([(540,y),(540,970)],fill=(183,163,127),width=4)
            _label(d,"1975 WISH BOOK",(170,500),(151,35,33),35)
            for x,yy,txt in [(180,650,"SPACE"),(365,790,"BIKE"),(615,650,"TRAIN"),(770,790,"WALKIE")]:
                d.rounded_rectangle([x,yy,x+145,yy+110],radius=12,fill=(208,218,225),outline=(93,111,126),width=3)
                _label(d,txt,(x+16,yy+42),(39,54,68),20)
                if (scene==0 and x<500) or (scene==1 and x>=500):
                    d.ellipse([x-14,yy-14,x+160,yy+124],outline=(195,49,42),width=7)
            _label(d,"THE CIRCLE WAS THE WISHLIST",(155,1010),WHITE,26)
        elif mode==2:
            d.text((145,560),"247",font=_font(FONT_BOLD,210),fill=WHITE)
            d.text((575,560),"263",font=_font(FONT_BOLD,210),fill=accent)
            d.line([(470,700),(600,700)],fill=MUTED,width=8)
            _label(d,"PAGES FULL OF POSSIBILITIES",(190,900),WHITE,29)
        elif mode==3:
            for i in range(6):
                x=180+i*120
                d.rounded_rectangle([x,620,x+85,875],radius=10,fill=(224,216,196),outline=accent if i==3 else (128,136,143),width=3)
                d.line([(x+16,680),(x+69,680)],fill=(130,133,132),width=3)
                d.line([(x+16,720),(x+60,720)],fill=(130,133,132),width=3)
            _label(d,"FIND IT. CIRCLE IT. HOPE.",(180,950),accent,30)
        else:
            _label(d,"BEFORE SEARCH BARS",(200,620),MUTED,30)
            d.rounded_rectangle([165,700,915,850],radius=20,fill=(234,225,202),outline=(181,155,112),width=4)
            d.text((205,725),"ASK FOR PAGES 247–263",font=_font(FONT_BOLD,42),fill=(51,58,63))
            _label(d,"A CHRISTMAS RITUAL",(270,940),accent,31)


def render_story_motion_clip(topic_id: str, scene_index: int, out_mp4: Path,
                             dur_sec: float = 5.0,
                             accent: Tuple[int, int, int] = (56, 189, 248)) -> Path:
    """Render a polished geometric explainer clip directly via stdin rawvideo pipe + QSV hardware H.264."""
    from short_video_pipeline.ffmpeg_contract import ffmpeg_contract

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fps = 30
    count = max(30, round(dur_sec * fps))

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        *ffmpeg_contract.build_vcodec_args(8500),
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    font_hdr = _font(FONT_MONO, 24)
    font_seq = _font(FONT_MONO, 25)
    for frame in range(count):
        t = frame / max(1, count - 1)
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        for x in (58, 1022):
            d.line([(x, 250), (x, 280)], fill=(54, 70, 90), width=2)
        _draw_scene(im, topic_id, scene_index, t, accent)
        d.text((70, 183), "FIELD NOTES  /  VISUAL EXPLAINER", fill=MUTED, font=font_hdr)
        d.text((70, 1190), f"SEQUENCE  {scene_index + 1:02d}", fill=accent, font=font_seq)
        d.rounded_rectangle([70, 1242, 1010, 1250], radius=4, fill=(38, 53, 72))
        d.rounded_rectangle([70, 1242, 70 + int(940 * t), 1250], radius=4, fill=accent)
        proc.stdin.write(im.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg motion pipe failed with exit code {rc}")
    return out_mp4
