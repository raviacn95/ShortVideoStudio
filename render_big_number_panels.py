from pathlib import Path
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")

def page_html(bg: str, svg_content: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@800;900&family=JetBrains+Mono:wght@800;900&display=swap');
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 0;
    width: 1080px; height: 1920px;
    background: {bg};
    overflow: hidden;
    font-family: 'Inter', system-ui, sans-serif;
  }}
  svg {{ width: 1080px; height: 1920px; }}
</style>
</head>
<body>
<svg viewBox="0 0 1080 1920">
  <defs>
    <radialGradient id="glow-gold" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FDE047" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="#F59E0B" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#D97706" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-cyan" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#0284C7" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#0369A1" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-frost" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#E0F2FE" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#38BDF8" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#0284C7" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-red" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#F87171" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#EF4444" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#991B1B" stop-opacity="0"/>
    </radialGradient>
  </defs>
  {svg_content}
</svg>
</body>
</html>"""

# 1. 250 TONNES (A380 Wing Fuel)
s_250t = """
  <!-- Background radial energy -->
  <circle cx="540" cy="780" r="460" fill="url(#glow-gold)"/>
  
  <!-- Outer ring & tech marks -->
  <circle cx="540" cy="780" r="380" fill="none" stroke="#F59E0B" stroke-width="4" stroke-dasharray="16, 12" opacity="0.6"/>
  <circle cx="540" cy="780" r="320" fill="rgba(10, 18, 28, 0.85)" stroke="#38BDF8" stroke-width="3"/>
  
  <!-- Top Category Tag -->
  <g transform="translate(340, 520)">
    <rect width="400" height="54" rx="27" fill="rgba(245, 158, 11, 0.15)" stroke="#F59E0B" stroke-width="2"/>
    <text x="50" y="35" fill="#FDE047" font-size="22" font-weight="900" letter-spacing="2">A380 FUEL CAPACITY</text>
  </g>
  
  <!-- BIG NUMBER -->
  <text x="540" y="770" text-anchor="middle" fill="#FFFFFF" font-size="165" font-weight="900" letter-spacing="-3" font-family="'JetBrains Mono', monospace">250</text>
  <text x="540" y="870" text-anchor="middle" fill="#FCD34D" font-size="64" font-weight="900" letter-spacing="8">TONNES</text>
  
  <!-- Sub detail -->
  <text x="540" y="960" text-anchor="middle" fill="#94A3B8" font-size="26" font-weight="700">320,000 LITRES • STORED IN WINGS</text>
"""

# 2. 8 PSI (Cabin Window Pressure)
s_8psi = """
  <!-- Background radial pressure pulse -->
  <circle cx="540" cy="780" r="460" fill="url(#glow-red)"/>
  
  <!-- Pressure arrows pointing inward -->
  <circle cx="540" cy="780" r="380" fill="none" stroke="#EF4444" stroke-width="4" stroke-dasharray="20, 14" opacity="0.7"/>
  <circle cx="540" cy="780" r="320" fill="rgba(15, 23, 42, 0.90)" stroke="#F87171" stroke-width="4"/>
  
  <!-- Top Category Tag -->
  <g transform="translate(320, 520)">
    <rect width="440" height="54" rx="27" fill="rgba(239, 68, 68, 0.18)" stroke="#EF4444" stroke-width="2"/>
    <text x="45" y="35" fill="#FCA5A5" font-size="22" font-weight="900" letter-spacing="2">CABIN PRESSURE LOAD</text>
  </g>
  
  <!-- BIG NUMBER -->
  <text x="540" y="780" text-anchor="middle" fill="#FFFFFF" font-size="180" font-weight="900" letter-spacing="-4" font-family="'JetBrains Mono', monospace">8 PSI</text>
  <text x="540" y="870" text-anchor="middle" fill="#F87171" font-size="44" font-weight="900" letter-spacing="3">1,150 LBS FORCE</text>
  
  <!-- Inward Force arrows -->
  <path d="M 540 380 L 540 440 M 530 425 L 540 440 L 550 425" stroke="#F87171" stroke-width="6" fill="none"/>
  <path d="M 540 1180 L 540 1120 M 530 1135 L 540 1120 L 550 1135" stroke="#F87171" stroke-width="6" fill="none"/>
  <path d="M 140 780 L 200 780 M 185 770 L 200 780 L 185 790" stroke="#F87171" stroke-width="6" fill="none"/>
  <path d="M 940 780 L 880 780 M 895 770 L 880 780 L 895 790" stroke="#F87171" stroke-width="6" fill="none"/>
"""

# 3. -47°C (Jet A-1 Fuel Freezing)
s_47c = """
  <!-- Background radial frost freeze -->
  <circle cx="540" cy="780" r="480" fill="url(#glow-frost)"/>
  
  <!-- Frost ring -->
  <circle cx="540" cy="780" r="380" fill="none" stroke="#38BDF8" stroke-width="4" stroke-dasharray="14, 10" opacity="0.8"/>
  <circle cx="540" cy="780" r="320" fill="rgba(8, 18, 28, 0.92)" stroke="#7DD3FC" stroke-width="3"/>
  
  <!-- Top Category Tag -->
  <g transform="translate(300, 520)">
    <rect width="480" height="54" rx="27" fill="rgba(56, 189, 248, 0.18)" stroke="#38BDF8" stroke-width="2"/>
    <text x="40" y="35" fill="#7DD3FC" font-size="22" font-weight="900" letter-spacing="2">JET A-1 FREEZING LIMIT</text>
  </g>
  
  <!-- BIG NUMBER -->
  <text x="540" y="780" text-anchor="middle" fill="#FFFFFF" font-size="160" font-weight="900" letter-spacing="-3" font-family="'JetBrains Mono', monospace">-47°C</text>
  <text x="540" y="870" text-anchor="middle" fill="#38BDF8" font-size="44" font-weight="900" letter-spacing="4">CRUISE WARNING</text>
  <text x="540" y="950" text-anchor="middle" fill="#94A3B8" font-size="26" font-weight="700">OUTSIDE AIR: -56°C AT 38,000 FT</text>
"""

# 4. 100,000 VOLTS (Bird High Voltage)
s_100k = """
  <!-- Background electric voltage surge -->
  <circle cx="540" cy="780" r="480" fill="url(#glow-gold)"/>
  
  <!-- Outer ring & sparks -->
  <circle cx="540" cy="780" r="390" fill="none" stroke="#FACC15" stroke-width="5" stroke-dasharray="24, 16" opacity="0.9"/>
  <circle cx="540" cy="780" r="320" fill="rgba(12, 14, 20, 0.92)" stroke="#FACC15" stroke-width="3"/>
  
  <!-- Top Category Tag -->
  <g transform="translate(290, 520)">
    <rect width="500" height="54" rx="27" fill="rgba(250, 204, 21, 0.18)" stroke="#FACC15" stroke-width="2"/>
    <text x="45" y="35" fill="#FEF08A" font-size="22" font-weight="900" letter-spacing="2">HIGH-TENSION TRANSMISSION</text>
  </g>
  
  <!-- BIG NUMBER -->
  <text x="540" y="770" text-anchor="middle" fill="#FFFFFF" font-size="140" font-weight="900" letter-spacing="-3" font-family="'JetBrains Mono', monospace">100,000 V</text>
  <text x="540" y="870" text-anchor="middle" fill="#FACC15" font-size="48" font-weight="900" letter-spacing="6">NO GROUND PATH</text>
  <text x="540" y="950" text-anchor="middle" fill="#94A3B8" font-size="26" font-weight="700">DELTA V = 0 • CURRENT FLOW = ZERO</text>
"""

PANELS_TO_RENDER = [
    ("wing_01_hook_b.jpg", "#06101E", s_250t),
    ("wing_08_freeze_a.jpg", "#050C16", s_47c),
    ("win_03_pressure_a.jpg", "#080E18", s_8psi),
    ("bird_01_hook_b.jpg", "#0A0B10", s_100k),
]

def main():
    print("="*70)
    print("RENDERING FULL-SCREEN BIG NUMBER PANELS VIA PLAYWRIGHT")
    print("="*70)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        for fname, bg, svg in PANELS_TO_RENDER:
            out_file = artifact_dir / fname
            html = page_html(bg, svg)
            page.set_content(html, wait_until="networkidle")
            page.screenshot(path=str(out_file), type="jpeg", quality=95)
            print(f"  ✓ Rendered Big Number Panel: {out_file.name}")
        browser.close()
    print("Big number callouts rendered!")

if __name__ == "__main__":
    main()
