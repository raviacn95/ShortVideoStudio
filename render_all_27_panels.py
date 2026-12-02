from pathlib import Path
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")

def wrap_html(body_svg_script: str, bg_gradient: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body {{ margin:0; width:1080px; height:1920px; background: {bg_gradient}; overflow:hidden; }}
  svg {{ width:1080px; height:1920px; }}
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920"></svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);
  {body_svg_script}
</script>
</body>
</html>"""

# ==================== VIDEO 1: AIRPLANE WINGS ====================
v1_bg = "radial-gradient(circle at 50% 40%, #0F2A4A 0%, #081729 65%, #040B14 100%)"

w01 = """
  // Clouds
  for(let i=0; i<6; i++) {
    let y = 300 + i*180;
    svg.appendChild(rc.ellipse(150 + (i*160)%800, y, 320, 100, { fill: "rgba(255,255,255,0.08)", fillStyle: "solid", stroke: "none" }));
  }
  // Giant Swept Wing
  svg.appendChild(rc.polygon([[150, 600], [920, 750], [950, 790], [200, 1100], [100, 1050]], { fill: "#1E3E62", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6, roughness: 1.2 }));
  // Glowing Internal Fuel Core (Cutaway)
  svg.appendChild(rc.polygon([[240, 720], [860, 830], [880, 850], [260, 1020]], { fill: "#F59E0B", fillStyle: "hachure", hachureGap: 10, stroke: "#FDE68A", strokeWidth: 4 }));
  // Jet Engine Pod hanging below
  svg.appendChild(rc.rectangle(380, 1000, 180, 260, { fill: "#0B192C", fillStyle: "solid", stroke: "#94A3B8", strokeWidth: 5 }));
  svg.appendChild(rc.circle(470, 1130, 130, { fill: "#0284C7", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 4 }));
"""

w02 = """
  // Wing Ribs and Spars (The Wing IS the Tank)
  svg.appendChild(rc.polygon([[120, 500], [960, 680], [930, 1080], [120, 1180]], { fill: "#0B192C", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 }));
  // Front and Rear Spars
  svg.appendChild(rc.line(160, 550, 930, 720, { stroke: "#F59E0B", strokeWidth: 8 }));
  svg.appendChild(rc.line(140, 1120, 900, 1040, { stroke: "#F59E0B", strokeWidth: 8 }));
  // Sealed Ribs
  for(let i=0; i<8; i++) {
    let x = 200 + i * 90;
    let y1 = 560 + i * 20;
    let y2 = 1110 - i * 10;
    svg.appendChild(rc.line(x, y1, x, y2, { stroke: "#38BDF8", strokeWidth: 5, roughness: 1.2 }));
    svg.appendChild(rc.rectangle(x-35, 750, 70, 140, { fill: "rgba(245, 158, 11, 0.25)", fillStyle: "solid", stroke: "#F59E0B", strokeWidth: 3 }));
  }
"""

w03 = """
  // Wing Relief Vector Diagram
  svg.appendChild(rc.line(200, 950, 880, 820, { stroke: "#94A3B8", strokeWidth: 14 }));
  // Upward Lift Arrows (Cyan)
  for(let i=0; i<5; i++) {
    let x = 320 + i * 120;
    let y = 870 - i * 25;
    svg.appendChild(rc.line(x, y, x, y - 260, { stroke: "#00F0FF", strokeWidth: 8 }));
    svg.appendChild(rc.polygon([[x-20, y-240], [x+20, y-240], [x, y-290]], { fill: "#00F0FF", fillStyle: "solid", stroke: "none" }));
  }
  // Downward Fuel Weight Arrows (Red/Gold)
  for(let i=0; i<5; i++) {
    let x = 320 + i * 120;
    let y = 920 - i * 25;
    svg.appendChild(rc.line(x, y, x, y + 260, { stroke: "#EF4444", strokeWidth: 8 }));
    svg.appendChild(rc.polygon([[x-20, y+240], [x+20, y+240], [x, y+290]], { fill: "#EF4444", fillStyle: "solid", stroke: "none" }));
  }
  // Wing Root cancellation node
  svg.appendChild(rc.circle(200, 950, 70, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 6 }));
"""

w04 = """
  // Center of Gravity & Trim Tank Flow
  // Aircraft Top Outline
  svg.appendChild(rc.polygon([[540, 280], [580, 500], [980, 920], [880, 1000], [580, 940], [580, 1400], [740, 1560], [540, 1580], [340, 1560], [500, 1400], [500, 940], [200, 1000], [100, 920], [500, 500]], { fill: "#1E293B", fillStyle: "solid", stroke: "#64748B", strokeWidth: 5 }));
  // Center of Gravity Mark (Yellow/Black quadrant circle)
  svg.appendChild(rc.circle(540, 880, 90, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 5 }));
  // Fuel pipe flow to tail trim tank
  svg.appendChild(rc.line(540, 930, 540, 1500, { stroke: "#38BDF8", strokeWidth: 10, roughness: 1.2 }));
  svg.appendChild(rc.rectangle(480, 1480, 120, 80, { fill: "#0284C7", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 4 }));
"""

w05 = """
  // Cabin Safety Distance
  // Fuselage silhouette with passenger seats
  svg.appendChild(rc.rectangle(440, 300, 200, 1200, { fill: "#0F172A", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 4 }));
  for(let i=0; i<12; i++) {
    svg.appendChild(rc.circle(500, 420 + i*75, 22, { fill: "#60A5FA", fillStyle: "solid", stroke: "none" }));
    svg.appendChild(rc.circle(580, 420 + i*75, 22, { fill: "#60A5FA", fillStyle: "solid", stroke: "none" }));
  }
  // Massive wing tanks isolated on sides
  svg.appendChild(rc.polygon([[440, 750], [80, 1100], [80, 1180], [440, 1020]], { fill: "#EF4444", fillStyle: "solid", stroke: "#F87171", strokeWidth: 5 }));
  svg.appendChild(rc.polygon([[640, 750], [1000, 1100], [1000, 1180], [640, 1020]], { fill: "#EF4444", fillStyle: "solid", stroke: "#F87171", strokeWidth: 5 }));
"""

w06 = """
  // Multi-Tank Drain Order (Center burns first, wings stay full)
  // Center Tank (Empty - Gray dotted)
  svg.appendChild(rc.rectangle(440, 700, 200, 240, { fill: "rgba(100,116,139,0.2)", fillStyle: "solid", stroke: "#64748B", strokeWidth: 4, roughness: 1.5 }));
  // Left Wing Tank (FULL - Bright Gold)
  svg.appendChild(rc.polygon([[440, 700], [120, 920], [140, 1020], [440, 940]], { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 5 }));
  // Right Wing Tank (FULL - Bright Gold)
  svg.appendChild(rc.polygon([[640, 700], [960, 920], [940, 1020], [640, 940]], { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 5 }));
"""

w07 = """
  // Fuel = Coolant / Heat Exchanger
  svg.appendChild(rc.rectangle(260, 520, 560, 560, { fill: "#0B192C", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 }));
  // Cold fuel flow (Blue coil)
  svg.appendChild(rc.curve([[290, 600], [540, 650], [790, 600], [540, 720], [290, 800], [540, 850], [790, 900]], { stroke: "#00F0FF", strokeWidth: 12, roughness: 1.2 }));
  // Hot engine oil (Red coil counter-flow)
  svg.appendChild(rc.curve([[790, 700], [540, 750], [290, 700], [540, 820], [790, 800]], { stroke: "#EF4444", strokeWidth: 10, roughness: 1.5 }));
"""

w08 = """
  // -47°C Fuel Freeze Watch (Thermometer & Ice Crystals)
  // Thermometer glass tube
  svg.appendChild(rc.rectangle(490, 420, 100, 650, { fill: "#1E293B", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 5 }));
  // Cold mercury / alcohol level
  svg.appendChild(rc.rectangle(510, 750, 60, 320, { fill: "#0284C7", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.circle(540, 1100, 120, { fill: "#0284C7", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 }));
  // Ice snowflake crystals
  for(let i=0; i<6; i++) {
    let ang = i * Math.PI / 3;
    svg.appendChild(rc.line(540, 1100, 540 + Math.cos(ang)*110, 1100 + Math.sin(ang)*110, { stroke: "#E0F2FE", strokeWidth: 4 }));
  }
"""

w09 = """
  // Aviation Brand End Card
  svg.appendChild(rc.circle(540, 680, 220, { fill: "#1E3E62", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 8 }));
  svg.appendChild(rc.polygon([[540, 540], [570, 660], [680, 700], [570, 720], [540, 820], [510, 720], [400, 700], [510, 660]], { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 5 }));
  svg.appendChild(rc.rectangle(340, 1000, 400, 100, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 4 }));
"""

# ==================== VIDEO 2: AIRPLANE WINDOWS ====================
v2_bg = "radial-gradient(circle at 50% 45%, #0B2433 0%, #061520 65%, #02090F 100%)"

win01 = """
  // Airplane Oval Window with Glowing Bleed Hole
  svg.appendChild(rc.ellipse(540, 700, 580, 820, { fill: "#132D3E", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 8 }));
  svg.appendChild(rc.ellipse(540, 700, 460, 700, { fill: "#0A1D2A", fillStyle: "solid", stroke: "#22D3EE", strokeWidth: 5 }));
  // The Tiny Hole in bottom quadrant
  svg.appendChild(rc.circle(540, 950, 18, { fill: "#000000", fillStyle: "solid", stroke: "#F59E0B", strokeWidth: 5 }));
  // Glowing focus circle
  svg.appendChild(rc.circle(540, 950, 80, { stroke: "#F59E0B", strokeWidth: 4, roughness: 1.5 }));
  svg.appendChild(rc.line(540, 950, 750, 1060, { stroke: "#FDE68A", strokeWidth: 4 }));
"""

win02 = """
  // Exploded 3D View of 3 Panes
  // Outer Pane (Thick Structural Acrylic)
  svg.appendChild(rc.polygon([[220, 500], [420, 420], [420, 1050], [220, 1130]], { fill: "#0284C7", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 }));
  // Middle Pane (With Hole)
  svg.appendChild(rc.polygon([[470, 500], [670, 420], [670, 1050], [470, 1130]], { fill: "#0F766E", fillStyle: "solid", stroke: "#2DD4BF", strokeWidth: 5 }));
  svg.appendChild(rc.circle(570, 880, 14, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 3 }));
  // Inner Scratch Pane (Thin Plastic)
  svg.appendChild(rc.polygon([[720, 500], [920, 420], [920, 1050], [720, 1130]], { fill: "#334155", fillStyle: "solid", stroke: "#94A3B8", strokeWidth: 4 }));
"""

win03 = """
  // 8 PSI Cabin Pressure Outward Arrows
  svg.appendChild(rc.rectangle(200, 450, 680, 700, { fill: "#0A1924", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 }));
  // High pressure arrows bursting outward
  for(let i=0; i<6; i++) {
    let y = 550 + i * 90;
    svg.appendChild(rc.line(300, y, 760, y, { stroke: "#EF4444", strokeWidth: 8 }));
    svg.appendChild(rc.polygon([[740, y-18], [740, y+18], [780, y]], { fill: "#EF4444", fillStyle: "solid", stroke: "none" }));
  }
"""

win04 = """
  // Hole transferring pressure to Outer Pane
  svg.appendChild(rc.rectangle(240, 480, 140, 660, { fill: "#0284C7", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 })); // Outer
  svg.appendChild(rc.rectangle(540, 480, 100, 660, { fill: "#0F766E", fillStyle: "solid", stroke: "#2DD4BF", strokeWidth: 5 })); // Middle
  // Air flowing through the middle hole
  svg.appendChild(rc.circle(590, 810, 20, { fill: "#F59E0B", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.curve([[680, 810], [590, 810], [400, 780], [380, 720]], { stroke: "#38BDF8", strokeWidth: 6, roughness: 1.2 }));
"""

win05 = """
  // Fail-Safe Redundancy (Outer cracked, middle holds)
  // Outer Pane with jagged lightning crack
  svg.appendChild(rc.rectangle(260, 480, 140, 660, { fill: "#0C4A6E", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 5 }));
  svg.appendChild(rc.line(330, 480, 310, 620, { stroke: "#EF4444", strokeWidth: 6 }));
  svg.appendChild(rc.line(310, 620, 350, 780, { stroke: "#EF4444", strokeWidth: 6 }));
  svg.appendChild(rc.line(350, 780, 320, 1140, { stroke: "#EF4444", strokeWidth: 6 }));
  // Middle Pane holding solid green
  svg.appendChild(rc.rectangle(560, 480, 140, 660, { fill: "#10B981", fillStyle: "solid", stroke: "#34D399", strokeWidth: 7 }));
"""

win06 = """
  // Inner Scratch Guard Pane
  svg.appendChild(rc.ellipse(540, 720, 520, 720, { fill: "#1E293B", fillStyle: "solid", stroke: "#94A3B8", strokeWidth: 5 }));
  // Stylized Finger / Hand touching surface
  svg.appendChild(rc.polygon([[460, 820], [540, 680], [580, 700], [520, 860], [560, 940]], { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 4 }));
  // Scratch marks on plastic
  svg.appendChild(rc.line(380, 620, 460, 660, { stroke: "rgba(255,255,255,0.4)", strokeWidth: 3 }));
  svg.appendChild(rc.line(420, 610, 470, 630, { stroke: "rgba(255,255,255,0.4)", strokeWidth: 2 }));
"""

win07 = """
  // Frost Dot & Moisture Bleed
  svg.appendChild(rc.ellipse(540, 740, 480, 640, { fill: "#071B28", fillStyle: "solid", stroke: "#22D3EE", strokeWidth: 5 }));
  // Breather hole
  svg.appendChild(rc.circle(540, 900, 18, { fill: "#000000", fillStyle: "solid", stroke: "#F59E0B", strokeWidth: 4 }));
  // Frosty ring of ice crystals around hole
  for(let i=0; i<12; i++) {
    let ang = i * Math.PI / 6;
    let r = 50 + (i%3)*15;
    svg.appendChild(rc.circle(540 + Math.cos(ang)*r, 900 + Math.sin(ang)*r, 10, { fill: "#E0F2FE", fillStyle: "solid", stroke: "none" }));
  }
"""

win08 = """
  // Comet Square Window (Cracked) vs Modern Oval
  // Left: Square Comet window with red stress lines
  svg.appendChild(rc.rectangle(120, 540, 360, 400, { fill: "#1E1E24", fillStyle: "solid", stroke: "#EF4444", strokeWidth: 6 }));
  // Stress lines at 90 deg corner
  svg.appendChild(rc.line(120, 540, 200, 620, { stroke: "#DC2626", strokeWidth: 7 }));
  svg.appendChild(rc.line(480, 540, 400, 620, { stroke: "#DC2626", strokeWidth: 7 }));
  // Right: Modern Smooth Oval
  svg.appendChild(rc.ellipse(780, 740, 340, 460, { fill: "#0E2A3B", fillStyle: "solid", stroke: "#10B981", strokeWidth: 6 }));
"""

win09 = """
  // Window End Card
  svg.appendChild(rc.ellipse(540, 680, 440, 580, { fill: "#0B2433", fillStyle: "solid", stroke: "#22D3EE", strokeWidth: 8 }));
  svg.appendChild(rc.circle(540, 840, 20, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 4 }));
  svg.appendChild(rc.rectangle(340, 1040, 400, 100, { fill: "#22D3EE", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 4 }));
"""

# ==================== VIDEO 3: BIRDS & ELECTRICITY ====================
v3_bg = "radial-gradient(circle at 50% 45%, #241A0B 0%, #150F07 65%, #080502 100%)"

b01 = """
  // Bird on High-Voltage Power Line
  // Two parallel transmission lines
  svg.appendChild(rc.line(80, 720, 1000, 720, { stroke: "#94A3B8", strokeWidth: 10 }));
  svg.appendChild(rc.line(80, 1100, 1000, 1100, { stroke: "#94A3B8", strokeWidth: 10 }));
  // Bird body perched on upper wire
  svg.appendChild(rc.ellipse(540, 630, 140, 90, { fill: "#D97706", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 4 }));
  svg.appendChild(rc.circle(620, 600, 40, { fill: "#B45309", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 4 }));
  svg.appendChild(rc.polygon([[640, 600], [670, 605], [640, 615]], { fill: "#FBBF24", fillStyle: "solid", stroke: "none" }));
  // Electric sparks around the wire
  for(let i=0; i<8; i++) {
    let x = 200 + i * 90;
    svg.appendChild(rc.circle(x, 720, 8, { fill: "#FACC15", fillStyle: "solid", stroke: "none" }));
  }
"""

b02 = """
  // Water Slope Analogy (Voltage Differential)
  // Steeper slope with flowing water
  svg.appendChild(rc.polygon([[200, 500], [880, 800], [880, 880], [200, 580]], { fill: "#0284C7", fillStyle: "solid", stroke: "#38BDF8", strokeWidth: 6 }));
  // Flat water (No flow)
  svg.appendChild(rc.polygon([[200, 1050], [880, 1050], [880, 1130], [200, 1130]], { fill: "rgba(100,116,139,0.3)", fillStyle: "solid", stroke: "#94A3B8", strokeWidth: 5 }));
  svg.appendChild(rc.line(540, 1020, 540, 1160, { stroke: "#EF4444", strokeWidth: 6 }));
"""

b03 = """
  // Both Feet at 100,000V
  svg.appendChild(rc.line(150, 780, 930, 780, { stroke: "#F59E0B", strokeWidth: 12 }));
  // Left foot
  svg.appendChild(rc.line(450, 640, 450, 780, { stroke: "#D97706", strokeWidth: 8 }));
  svg.appendChild(rc.circle(450, 780, 26, { fill: "#FACC15", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 4 }));
  // Right foot
  svg.appendChild(rc.line(630, 640, 630, 780, { stroke: "#D97706", strokeWidth: 8 }));
  svg.appendChild(rc.circle(630, 780, 26, { fill: "#FACC15", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 4 }));
  // 0V difference meter in center
  svg.appendChild(rc.rectangle(480, 680, 120, 70, { fill: "#1E293B", fillStyle: "solid", stroke: "#10B981", strokeWidth: 4 }));
"""

b04 = """
  // Path of Least Resistance (Current stays in metal wire)
  svg.appendChild(rc.line(100, 750, 980, 750, { stroke: "#10B981", strokeWidth: 16 }));
  // Bypassed bird loop (High resistance red)
  svg.appendChild(rc.curve([[420, 750], [420, 560], [540, 520], [660, 560], [660, 750]], { stroke: "#EF4444", strokeWidth: 6, roughness: 1.8 }));
  // Massive green current arrows rushing through the wire
  for(let i=0; i<4; i++) {
    let x = 320 + i*130;
    svg.appendChild(rc.polygon([[x, 735], [x+40, 750], [x, 765]], { fill: "#A7F3D0", fillStyle: "solid", stroke: "none" }));
  }
"""

b05 = """
  // No Ground Path (Floating bird high up)
  svg.appendChild(rc.line(100, 480, 980, 480, { stroke: "#FACC15", strokeWidth: 10 }));
  svg.appendChild(rc.circle(540, 420, 60, { fill: "#D97706", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 4 }));
  // Huge air gap insulator
  for(let i=0; i<5; i++) {
    svg.appendChild(rc.line(540, 550 + i*90, 540, 600 + i*90, { stroke: "rgba(255,255,255,0.2)", strokeWidth: 4 }));
  }
  // Ground Earth far below
  svg.appendChild(rc.rectangle(200, 1150, 680, 120, { fill: "#3E2413", fillStyle: "solid", stroke: "#78350F", strokeWidth: 6 }));
"""

b06 = """
  // Danger: Large Wingspan Bridging 2 Wires!
  svg.appendChild(rc.line(80, 500, 1000, 500, { stroke: "#EF4444", strokeWidth: 10 }));
  svg.appendChild(rc.line(80, 880, 1000, 880, { stroke: "#EF4444", strokeWidth: 10 }));
  // Eagle with wide outstretched wings bridging top & bottom
  svg.appendChild(rc.line(300, 500, 540, 680, { stroke: "#F59E0B", strokeWidth: 12, roughness: 1.5 }));
  svg.appendChild(rc.line(780, 880, 540, 680, { stroke: "#F59E0B", strokeWidth: 12, roughness: 1.5 }));
  // Violent Electrical Arc (Short Circuit flash)
  svg.appendChild(rc.circle(540, 680, 140, { fill: "#FEF08A", fillStyle: "solid", stroke: "#EF4444", strokeWidth: 8 }));
"""

b07 = """
  // 1.5 Metre Safe Spacing Diagram
  // Safe spaced power lines
  svg.appendChild(rc.line(260, 400, 260, 1200, { stroke: "#38BDF8", strokeWidth: 10 }));
  svg.appendChild(rc.line(820, 400, 820, 1200, { stroke: "#38BDF8", strokeWidth: 10 }));
  // Double-headed spacing arrow between lines
  svg.appendChild(rc.line(260, 780, 820, 780, { stroke: "#10B981", strokeWidth: 8 }));
  svg.appendChild(rc.polygon([[290, 760], [290, 800], [260, 780]], { fill: "#10B981", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.polygon([[790, 760], [790, 800], [820, 780]], { fill: "#10B981", fillStyle: "solid", stroke: "none" }));
  // Center label box
  svg.appendChild(rc.rectangle(440, 730, 200, 100, { fill: "#064E3B", fillStyle: "solid", stroke: "#34D399", strokeWidth: 4 }));
"""

b08 = """
  // Lineman in Conductive Faraday Suit
  svg.appendChild(rc.line(100, 750, 980, 750, { stroke: "#FACC15", strokeWidth: 10 }));
  // Lineman silhouette glowing silver/gold
  svg.appendChild(rc.circle(540, 560, 50, { fill: "#94A3B8", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 5 }));
  svg.appendChild(rc.rectangle(490, 620, 100, 160, { fill: "#64748B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 5 }));
  // Faraday suit mesh lines
  for(let i=0; i<5; i++) {
    svg.appendChild(rc.line(490, 640 + i*25, 590, 640 + i*25, { stroke: "#FACC15", strokeWidth: 3 }));
  }
"""

b09 = """
  // High Voltage Safety End Card
  svg.appendChild(rc.polygon([[540, 440], [780, 860], [300, 860]], { fill: "#FACC15", fillStyle: "solid", stroke: "#000000", strokeWidth: 8 }));
  // Lightning bolt symbol inside warning triangle
  svg.appendChild(rc.polygon([[550, 520], [490, 670], [540, 670], [510, 790], [590, 640], [540, 640]], { fill: "#000000", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.rectangle(340, 1020, 400, 100, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FFFFFF", strokeWidth: 4 }));
"""

ALL_PANELS = [
    # Video 1: Wings
    ("wing_01_hook.jpg", wrap_html(w01, v1_bg)),
    ("wing_02_hollow.jpg", wrap_html(w02, v1_bg)),
    ("wing_03_relief.jpg", wrap_html(w03, v1_bg)),
    ("wing_04_balance.jpg", wrap_html(w04, v1_bg)),
    ("wing_05_safety.jpg", wrap_html(w05, v1_bg)),
    ("wing_06_drain.jpg", wrap_html(w06, v1_bg)),
    ("wing_07_coolant.jpg", wrap_html(w07, v1_bg)),
    ("wing_08_freeze.jpg", wrap_html(w08, v1_bg)),
    ("wing_09_outro.jpg", wrap_html(w09, v1_bg)),

    # Video 2: Windows
    ("win_01_hook.jpg", wrap_html(win01, v2_bg)),
    ("win_02_panes.jpg", wrap_html(win02, v2_bg)),
    ("win_03_pressure.jpg", wrap_html(win03, v2_bg)),
    ("win_04_hole_load.jpg", wrap_html(win04, v2_bg)),
    ("win_05_failsafe.jpg", wrap_html(win05, v2_bg)),
    ("win_06_scratch.jpg", wrap_html(win06, v2_bg)),
    ("win_07_moisture.jpg", wrap_html(win07, v2_bg)),
    ("win_08_comet.jpg", wrap_html(win08, v2_bg)),
    ("win_09_outro.jpg", wrap_html(win09, v2_bg)),

    # Video 3: Birds
    ("bird_01_hook.jpg", wrap_html(b01, v3_bg)),
    ("bird_02_voltage.jpg", wrap_html(b02, v3_bg)),
    ("bird_03_same_wire.jpg", wrap_html(b03, v3_bg)),
    ("bird_04_resistance.jpg", wrap_html(b04, v3_bg)),
    ("bird_05_ground.jpg", wrap_html(b05, v3_bg)),
    ("bird_06_danger.jpg", wrap_html(b06, v3_bg)),
    ("bird_07_spacing.jpg", wrap_html(b07, v3_bg)),
    ("bird_08_linemen.jpg", wrap_html(b08, v3_bg)),
    ("bird_09_outro.jpg", wrap_html(b09, v3_bg)),
]

def main():
    print(f"\n--- Rendering 27 High-Resolution Editorial Panels with Playwright ---")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        for fname, html in ALL_PANELS:
            out_file = artifact_dir / fname
            page.set_content(html, wait_until="networkidle")
            page.screenshot(path=str(out_file), type="jpeg", quality=95)
            print(f"  ✓ Rendered: {out_file.name}")
        browser.close()
    print("\nAll 27 panels successfully rendered in high resolution!")

if __name__ == "__main__":
    main()
