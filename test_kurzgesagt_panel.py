from pathlib import Path
from playwright.sync_api import sync_playwright

html = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 0;
    width: 1080px; height: 1920px;
    background: linear-gradient(180deg, #0A192F 0%, #172A45 35%, #1F4068 70%, #E43F5A 100%);
    overflow: hidden;
    font-family: system-ui, sans-serif;
  }
  svg { width: 1080px; height: 1920px; }
</style>
</head>
<body>
<svg viewBox="0 0 1080 1920">
  <defs>
    <!-- Sky / Sunset Glow -->
    <radialGradient id="sun" cx="50%" cy="65%" r="40%">
      <stop offset="0%" stop-color="#FFD166" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="#F78C6B" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#8338EC" stop-opacity="0"/>
    </radialGradient>
    <!-- Wing Metal Gradient -->
    <linearGradient id="wing-metal" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#E2E8F0"/>
      <stop offset="40%" stop-color="#CBD5E1"/>
      <stop offset="100%" stop-color="#475569"/>
    </linearGradient>
    <!-- Fuel Glow -->
    <linearGradient id="fuel-glow" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#F59E0B" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="#FBBF24" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#F59E0B" stop-opacity="0.9"/>
    </linearGradient>
    <filter id="neon-fuel" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="14" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <!-- Golden Sunset Sun Orb -->
  <circle cx="540" cy="1150" r="380" fill="url(#sun)"/>

  <!-- Fluffy Layered Clouds in Background -->
  <path d="M 80 1200 Q 180 1120 280 1200 Q 380 1100 520 1180 Q 660 1110 780 1190 Q 900 1130 1020 1220 L 1080 1920 L 0 1920 Z" fill="#162436" opacity="0.7"/>
  <path d="M 0 1320 Q 140 1250 260 1310 Q 420 1240 560 1300 Q 720 1230 860 1310 Q 980 1260 1080 1340 L 1080 1920 L 0 1920 Z" fill="#0D1B2A" opacity="0.9"/>

  <!-- Commercial Airliner Fuselage Cutaway Section -->
  <ellipse cx="280" cy="850" rx="160" ry="240" fill="#1E293B" stroke="#64748B" stroke-width="8"/>
  <ellipse cx="280" cy="850" rx="140" ry="220" fill="#0F172A"/>
  <!-- Passenger Deck Silhouette -->
  <line x1="160" y1="850" x2="400" y2="850" stroke="#334155" stroke-width="6"/>

  <!-- Massive Swept Wing Stretching Outward -->
  <!-- Wing Skin (Outer Aerodynamic Shell) -->
  <path d="M 380 820 L 980 520 L 1040 540 L 410 980 Z" fill="url(#wing-metal)" stroke="#94A3B8" stroke-width="6"/>

  <!-- Wing Internal Fuel Tank (Glowing X-Ray Cutaway Core) -->
  <path d="M 430 830 L 940 550 L 970 565 L 450 940 Z" fill="url(#fuel-glow)" filter="url(#neon-fuel)"/>

  <!-- Internal Structural Ribs & Baffles (Black Silhouette Lines inside glowing fuel) -->
  <line x1="500" y1="800" x2="520" y2="920" stroke="#78350F" stroke-width="6" opacity="0.8"/>
  <line x1="590" y1="755" x2="605" y2="865" stroke="#78350F" stroke-width="6" opacity="0.8"/>
  <line x1="680" y1="710" x2="695" y2="810" stroke="#78350F" stroke-width="6" opacity="0.8"/>
  <line x1="770" y1="665" x2="780" y2="755" stroke="#78350F" stroke-width="6" opacity="0.8"/>
  <line x1="860" y1="620" x2="870" y2="700" stroke="#78350F" stroke-width="6" opacity="0.8"/>

  <!-- Jet Engine Pod Hanging from Pylon -->
  <!-- Pylon -->
  <polygon points="560,880 610,860 620,960 570,980" fill="#334155"/>
  <!-- Engine Nacelle -->
  <ellipse cx="610" cy="1060" rx="90" ry="120" fill="#1E293B" stroke="#64748B" stroke-width="8"/>
  <!-- Turbine Intake Glow -->
  <ellipse cx="610" cy="1060" rx="70" ry="95" fill="#0284C7"/>
  <circle cx="610" cy="1060" r="30" fill="#38BDF8"/>
  <!-- Exhaust Heat Shimmer Trail -->
  <path d="M 610 1180 Q 580 1350 560 1550 M 630 1180 Q 640 1350 660 1550" stroke="rgba(245, 158, 11, 0.4)" stroke-width="12" stroke-linecap="round"/>

  <!-- Wingtip Aerodynamic Vapor Vortex Ribbon -->
  <path d="M 1040 540 Q 1070 510 1060 440 Q 1040 380 980 340" fill="none" stroke="#38BDF8" stroke-width="8" stroke-linecap="round" opacity="0.85"/>

  <!-- Modern Floating Infographic HUD Callout -->
  <g transform="translate(620, 380)">
    <rect width="360" height="90" rx="20" fill="rgba(15, 23, 42, 0.85)" stroke="#38BDF8" stroke-width="3"/>
    <circle cx="40" cy="45" r="14" fill="#F59E0B"/>
    <text x="70" y="42" fill="#F8FAFC" font-size="24" font-weight="900" letter-spacing="1">WET WING TANK</text>
    <text x="70" y="68" fill="#94A3B8" font-size="19" font-weight="700">Internal Sealed Spars</text>
  </g>
</svg>
</body>
</html>"""

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1080, "height": 1920})
    page.set_content(html)
    page.screenshot(path="test_kurzgesagt_panel.jpg", type="jpeg", quality=95)
    browser.close()

print("Rendered test_kurzgesagt_panel.jpg successfully!")
