from pathlib import Path
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")

panel_it_boom = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: radial-gradient(circle at 50% 40%, #1E2836 0%, #0E131A 100%); overflow:hidden; font-family: monospace; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920">
  <path d="M 120 200 L 120 1700 M 360 200 L 360 1700 M 600 200 L 600 1700 M 840 200 L 840 1700" stroke="rgba(0, 255, 204, 0.08)" stroke-width="3"/>
  <path d="M 100 400 L 980 400 M 100 700 L 980 700 M 100 1000 L 980 1000 M 100 1300 L 980 1300" stroke="rgba(0, 255, 204, 0.08)" stroke-width="3"/>
</svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);
  const opts = { stroke: "#FFB35C", strokeWidth: 5, roughness: 1.5 };
  
  // Big Central Microprocessor Chip
  svg.appendChild(rc.rectangle(290, 560, 500, 500, { fill: "#141A24", fillStyle: "solid", stroke: "#00FFCC", strokeWidth: 6, roughness: 1.2 }));
  svg.appendChild(rc.rectangle(350, 620, 380, 380, { fill: "#222C3D", fillStyle: "solid", stroke: "#FFB35C", strokeWidth: 4, roughness: 1.4 }));
  svg.appendChild(rc.rectangle(430, 700, 220, 220, { fill: "#FFB35C", fillStyle: "hachure", hachureAngle: 60, hachureGap: 8, stroke: "#FFB35C", strokeWidth: 4 }));
  
  for(let i=0; i<6; i++) {
    let off = 600 + i * 70;
    svg.appendChild(rc.line(180, off, 290, off, { stroke: "#FFB35C", strokeWidth: 6 }));
    svg.appendChild(rc.circle(170, off, 16, { fill: "#00FFCC", fillStyle: "solid", stroke: "#00FFCC" }));
    svg.appendChild(rc.line(790, off, 900, off, { stroke: "#FFB35C", strokeWidth: 6 }));
    svg.appendChild(rc.circle(910, off, 16, { fill: "#00FFCC", fillStyle: "solid", stroke: "#00FFCC" }));
  }
  for(let i=0; i<6; i++) {
    let off = 330 + i * 75;
    svg.appendChild(rc.line(off, 450, off, 560, { stroke: "#FFB35C", strokeWidth: 6 }));
    svg.appendChild(rc.circle(off, 440, 16, { fill: "#00FFCC", fillStyle: "solid", stroke: "#00FFCC" }));
    svg.appendChild(rc.line(off, 1060, off, 1170, { stroke: "#FFB35C", strokeWidth: 6 }));
    svg.appendChild(rc.circle(off, 1180, 16, { fill: "#00FFCC", fillStyle: "solid", stroke: "#00FFCC" }));
  }
</script>
</body>
</html>"""

panel_outro_a = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: linear-gradient(180deg, #090C15 0%, #151D2C 60%, #1A2234 100%); overflow:hidden; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920"></svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);
  const opts = { stroke: "#FAF9F5", strokeWidth: 4, roughness: 1.8 };
  
  for(let i=0; i<45; i++) {
    let sx = (i * 137) % 1000 + 40;
    let sy = (i * 73) % 700 + 60;
    let r = (i % 3) * 2 + 3;
    svg.appendChild(rc.circle(sx, sy, r, { fill: "#FFFFFF", fillStyle: "solid", stroke: "none" }));
  }
  
  svg.appendChild(rc.arc(820, 280, 160, 160, 0.4, Math.PI * 1.6, false, { stroke: "#FFAE58", strokeWidth: 7, fill: "#FFAE58", fillStyle: "solid" }));
  
  const towers = [
    {x: 80, w: 140, h: 620, fill: "#1E2838"},
    {x: 240, w: 160, h: 840, fill: "#253246"},
    {x: 420, w: 200, h: 960, fill: "#1A2434"},
    {x: 640, w: 170, h: 760, fill: "#253246"},
    {x: 830, w: 160, h: 580, fill: "#1E2838"},
  ];
  towers.forEach(t => {
    svg.appendChild(rc.rectangle(t.x, 1500 - t.h, t.w, t.h, { fill: t.fill, fillStyle: "solid", stroke: "#34455E", strokeWidth: 4, roughness: 1.4 }));
    for(let r=0; r<Math.floor(t.h/60)-2; r++) {
      for(let c=0; c<Math.floor(t.w/40); c++) {
        if((r*c + t.x) % 3 === 0) {
          svg.appendChild(rc.rectangle(t.x + 12 + c*36, 1500 - t.h + 20 + r*55, 18, 28, { fill: "#FFAE58", fillStyle: "solid", stroke: "none" }));
        }
      }
    }
  });
  
  svg.appendChild(rc.line(40, 1420, 1040, 1380, { stroke: "#00FFCC", strokeWidth: 8, roughness: 1.2 }));
  svg.appendChild(rc.line(40, 1450, 1040, 1410, { stroke: "#FF5757", strokeWidth: 8, roughness: 1.2 }));
</script>
</body>
</html>"""

panel_outro_b = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/roughjs@4.5.2/bundled/rough.js"></script>
<style>
  body { margin:0; width:1080px; height:1920px; background: linear-gradient(180deg, #0B0F19 0%, #161D2C 100%); overflow:hidden; font-family: 'Consolas', monospace; }
  svg { width:1080px; height:1920px; }
</style>
</head>
<body>
<svg id="s" viewBox="0 0 1080 1920">
  <rect x="100" y="140" width="880" height="700" rx="28" fill="#080C14" stroke="#263246" stroke-width="6"/>
  <circle cx="800" cy="320" r="60" fill="#FFAE58"/>
  <rect x="180" y="520" width="80" height="260" fill="#151F2E"/>
  <rect x="280" y="420" width="110" height="360" fill="#1A2638"/>
  <rect x="410" y="480" width="130" height="300" fill="#151F2E"/>
  <rect x="560" y="380" width="120" height="400" fill="#1E2C40"/>
  <rect x="700" y="460" width="140" height="320" fill="#151F2E"/>
</svg>
<script>
  const svg = document.getElementById("s");
  const rc = rough.svg(svg);
  
  svg.appendChild(rc.rectangle(240, 920, 600, 380, { fill: "#161B22", fillStyle: "solid", stroke: "#FFAE58", strokeWidth: 5, roughness: 1.2 }));
  svg.appendChild(rc.rectangle(160, 1300, 760, 35, { fill: "#30363D", fillStyle: "solid", stroke: "#FFAE58", strokeWidth: 5, roughness: 1.2 }));
  svg.appendChild(rc.rectangle(265, 945, 550, 330, { fill: "#0D1117", fillStyle: "solid", stroke: "none" }));
</script>
<div style="position:absolute; top:975px; left:290px; width:500px; color:#58A6FF; font-size:30px; line-height:1.6; font-weight:bold;">
  <span style="color:#FF7B72">const</span> <span style="color:#79C0FF">city</span> = <span style="color:#A5D6FF">"Bengaluru"</span>;<br/>
  <span style="color:#FF7B72">async function</span> <span style="color:#D2A8FF">codeFuture</span>() {<br/>
  &nbsp;&nbsp;<span style="color:#FF7B72">await</span> buildUnicorns();<br/>
  &nbsp;&nbsp;<span style="color:#FF7B72">return</span> <span style="color:#7EE787">"World Capital"</span>;<br/>
  }
</div>
</body>
</html>"""

panels = [
    ("bengaluru_03_it_boom_b_gen.jpg", panel_it_boom),
    ("bengaluru_07_outro_a_gen.jpg", panel_outro_a),
    ("bengaluru_07_outro_b_gen.jpg", panel_outro_b),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    for fname, html in panels:
        page = b.new_page(viewport={"width": 1080, "height": 1920})
        page.set_content(html, wait_until="networkidle")
        out_path = artifact_dir / fname
        page.screenshot(path=str(out_path))
        print(f"Rendered: {fname} -> {out_path}")
        page.close()
    b.close()
