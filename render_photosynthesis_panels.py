from pathlib import Path
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")

# Panel 1: photo_04_photolysis_b (ATP batteries & NADPH cells charging)
panel_04_b = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: radial-gradient(circle at 50% 45%, #0A2E20 0%, #06160F 60%, #030A07 100%); overflow:hidden; font-family: sans-serif; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920">
  <defs>
    <filter id="glow-gold" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="16" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="glow-cyan" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="16" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
</svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);

  // Background floating energy particles
  for(let i=0; i<60; i++) {
    let x = (i * 127) % 1000 + 40;
    let y = (i * 83) % 1500 + 100;
    let r = (i % 3) * 3 + 4;
    let color = i % 2 === 0 ? "#FBBF24" : "#34D399";
    svg.appendChild(rc.circle(x, y, r, { fill: color, fillStyle: "solid", stroke: "none" }));
  }

  // ATP Battery (Golden)
  // Terminal top
  svg.appendChild(rc.rectangle(300, 480, 100, 40, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 4 }));
  // Main body
  svg.appendChild(rc.rectangle(240, 520, 220, 420, { fill: "#1E3A2F", fillStyle: "solid", stroke: "#F59E0B", strokeWidth: 6, roughness: 1.2 }));
  // Charge levels (3 gold blocks)
  svg.appendChild(rc.rectangle(260, 550, 180, 100, { fill: "#FBBF24", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 3 }));
  svg.appendChild(rc.rectangle(260, 670, 180, 100, { fill: "#FBBF24", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 3 }));
  svg.appendChild(rc.rectangle(260, 790, 180, 110, { fill: "#FBBF24", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 3 }));

  // NADPH Capsule (Turquoise / Cyan)
  // Top terminal
  svg.appendChild(rc.rectangle(680, 480, 100, 40, { fill: "#059669", fillStyle: "solid", stroke: "#6EE7B7", strokeWidth: 4 }));
  // Main body
  svg.appendChild(rc.rectangle(620, 520, 220, 420, { fill: "#133E32", fillStyle: "solid", stroke: "#10B981", strokeWidth: 6, roughness: 1.2 }));
  // Charge levels (3 cyan/green blocks)
  svg.appendChild(rc.rectangle(640, 550, 180, 100, { fill: "#34D399", fillStyle: "solid", stroke: "#A7F3D0", strokeWidth: 3 }));
  svg.appendChild(rc.rectangle(640, 670, 180, 100, { fill: "#34D399", fillStyle: "solid", stroke: "#A7F3D0", strokeWidth: 3 }));
  svg.appendChild(rc.rectangle(640, 790, 180, 110, { fill: "#34D399", fillStyle: "solid", stroke: "#A7F3D0", strokeWidth: 3 }));

  // Sparkling lightning sparks connecting batteries
  svg.appendChild(rc.line(460, 730, 620, 730, { stroke: "#FDE68A", strokeWidth: 8, roughness: 2.5 }));
  svg.appendChild(rc.circle(540, 730, 36, { fill: "#FFFFFF", fillStyle: "solid", stroke: "#FBBF24", strokeWidth: 5 }));
</script>
</body>
</html>"""

# Panel 2: photo_08_c4_kranz_a (Split Screen: C3 wilted vs C4 flourishing)
panel_08_a = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: #0B1612; overflow:hidden; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920">
  <defs>
    <!-- Left Background: Scorching Desert Heat -->
    <linearGradient id="g-left" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3E2413"/>
      <stop offset="60%" stop-color="#24160E"/>
      <stop offset="100%" stop-color="#120A05"/>
    </linearGradient>
    <!-- Right Background: Lush Emerald Flourishing -->
    <linearGradient id="g-right" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0E3D29"/>
      <stop offset="60%" stop-color="#0A281B"/>
      <stop offset="100%" stop-color="#05150E"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="540" height="1920" fill="url(#g-left)"/>
  <rect x="540" y="0" width="540" height="1920" fill="url(#g-right)"/>
</svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);

  // Center divider line
  svg.appendChild(rc.line(540, 150, 540, 1600, { stroke: "#FBBF24", strokeWidth: 5, roughness: 1.2 }));

  // LEFT: Scorching Sun & Wilted C3 Plant
  // Blazing red-orange sun
  svg.appendChild(rc.circle(270, 380, 180, { fill: "#DC2626", fillStyle: "solid", stroke: "#F59E0B", strokeWidth: 6 }));
  for(let i=0; i<8; i++) {
    let ang = i * Math.PI / 4;
    let x1 = 270 + Math.cos(ang) * 110;
    let y1 = 380 + Math.sin(ang) * 110;
    let x2 = 270 + Math.cos(ang) * 160;
    let y2 = 380 + Math.sin(ang) * 160;
    svg.appendChild(rc.line(x1, y1, x2, y2, { stroke: "#F59E0B", strokeWidth: 6, roughness: 1.5 }));
  }
  // Drooping wilted brown-green leaves
  svg.appendChild(rc.curve([[270, 1100], [240, 950], [180, 850], [120, 880], [160, 960], [270, 1100]], { fill: "#78350F", fillStyle: "solid", stroke: "#B45309", strokeWidth: 5 }));
  svg.appendChild(rc.curve([[270, 1100], [300, 980], [360, 900], [420, 940], [360, 1020], [270, 1100]], { fill: "#713F12", fillStyle: "solid", stroke: "#A16207", strokeWidth: 5 }));
  // Stem
  svg.appendChild(rc.line(270, 850, 270, 1300, { stroke: "#78350F", strokeWidth: 8, roughness: 1.8 }));

  // RIGHT: Radiant Sunbeam & Thriving C4 Sugarcane
  // Golden sunbeams streaming from top right
  svg.appendChild(rc.polygon([[850, 200], [600, 1200], [750, 1200]], { fill: "rgba(251, 191, 36, 0.15)", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.polygon([[850, 200], [780, 1200], [920, 1200]], { fill: "rgba(52, 211, 153, 0.18)", fillStyle: "solid", stroke: "none" }));

  // Tall thriving green stalks with lush upright blades
  svg.appendChild(rc.line(780, 500, 780, 1300, { stroke: "#10B981", strokeWidth: 12, roughness: 1.2 }));
  svg.appendChild(rc.line(840, 580, 840, 1300, { stroke: "#059669", strokeWidth: 10, roughness: 1.2 }));
  svg.appendChild(rc.curve([[780, 950], [850, 800], [960, 720], [920, 800], [780, 950]], { fill: "#10B981", fillStyle: "solid", stroke: "#34D399", strokeWidth: 5 }));
  svg.appendChild(rc.curve([[780, 820], [700, 700], [620, 680], [670, 770], [780, 820]], { fill: "#34D399", fillStyle: "solid", stroke: "#6EE7B7", strokeWidth: 5 }));
  svg.appendChild(rc.curve([[780, 700], [840, 580], [930, 520], [880, 620], [780, 700]], { fill: "#10B981", fillStyle: "solid", stroke: "#A7F3D0", strokeWidth: 5 }));
</script>
</body>
</html>"""

# Panel 3: photo_08_c4_kranz_b (Kranz Anatomy Microscopic Cutaway)
panel_08_b = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: radial-gradient(circle at 50% 45%, #0B291D 0%, #061710 65%, #020A07 100%); overflow:hidden; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920"></svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);

  const cx = 540, cy = 720;

  // Outer Mesophyll Cells Ring
  for(let i=0; i<16; i++) {
    let ang = i * (Math.PI * 2 / 16);
    let r_dist = 360;
    let x = cx + Math.cos(ang) * r_dist;
    let y = cy + Math.sin(ang) * r_dist;
    svg.appendChild(rc.circle(x, y, 90, { fill: "#047857", fillStyle: "solid", stroke: "#10B981", strokeWidth: 4, roughness: 1.3 }));
  }

  // WREATH / KRANZ INNER RING (Prominent glowing Bundle Sheath Cells)
  for(let i=0; i<10; i++) {
    let ang = i * (Math.PI * 2 / 10);
    let r_dist = 220;
    let x = cx + Math.cos(ang) * r_dist;
    let y = cy + Math.sin(ang) * r_dist;
    svg.appendChild(rc.circle(x, y, 110, { fill: "#10B981", fillStyle: "solid", stroke: "#6EE7B7", strokeWidth: 6, roughness: 1.1 }));
    // Internal large chloroplasts
    svg.appendChild(rc.circle(x - 15, y - 10, 24, { fill: "#059669", fillStyle: "solid", stroke: "none" }));
    svg.appendChild(rc.circle(x + 15, y + 10, 20, { fill: "#059669", fillStyle: "solid", stroke: "none" }));
  }

  // Central Vascular Bundle (Xylem & Phloem core)
  svg.appendChild(rc.circle(cx, cy, 180, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 6, roughness: 1.2 }));
  svg.appendChild(rc.circle(cx - 35, cy - 30, 48, { fill: "#D97706", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 3 }));
  svg.appendChild(rc.circle(cx + 35, cy - 30, 48, { fill: "#D97706", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 3 }));
  svg.appendChild(rc.circle(cx, cy + 40, 60, { fill: "#B45309", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 3 }));

  // Glowing halo circle accentuating the "Wreath"
  svg.appendChild(rc.circle(cx, cy, 580, { stroke: "rgba(110, 231, 183, 0.45)", strokeWidth: 4, roughness: 1.5 }));
</script>
</body>
</html>"""

# Panel 4: photo_09_outro_a (Glowing Chloroplast Emblem + Save Bookmark Ribbon)
panel_09_a = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: radial-gradient(circle at 50% 45%, #0F3324 0%, #081D14 60%, #030C08 100%); overflow:hidden; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920"></svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);

  // Sparkling background motes
  for(let i=0; i<45; i++) {
    let x = (i * 153) % 980 + 50;
    let y = (i * 97) % 1500 + 100;
    let r = (i % 4) * 2 + 3;
    svg.appendChild(rc.circle(x, y, r, { fill: "#6EE7B7", fillStyle: "solid", stroke: "none" }));
  }

  // Large Central Glowing Emerald Oval (Chloroplast Emblem)
  svg.appendChild(rc.ellipse(540, 720, 560, 360, { fill: "#064E3B", fillStyle: "solid", stroke: "#10B981", strokeWidth: 8, roughness: 1.2 }));
  svg.appendChild(rc.ellipse(540, 720, 500, 310, { fill: "#065F46", fillStyle: "solid", stroke: "#34D399", strokeWidth: 5, roughness: 1.1 }));

  // Golden Bookmark Ribbon centered
  const ribbon = [
    [480, 540], [600, 540], [600, 840], [540, 780], [480, 840]
  ];
  svg.appendChild(rc.polygon(ribbon, { fill: "#F59E0B", fillStyle: "solid", stroke: "#FDE68A", strokeWidth: 6, roughness: 1.2 }));

  // Glowing star in the center of the bookmark
  svg.appendChild(rc.circle(540, 640, 38, { fill: "#FEF3C7", fillStyle: "solid", stroke: "#F59E0B", strokeWidth: 4 }));
</script>
</body>
</html>"""

# Panel 5: photo_09_outro_b (Cinematic Botanical Forest Canopy with Bokeh)
panel_09_b = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: linear-gradient(180deg, #1A4D2E 0%, #0F331F 50%, #06170E 100%); overflow:hidden; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920"></svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);

  // Radiant sunlight rays streaming through canopy
  svg.appendChild(rc.polygon([[540, -100], [100, 1400], [300, 1400]], { fill: "rgba(251, 191, 36, 0.20)", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.polygon([[540, -100], [400, 1400], [680, 1400]], { fill: "rgba(251, 191, 36, 0.28)", fillStyle: "solid", stroke: "none" }));
  svg.appendChild(rc.polygon([[540, -100], [750, 1400], [980, 1400]], { fill: "rgba(251, 191, 36, 0.18)", fillStyle: "solid", stroke: "none" }));

  // Soft glowing bokeh orbs
  const orbs = [
    [240, 480, 120, "rgba(253, 230, 138, 0.45)"],
    [780, 420, 160, "rgba(253, 230, 138, 0.40)"],
    [480, 720, 90, "rgba(110, 231, 183, 0.45)"],
    [320, 920, 140, "rgba(110, 231, 183, 0.35)"],
    [720, 980, 110, "rgba(253, 230, 138, 0.35)"],
  ];
  orbs.forEach(([x, y, r, c]) => {
    svg.appendChild(rc.circle(x, y, r, { fill: c, fillStyle: "solid", stroke: "none" }));
  });

  // Layered botanical leaves hanging down from top
  for(let i=0; i<7; i++) {
    let lx = 100 + i * 140;
    let ly = 120 + (i % 3) * 60;
    svg.appendChild(rc.curve([[lx, 0], [lx - 40, ly * 0.6], [lx, ly], [lx + 40, ly * 0.6], [lx, 0]], { fill: "#15803D", fillStyle: "solid", stroke: "#22C55E", strokeWidth: 5, roughness: 1.3 }));
  }
</script>
</body>
</html>"""

PANELS = [
    ("photo_04_photolysis_b_gen.jpg", panel_04_b),
    ("photo_08_c4_kranz_a_gen.jpg", panel_08_a),
    ("photo_08_c4_kranz_b_gen.jpg", panel_08_b),
    ("photo_09_outro_a_gen.jpg", panel_09_a),
    ("photo_09_outro_b_gen.jpg", panel_09_b),
]

def main():
    print("\n--- Rendering 5 Complementary Photosynthesis Editorial Panels with Playwright ---")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        for fname, html in PANELS:
            out_file = artifact_dir / fname
            page.set_content(html, wait_until="networkidle")
            page.screenshot(path=str(out_file), type="jpeg", quality=95)
            print(f"  ✓ Rendered: {out_file.name} ({out_file.stat().st_size / 1024:.1f} KB)")
        browser.close()
    print("All 5 complementary panels successfully rendered!")

if __name__ == "__main__":
    main()
