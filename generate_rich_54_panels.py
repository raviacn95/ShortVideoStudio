from pathlib import Path
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")

def page_html(bg: str, svg_content: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 0;
    width: 1080px; height: 1920px;
    background: {bg};
    overflow: hidden;
    font-family: system-ui, -apple-system, sans-serif;
  }}
  svg {{ width: 1080px; height: 1920px; }}
  .hud {{
    font-family: 'Inter', system-ui, sans-serif;
  }}
</style>
</head>
<body>
<svg viewBox="0 0 1080 1920">
  <defs>
    <radialGradient id="sun-gold" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FDE047" stop-opacity="0.95"/>
      <stop offset="40%" stop-color="#F59E0B" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#D97706" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-cyan" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#22D3EE" stop-opacity="0.9"/>
      <stop offset="60%" stop-color="#0284C7" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#0369A1" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-red" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#F87171" stop-opacity="0.95"/>
      <stop offset="60%" stop-color="#EF4444" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#991B1B" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-yellow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FEF08A" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#FACC15" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#CA8A04" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="metal-silver" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#F1F5F9"/>
      <stop offset="50%" stop-color="#CBD5E1"/>
      <stop offset="100%" stop-color="#64748B"/>
    </linearGradient>
    <linearGradient id="fuel-amber" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#F59E0B" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#FCD34D" stop-opacity="1.0"/>
      <stop offset="100%" stop-color="#D97706" stop-opacity="0.95"/>
    </linearGradient>
    <filter id="neon" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="16" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  {svg_content}
</svg>
</body>
</html>"""

# Colors
bg_aviation = "linear-gradient(180deg, #071526 0%, #0D2847 40%, #153E6A 75%, #F59E0B 100%)"
bg_stratosphere = "linear-gradient(180deg, #030D17 0%, #082138 45%, #0E3B64 80%, #38BDF8 100%)"
bg_electric = "linear-gradient(180deg, #0A0D14 0%, #161D2B 45%, #241D18 80%, #78350F 100%)"

PANELS = []

# ==================== VIDEO 1: AIRPLANE WINGS (18 SHOTS) ====================
# 01a: A380 giant aircraft climbing through golden sunset clouds
s_w01a = """
  <circle cx="540" cy="1100" r="450" fill="url(#sun-gold)"/>
  <path d="M 0 1250 Q 240 1150 480 1240 Q 720 1160 1080 1260 L 1080 1920 L 0 1920 Z" fill="#0A1E36" opacity="0.8"/>
  <!-- Airbus A380 Silhouette Bank Angle -->
  <g transform="translate(180, 500) rotate(-12)">
    <!-- Fuselage -->
    <ellipse cx="360" cy="220" rx="420" ry="85" fill="url(#metal-silver)" stroke="#94A3B8" stroke-width="4"/>
    <!-- Giant Swept Wings -->
    <path d="M 300 220 L 80 40 L 40 50 L 260 250 Z" fill="#475569" stroke="#94A3B8" stroke-width="4"/>
    <path d="M 400 220 L 760 520 L 720 540 L 360 250 Z" fill="#334155" stroke="#64748B" stroke-width="4"/>
    <!-- 4 Jet Engines -->
    <ellipse cx="200" cy="180" rx="30" ry="45" fill="#1E293B" stroke="#0284C7" stroke-width="3"/>
    <ellipse cx="140" cy="140" rx="28" ry="42" fill="#1E293B" stroke="#0284C7" stroke-width="3"/>
    <ellipse cx="500" cy="340" rx="28" ry="42" fill="#1E293B" stroke="#0284C7" stroke-width="3"/>
    <ellipse cx="580" cy="400" rx="30" ry="45" fill="#1E293B" stroke="#0284C7" stroke-width="3"/>
  </g>
  <!-- HUD Badge -->
  <g class="hud" transform="translate(680, 320)">
    <rect width="320" height="85" rx="18" fill="rgba(10,24,42,0.88)" stroke="#38BDF8" stroke-width="2.5"/>
    <text x="30" y="38" fill="#F8FAFC" font-size="22" font-weight="900">AIRBUS A380</text>
    <text x="30" y="65" fill="#F59E0B" font-size="18" font-weight="800">250+ TONNES FUEL</text>
  </g>
"""
PANELS.append(("wing_01_hook_a.jpg", page_html(bg_aviation, s_w01a)))

# 01b: Wing X-Ray Cutaway with glowing internal fuel chambers
s_w01b = """
  <path d="M 120 700 L 960 480 L 1020 520 L 180 1020 Z" fill="#1E293B" stroke="#64748B" stroke-width="8"/>
  <!-- Glowing Internal Wet Wing Tank -->
  <path d="M 220 730 L 920 520 L 960 545 L 260 970 Z" fill="url(#fuel-amber)" filter="url(#neon)"/>
  <!-- Internal Rib Structure -->
  <line x1="340" y1="710" x2="370" y2="920" stroke="#78350F" stroke-width="8"/>
  <line x1="480" y1="660" x2="510" y2="850" stroke="#78350F" stroke-width="8"/>
  <line x1="620" y1="610" x2="650" y2="780" stroke="#78350F" stroke-width="8"/>
  <line x1="760" y1="560" x2="785" y2="710" stroke="#78350F" stroke-width="8"/>
  <!-- Engine Pylon Below -->
  <rect x="460" y="900" width="140" height="200" rx="30" fill="#0F172A" stroke="#0284C7" stroke-width="6"/>
  <circle cx="530" cy="1000" r="45" fill="#0284C7"/>
  <circle cx="530" cy="1000" r="20" fill="#38BDF8"/>
"""
PANELS.append(("wing_01_hook_b.jpg", page_html(bg_aviation, s_w01b)))

# 02a: The Wing is Hollow - Detailed architectural cross section
s_w02a = """
  <!-- Wing Airfoil Cutaway Profile -->
  <g transform="translate(140, 520)">
    <!-- Aerofoil Outer Skin -->
    <path d="M 60 420 C 60 220, 240 120, 540 120 C 760 120, 840 380, 840 420 C 840 460, 540 540, 260 540 C 140 540, 60 480, 60 420 Z" fill="#1E293B" stroke="#38BDF8" stroke-width="8"/>
    <!-- Front and Rear Spars -->
    <rect x="240" y="150" width="30" height="370" fill="#F59E0B" stroke="#FFFFFF" stroke-width="2"/>
    <rect x="680" y="240" width="28" height="230" fill="#F59E0B" stroke="#FFFFFF" stroke-width="2"/>
    <!-- Fuel cavity filled between spars -->
    <rect x="270" y="160" width="410" height="340" rx="15" fill="url(#fuel-amber)" filter="url(#neon)"/>
    <text x="320" y="340" fill="#78350F" font-size="34" font-weight="900" letter-spacing="2">SEALED TANK</text>
  </g>
"""
PANELS.append(("wing_02_hollow_a.jpg", page_html(bg_aviation, s_w02a)))

# 02b: No extra tank = No extra weight diagram
s_w02b = """
  <!-- Scale comparison: Dedicated Tank vs Wet Wing -->
  <g class="hud" transform="translate(140, 480)">
    <rect width="800" height="520" rx="28" fill="rgba(15,23,42,0.92)" stroke="#38BDF8" stroke-width="3"/>
    <text x="50" y="80" fill="#38BDF8" font-size="28" font-weight="900">WEIGHT EFFICIENCY</text>
    <!-- Left: Dedicated Heavy Tank (Crossed out) -->
    <rect x="60" y="140" width="320" height="280" rx="20" fill="#1E293B" stroke="#EF4444" stroke-width="4"/>
    <text x="90" y="270" fill="#F87171" font-size="24" font-weight="800">SEPARATE TANK</text>
    <text x="90" y="310" fill="#94A3B8" font-size="20">+ 15,000 kg DEAD WEIGHT</text>
    <line x1="80" y1="160" x2="360" y2="400" stroke="#EF4444" stroke-width="8"/>
    <!-- Right: Wet Wing (Green Check) -->
    <rect x="420" y="140" width="320" height="280" rx="20" fill="#064E3B" stroke="#10B981" stroke-width="4"/>
    <text x="450" y="270" fill="#6EE7B7" font-size="24" font-weight="900">THE WING IS THE TANK</text>
    <text x="450" y="310" fill="#A7F3D0" font-size="20">0 kg ADDED STRUCTURE</text>
    <polyline points="470,200 520,240 640,160" fill="none" stroke="#10B981" stroke-width="8" stroke-linecap="round"/>
  </g>
"""
PANELS.append(("wing_02_hollow_b.jpg", page_html(bg_aviation, s_w02b)))

# 03a: Wing Relief - Upward Lift vs Downward Weight Arrows
s_w03a = """
  <line x1="160" y1="880" x2="940" y2="760" stroke="#94A3B8" stroke-width="16" stroke-linecap="round"/>
  <!-- Blue Lift Force Upward Arrows -->
  <g filter="url(#neon)">
    <line x1="320" y1="830" x2="320" y2="520" stroke="#00F0FF" stroke-width="12"/>
    <polygon points="290,550 350,550 320,480" fill="#00F0FF"/>
    <line x1="560" y1="800" x2="560" y2="460" stroke="#00F0FF" stroke-width="14"/>
    <polygon points="530,490 590,490 560,420" fill="#00F0FF"/>
    <line x1="800" y1="770" x2="800" y2="490" stroke="#00F0FF" stroke-width="12"/>
    <polygon points="770,520 830,520 800,450" fill="#00F0FF"/>
  </g>
  <!-- Red Fuel Weight Downward Arrows -->
  <g filter="url(#neon)">
    <line x1="420" y1="910" x2="420" y2="1200" stroke="#EF4444" stroke-width="12"/>
    <polygon points="390,1170 450,1170 420,1240" fill="#EF4444"/>
    <line x1="680" y1="880" x2="680" y2="1220" stroke="#EF4444" stroke-width="14"/>
    <polygon points="650,1190 710,1190 680,1260" fill="#EF4444"/>
  </g>
  <!-- Wing Root Node (Cancelation) -->
  <circle cx="160" cy="880" r="50" fill="#F59E0B" stroke="#FFFFFF" stroke-width="6"/>
"""
PANELS.append(("wing_03_relief_a.jpg", page_html(bg_aviation, s_w03a)))

# 03b: Wing Bending Moment Cancelation Diagram
s_w03b = """
  <g class="hud" transform="translate(140, 500)">
    <rect width="800" height="480" rx="28" fill="rgba(10,24,42,0.92)" stroke="#F59E0B" stroke-width="3"/>
    <text x="60" y="80" fill="#F59E0B" font-size="32" font-weight="900">WING RELIEF EFFECT</text>
    <text x="60" y="130" fill="#94A3B8" font-size="22">Lift Bending (Up) - Fuel Weight (Down) = Balanced Root</text>
    <!-- Stress Curve comparison -->
    <path d="M 100 380 Q 400 240 700 380" fill="none" stroke="#EF4444" stroke-width="6" stroke-dasharray="10,8"/>
    <text x="520" y="270" fill="#F87171" font-size="19">Without Fuel: High Root Bending</text>
    <path d="M 100 380 Q 400 330 700 380" fill="none" stroke="#10B981" stroke-width="8"/>
    <text x="480" y="340" fill="#34D399" font-size="20" font-weight="800">With Fuel: 40% Less Root Stress</text>
  </g>
"""
PANELS.append(("wing_03_relief_b.jpg", page_html(bg_aviation, s_w03b)))

# 04a: Center of Gravity (CG) Position
s_w04a = """
  <!-- Top-down view of Aircraft with Center of Gravity Mark -->
  <g transform="translate(540, 800)">
    <!-- Fuselage -->
    <rect x="-60" y="-450" width="120" height="900" rx="60" fill="#1E293B" stroke="#475569" stroke-width="4"/>
    <!-- Main Swept Wings -->
    <path d="M -60 -50 L -460 200 L -450 280 L -60 120 Z" fill="url(#fuel-amber)" filter="url(#neon)"/>
    <path d="M 60 -50 L 460 200 L 450 280 L 60 120 Z" fill="url(#fuel-amber)" filter="url(#neon)"/>
    <!-- Center of Gravity Symbol (Target Circle) -->
    <circle cx="0" cy="50" r="55" fill="#F59E0B" stroke="#FFFFFF" stroke-width="6"/>
    <line x1="-75" y1="50" x2="75" y2="50" stroke="#FFFFFF" stroke-width="5"/>
    <line x1="0" y1="-25" x2="0" y2="125" stroke="#FFFFFF" stroke-width="5"/>
  </g>
"""
PANELS.append(("wing_04_balance_a.jpg", page_html(bg_aviation, s_w04a)))

# 04b: Tail Trim Tank Fuel Transfer
s_w04b = """
  <!-- Tail Horizontal Stabilizer Trim Tank -->
  <g transform="translate(540, 780)">
    <rect x="-50" y="-350" width="100" height="700" rx="40" fill="#0F172A" stroke="#334155" stroke-width="4"/>
    <!-- Tail Trim Tank -->
    <polygon points="-280,240 280,240 0,340" fill="url(#fuel-amber)" filter="url(#neon)"/>
    <!-- Animated Fuel Pump Arrow to Tail -->
    <line x1="0" y1="-100" x2="0" y2="210" stroke="#38BDF8" stroke-width="12" stroke-linecap="round"/>
    <polygon points="-30,190 30,190 0,250" fill="#38BDF8"/>
  </g>
  <g class="hud" transform="translate(240, 380)">
    <rect width="600" height="90" rx="20" fill="rgba(15,23,42,0.9)" stroke="#38BDF8" stroke-width="2.5"/>
    <text x="40" y="42" fill="#F8FAFC" font-size="24" font-weight="900">TAIL TRIM TANK TRANSFER</text>
    <text x="40" y="68" fill="#38BDF8" font-size="19">Fine-tunes pitch & saves 1-2% cruise fuel</text>
  </g>
"""
PANELS.append(("wing_04_balance_b.jpg", page_html(bg_aviation, s_w04b)))

# 05a: Cabin Safety Distance - Passenger Seating Isolated
s_w05a = """
  <!-- Fuselage Cross Section with Passengers Far From Wing Roots -->
  <g transform="translate(540, 820)">
    <!-- Main Cabin Tube -->
    <rect x="-120" y="-450" width="240" height="900" rx="80" fill="#0F172A" stroke="#38BDF8" stroke-width="5"/>
    <!-- Passenger Seats -->
    for(let r=-5; r<=5; r++) {
      <circle cx="-55" cy="{r*65}" r="18" fill="#60A5FA"/>
      <circle cx="55" cy="{r*65}" r="18" fill="#60A5FA"/>
    }
    <!-- Flammable Zone Far on Outer Wings -->
    <rect x="-480" y="-80" width="340" height="240" rx="20" fill="rgba(239, 68, 68, 0.25)" stroke="#EF4444" stroke-width="4"/>
    <rect x="140" y="-80" width="340" height="240" rx="20" fill="rgba(239, 68, 68, 0.25)" stroke="#EF4444" stroke-width="4"/>
  </g>
"""
PANELS.append(("wing_05_safety_a.jpg", page_html(bg_aviation, s_w05a)))

# 05b: Emergency Distance Infographic
s_w05b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(10,24,42,0.92)" stroke="#10B981" stroke-width="3"/>
    <text x="60" y="80" fill="#34D399" font-size="30" font-weight="900">EMERGENCY ISOLATION</text>
    <text x="60" y="130" fill="#94A3B8" font-size="22">Fuel is kept outside the pressurized passenger hull</text>
    <!-- Double-ended arrow showing safety distance -->
    <line x1="120" y1="280" x2="680" y2="280" stroke="#38BDF8" stroke-width="8"/>
    <polygon points="140,260 140,300 100,280" fill="#38BDF8"/>
    <polygon points="660,260 660,300 700,280" fill="#38BDF8"/>
    <text x="280" y="260" fill="#F8FAFC" font-size="26" font-weight="800">SAFE STANDOFF DISTANCE</text>
  </g>
"""
PANELS.append(("wing_05_safety_b.jpg", page_html(bg_aviation, s_w05b)))

# 06a: Tank Drain Order - Center Tank Draining First
s_w06a = """
  <!-- 3 Tanks: Center (Draining/Empty), Left (Full), Right (Full) -->
  <g transform="translate(540, 800)">
    <!-- Center Tank (Emptying) -->
    <rect x="-140" y="-120" width="280" height="240" rx="20" fill="#1E293B" stroke="#64748B" stroke-width="4"/>
    <rect x="-130" y="20" width="260" height="90" rx="12" fill="url(#fuel-amber)" opacity="0.4"/>
    <text x="-80" y="-30" fill="#94A3B8" font-size="24" font-weight="800">CENTER TANK</text>
    <text x="-70" y="0" fill="#EF4444" font-size="20" font-weight="800">BURNS FIRST</text>
    <!-- Left Wing Tank (FULL) -->
    <polygon points="-160,-120 -480,40 -460,120 -160,120" fill="url(#fuel-amber)" filter="url(#neon)"/>
    <!-- Right Wing Tank (FULL) -->
    <polygon points="160,-120 480,40 460,120 160,120" fill="url(#fuel-amber)" filter="url(#neon)"/>
  </g>
"""
PANELS.append(("wing_06_drain_a.jpg", page_html(bg_aviation, s_w06a)))

# 06b: Wings Loaded Longest for Structural Relief
s_w06b = """
  <g class="hud" transform="translate(140, 500)">
    <rect width="800" height="480" rx="28" fill="rgba(10,24,42,0.92)" stroke="#F59E0B" stroke-width="3"/>
    <text x="60" y="80" fill="#F59E0B" font-size="32" font-weight="900">BURNING STRATEGY</text>
    <text x="60" y="130" fill="#E2E8F0" font-size="24">1. Center Fuselage Tank burns first</text>
    <text x="60" y="180" fill="#E2E8F0" font-size="24">2. Outer Wing Tanks stay heavy & loaded</text>
    <text x="60" y="230" fill="#38BDF8" font-size="24">3. Minimizes wing fatigue across 14-hour flights</text>
  </g>
"""
PANELS.append(("wing_06_drain_b.jpg", page_html(bg_aviation, s_w06b)))

# 07a: Fuel = Coolant Heat Exchanger Core
s_w07a = """
  <g transform="translate(540, 800)">
    <!-- Heat Exchanger Casing -->
    <rect x="-320" y="-280" width="640" height="560" rx="36" fill="#0F172A" stroke="#38BDF8" stroke-width="6"/>
    <!-- Cold Fuel Lines (Blue) -->
    <path d="M -280 -180 C -100 -220, 100 -140, 280 -180 M -280 0 C -100 -40, 100 40, 280 0 M -280 180 C -100 140, 100 220, 280 180" stroke="#00F0FF" stroke-width="18" fill="none" stroke-linecap="round"/>
    <!-- Hot Engine Oil Lines (Red Intertwined) -->
    <path d="M -180 -260 C -140 -80, -220 80, -180 260 M 0 -260 C 40 -80, -40 80, 0 260 M 180 -260 C 220 -80, 140 80, 180 260" stroke="#EF4444" stroke-width="14" fill="none" stroke-linecap="round"/>
  </g>
"""
PANELS.append(("wing_07_coolant_a.jpg", page_html(bg_aviation, s_w07a)))

# 07b: Hot Engine Oil Cooled by Cold Kerosene Before Combustion
s_w07b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(10,24,42,0.92)" stroke="#EF4444" stroke-width="3"/>
    <text x="60" y="80" fill="#F87171" font-size="32" font-weight="900">HEAT EXCHANGER CYCLE</text>
    <text x="60" y="140" fill="#94A3B8" font-size="22">HOT OIL (110°C) passes through fuel channels</text>
    <text x="60" y="190" fill="#38BDF8" font-size="22">COLD FUEL (-20°C) absorbs engine heat</text>
    <text x="60" y="250" fill="#FDE047" font-size="24" font-weight="800">Result: Warm fuel burns cleaner + Oil is cooled!</text>
  </g>
"""
PANELS.append(("wing_07_coolant_b.jpg", page_html(bg_aviation, s_w07b)))

# 08a: Cockpit Fuel Temp Gauge Dropping to -47°C
s_w08a = """
  <!-- Cockpit Glass Instrument Dial -->
  <g transform="translate(540, 800)">
    <circle cx="0" cy="0" r="280" fill="#0A0F1D" stroke="#38BDF8" stroke-width="8"/>
    <!-- Ice Frost Texture Ring -->
    <circle cx="0" cy="0" r="240" fill="none" stroke="rgba(224, 242, 254, 0.3)" stroke-width="12" stroke-dasharray="14,10"/>
    <!-- Digital Gauge Readout -->
    <text x="-120" y="-30" fill="#E2E8F0" font-size="36" font-weight="800">FUEL TEMP</text>
    <text x="-150" y="60" fill="#38BDF8" font-size="78" font-weight="900">-43°C</text>
    <!-- Warning Line at -47°C -->
    <line x1="-160" y1="120" x2="160" y2="120" stroke="#EF4444" stroke-width="6"/>
    <text x="-110" y="160" fill="#EF4444" font-size="22" font-weight="800">FREEZE LIMIT: -47°C</text>
  </g>
"""
PANELS.append(("wing_08_freeze_a.jpg", page_html(bg_aviation, s_w08a)))

# 08b: Cruise at -56°C External Air Temperature
s_w08b = """
  <!-- Aircraft Flying Over Frozen Ice Clouds -->
  <g transform="translate(540, 750)">
    <path d="M -480 300 Q -200 150 0 250 Q 200 180 480 320" fill="none" stroke="#BAE6FD" stroke-width="12" stroke-linecap="round"/>
    <text x="-220" y="-120" fill="#E0F2FE" font-size="32" font-weight="900">OUTSIDE AIR: -56°C</text>
    <text x="-260" y="-60" fill="#94A3B8" font-size="24">Fuel circulation prevents gel formation</text>
  </g>
"""
PANELS.append(("wing_08_freeze_b.jpg", page_html(bg_aviation, s_w08b)))

# 09a: Aviation Science End Card
s_w09a = """
  <circle cx="540" cy="720" r="240" fill="#0F172A" stroke="#38BDF8" stroke-width="8"/>
  <polygon points="540,560 580,700 720,740 580,780 540,900 500,780 360,740 500,700" fill="#F59E0B" filter="url(#neon)"/>
  <g class="hud" transform="translate(240, 1080)">
    <rect width="600" height="110" rx="24" fill="#0284C7" stroke="#FFFFFF" stroke-width="3"/>
    <text x="140" y="68" fill="#FFFFFF" font-size="34" font-weight="900" letter-spacing="2">FOLLOW FOR MORE</text>
  </g>
"""
PANELS.append(("wing_09_outro_a.jpg", page_html(bg_aviation, s_w09a)))

# 09b: Cinematic Aircraft Flying Into Sunset Horizon
s_w09b = """
  <circle cx="540" cy="950" r="500" fill="url(#sun-gold)"/>
  <path d="M 0 1150 Q 540 1000 1080 1150 L 1080 1920 L 0 1920 Z" fill="#07111E"/>
  <!-- Jet Silhouetted in Sunset -->
  <polygon points="540,650 560,750 720,800 560,820 540,920 520,820 360,800 520,750" fill="#07111E"/>
"""
PANELS.append(("wing_09_outro_b.jpg", page_html(bg_aviation, s_w09b)))


# ==================== VIDEO 2: AIRPLANE WINDOWS (18 SHOTS) ====================
# 01a: Macro Close-up of Airplane Window
s_win01a = """
  <!-- Thick Beveled Oval Window Frame -->
  <g transform="translate(540, 800)">
    <ellipse cx="0" cy="0" rx="340" ry="480" fill="#1E293B" stroke="#64748B" stroke-width="12"/>
    <ellipse cx="0" cy="0" rx="270" ry="410" fill="#071726" stroke="#22D3EE" stroke-width="6"/>
    <!-- Tiny Breather Bleed Hole with Glowing Callout Ring -->
    <circle cx="0" cy="240" r="14" fill="#000000" stroke="#F59E0B" stroke-width="6"/>
    <circle cx="0" cy="240" r="60" fill="none" stroke="#F59E0B" stroke-width="4" stroke-dasharray="10,6" filter="url(#neon)"/>
  </g>
"""
PANELS.append(("win_01_hook_a.jpg", page_html(bg_stratosphere, s_win01a)))

# 01b: The Little Hole Quietly Saving Lives Callout
s_win01b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(8,33,56,0.92)" stroke="#22D3EE" stroke-width="3"/>
    <text x="60" y="80" fill="#38BDF8" font-size="32" font-weight="900">THE BREATHER HOLE</text>
    <text x="60" y="140" fill="#F8FAFC" font-size="26" font-weight="700">Diameter: Only 1.5 millimeters</text>
    <text x="60" y="190" fill="#94A3B8" font-size="22">Balances pressure between cabin and deep space</text>
  </g>
"""
PANELS.append(("win_01_hook_b.jpg", page_html(bg_stratosphere, s_win01b)))

# 02a: Exploded 3-Pane View: Outer, Middle, Inner
s_win02a = """
  <g transform="translate(200, 520)">
    <!-- Outer Pane (Thick Structural Glass) -->
    <rect x="0" y="50" width="160" height="620" rx="20" fill="#0284C7" stroke="#38BDF8" stroke-width="6"/>
    <text x="10" y="730" fill="#38BDF8" font-size="24" font-weight="800">1. OUTER</text>
    <!-- Middle Pane (With Hole) -->
    <rect x="260" y="50" width="140" height="620" rx="20" fill="#0F766E" stroke="#2DD4BF" stroke-width="5"/>
    <circle cx="330" cy="460" r="16" fill="#F59E0B" stroke="#FFFFFF" stroke-width="3"/>
    <text x="260" y="730" fill="#2DD4BF" font-size="24" font-weight="800">2. MIDDLE</text>
    <!-- Inner Pane (Scratch Guard) -->
    <rect x="520" y="50" width="120" height="620" rx="20" fill="#334155" stroke="#94A3B8" stroke-width="4"/>
    <text x="510" y="730" fill="#94A3B8" font-size="24" font-weight="800">3. INNER</text>
  </g>
"""
PANELS.append(("win_02_panes_a.jpg", page_html(bg_stratosphere, s_win02a)))

# 02b: Structural Thickness vs Scratch Guard Comparison
s_win02b = """
  <g class="hud" transform="translate(140, 500)">
    <rect width="800" height="480" rx="28" fill="rgba(8,33,56,0.92)" stroke="#38BDF8" stroke-width="3"/>
    <text x="60" y="80" fill="#38BDF8" font-size="30" font-weight="900">3-PANE MULTI-LAYER DESIGN</text>
    <text x="60" y="140" fill="#F8FAFC" font-size="24">• Outer: 12mm Stretched Acrylic (Structural)</text>
    <text x="60" y="200" fill="#2DD4BF" font-size="24">• Middle: Redundant Pressure Backup (with Hole)</text>
    <text x="60" y="260" fill="#94A3B8" font-size="24">• Inner: Thin Plastic Scratch Guard</text>
  </g>
"""
PANELS.append(("win_02_panes_b.jpg", page_html(bg_stratosphere, s_win02b)))

# 03a: 35,000 Feet Cabin Pressure: 8 PSI Outward Push
s_win03a = """
  <g transform="translate(540, 800)">
    <!-- Window Glass Barrier -->
    <rect x="80" y="-350" width="40" height="700" rx="10" fill="#0284C7" stroke="#38BDF8" stroke-width="6"/>
    <!-- Outward Cabin Pressure Force Arrows (Red) -->
    <g filter="url(#neon)">
      <line x1="-320" y1="-200" x2="40" y2="-200" stroke="#EF4444" stroke-width="14"/>
      <polygon points="20,-220 20,-180 70,-200" fill="#EF4444"/>
      <line x1="-320" y1="0" x2="40" y2="0" stroke="#EF4444" stroke-width="16"/>
      <polygon points="20,-20 20,20 70,0" fill="#EF4444"/>
      <line x1="-320" y1="200" x2="40" y2="200" stroke="#EF4444" stroke-width="14"/>
      <polygon points="20,180 20,220 70,200" fill="#EF4444"/>
    </g>
    <!-- Label -->
    <text x="-260" y="-250" fill="#F87171" font-size="44" font-weight="900">8 PSI CABIN FORCE</text>
  </g>
"""
PANELS.append(("win_03_pressure_a.jpg", page_html(bg_stratosphere, s_win03a)))

# 03b: Vacuum Outside vs Pressurized Living Space
s_win03b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(8,33,56,0.92)" stroke="#EF4444" stroke-width="3"/>
    <text x="60" y="80" fill="#F87171" font-size="32" font-weight="900">ALTITUDE PRESSURE DIFFERENCE</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">Outside at 35,000 ft: 3.4 PSI (Extreme Vacuum)</text>
    <text x="60" y="190" fill="#38BDF8" font-size="24">Inside Cabin: 11.5 PSI (Pressurized Living Space)</text>
    <text x="60" y="250" fill="#FDE047" font-size="26" font-weight="800">Net Force = ~8 Pounds pushing on every square inch!</text>
  </g>
"""
PANELS.append(("win_03_pressure_b.jpg", page_html(bg_stratosphere, s_win03b)))

# 04a: Hole Lets Air Through: Outer Pane Takes 100% Load
s_win04a = """
  <g transform="translate(540, 800)">
    <!-- Outer Pane (Under Heavy Load) -->
    <rect x="180" y="-350" width="50" height="700" rx="12" fill="#0284C7" stroke="#38BDF8" stroke-width="6"/>
    <!-- Middle Pane (With Hole) -->
    <rect x="-80" y="-350" width="40" height="700" rx="10" fill="#0F766E" stroke="#2DD4BF" stroke-width="5"/>
    <circle cx="-60" cy="180" r="16" fill="#F59E0B" stroke="#FFFFFF" stroke-width="4"/>
    <!-- Cyan Airflow Passing through Hole -->
    <path d="M -240 180 L -60 180 L 160 180" stroke="#00F0FF" stroke-width="12" fill="none" stroke-linecap="round" filter="url(#neon)"/>
    <polygon points="140,165 140,195 180,180" fill="#00F0FF"/>
  </g>
"""
PANELS.append(("win_04_hole_load_a.jpg", page_html(bg_stratosphere, s_win04a)))

# 04b: Outer Pane = The Structural Shield
s_win04b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(8,33,56,0.92)" stroke="#38BDF8" stroke-width="3"/>
    <text x="60" y="80" fill="#38BDF8" font-size="32" font-weight="900">OUTER PANE CARRIES THE LOAD</text>
    <text x="60" y="140" fill="#94A3B8" font-size="24">Because pressure equalizes across the middle hole,</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">the gap behind the outer pane is at cabin pressure!</text>
    <text x="60" y="250" fill="#34D399" font-size="26" font-weight="800">Only the thick outer pane bears the load during normal flight.</text>
  </g>
"""
PANELS.append(("win_04_hole_load_b.jpg", page_html(bg_stratosphere, s_win04b)))

# 05a: Fail-Safe Redundancy (Outer cracks, middle holds)
s_win05a = """
  <g transform="translate(540, 800)">
    <!-- Outer Pane with Bright Red Lightning Fracture -->
    <rect x="180" y="-350" width="50" height="700" rx="12" fill="#082F49" stroke="#EF4444" stroke-width="6"/>
    <path d="M 205 -350 L 195 -120 L 215 40 L 190 180 L 210 350" stroke="#EF4444" stroke-width="6" fill="none" filter="url(#neon)"/>
    <!-- Middle Pane Holding Solid Emerald Green -->
    <rect x="-80" y="-350" width="50" height="700" rx="12" fill="#065F46" stroke="#10B981" stroke-width="8"/>
    <text x="-60" y="0" fill="#A7F3D0" font-size="24" font-weight="900">BACKUP HOLDS</text>
  </g>
"""
PANELS.append(("win_05_failsafe_a.jpg", page_html(bg_stratosphere, s_win05a)))

# 05b: 100% Fail-Safe Aviation Standard
s_win05b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(8,33,56,0.92)" stroke="#10B981" stroke-width="3"/>
    <text x="60" y="80" fill="#34D399" font-size="32" font-weight="900">FAIL-SAFE CERTIFICATION</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">If the outer pane fails completely,</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">the middle pane can hold 1.5× full cabin pressure.</text>
    <text x="60" y="250" fill="#6EE7B7" font-size="26" font-weight="800">You are protected by double redundancy.</text>
  </g>
"""
PANELS.append(("win_05_failsafe_b.jpg", page_html(bg_stratosphere, s_win05b)))

# 06a: Inner Scratch Guard
s_win06a = """
  <g transform="translate(540, 800)">
    <!-- Passenger Finger touching inner pane -->
    <ellipse cx="0" cy="0" rx="280" ry="380" fill="#1E293B" stroke="#64748B" stroke-width="8"/>
    <!-- Fingerprints / scratch line on plastic -->
    <path d="M -80 -60 Q -20 -10 40 -80" stroke="rgba(255,255,255,0.4)" stroke-width="4" fill="none"/>
    <circle cx="20" cy="40" r="30" fill="rgba(255,255,255,0.2)"/>
  </g>
"""
PANELS.append(("win_06_scratch_a.jpg", page_html(bg_stratosphere, s_win06a)))

# 06b: Disposable Scratch Protection Shield
s_win06b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(8,33,56,0.92)" stroke="#94A3B8" stroke-width="3"/>
    <text x="60" y="80" fill="#F1F5F9" font-size="32" font-weight="900">SCRATCH GUARD PANE</text>
    <text x="60" y="140" fill="#94A3B8" font-size="24">The pane you can physically touch is cheap plastic.</text>
    <text x="60" y="190" fill="#94A3B8" font-size="24">It protects the expensive optical-grade acrylics</text>
    <text x="60" y="250" fill="#38BDF8" font-size="26" font-weight="800">from fingernails, toys, and accidental scratches.</text>
  </g>
"""
PANELS.append(("win_06_scratch_b.jpg", page_html(bg_stratosphere, s_win06b)))

# 07a: Moisture Bleeding & Frost Dot Close-up
s_win07a = """
  <g transform="translate(540, 800)">
    <circle cx="0" cy="0" r="300" fill="#071726" stroke="#22D3EE" stroke-width="6"/>
    <!-- Breather Hole in Center -->
    <circle cx="0" cy="0" r="28" fill="#000000" stroke="#F59E0B" stroke-width="6"/>
    <!-- Frost Ice Crystals Formed around hole -->
    for(let a=0; a<16; a++) {
      <circle cx="{Math.cos(a*Math.PI/8)*90}" cy="{Math.sin(a*Math.PI/8)*90}" r="12" fill="#E0F2FE"/>
    }
  </g>
"""
PANELS.append(("win_07_moisture_a.jpg", page_html(bg_stratosphere, s_win07a)))

# 07b: Anti-Fogging Mechanism Explanation
s_win07b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(8,33,56,0.92)" stroke="#22D3EE" stroke-width="3"/>
    <text x="60" y="80" fill="#38BDF8" font-size="32" font-weight="900">ANTI-FOGGING BLEED HOLE</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">Moisture naturally vents through the hole,</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">preventing the entire window from icing over.</text>
    <text x="60" y="250" fill="#FDE047" font-size="26" font-weight="800">That tiny frost ring is proof the system is working!</text>
  </g>
"""
PANELS.append(("win_07_moisture_b.jpg", page_html(bg_stratosphere, s_win07b)))

# 08a: De Havilland Comet 1950s Square Window Stress Cracks
s_win08a = """
  <g transform="translate(540, 800)">
    <!-- Square Window Frame with Red Stress Corner Vectors -->
    <rect x="-240" y="-240" width="480" height="480" rx="0" fill="#1E1E24" stroke="#EF4444" stroke-width="10"/>
    <!-- Stress Concentration Cracks shooting out from 90° sharp corners -->
    <g filter="url(#neon)">
      <line x1="-240" y1="-240" x2="-380" y2="-380" stroke="#EF4444" stroke-width="12"/>
      <line x1="240" y1="-240" x2="380" y2="-380" stroke="#EF4444" stroke-width="12"/>
      <line x1="240" y1="240" x2="380" y2="380" stroke="#EF4444" stroke-width="12"/>
      <line x1="-240" y1="240" x2="-380" y2="380" stroke="#EF4444" stroke-width="12"/>
    </g>
    <text x="-160" y="20" fill="#EF4444" font-size="36" font-weight="900">SQUARE = CRACK</text>
  </g>
"""
PANELS.append(("win_08_comet_a.jpg", page_html(bg_stratosphere, s_win08a)))

# 08b: Modern Smooth Oval Distributing Stress Evenly
s_win08b = """
  <g transform="translate(540, 800)">
    <!-- Modern Smooth Oval Window -->
    <ellipse cx="0" cy="0" rx="240" ry="340" fill="#0E2A3B" stroke="#10B981" stroke-width="10"/>
    <!-- Smooth Green Stress Distribution Rings -->
    <ellipse cx="0" cy="0" rx="280" ry="380" fill="none" stroke="#34D399" stroke-width="6" stroke-dasharray="16,12" filter="url(#neon)"/>
    <text x="-160" y="20" fill="#34D399" font-size="36" font-weight="900">ROUND = SAFE</text>
  </g>
"""
PANELS.append(("win_08_comet_b.jpg", page_html(bg_stratosphere, s_win08b)))

# 09a: Window Mystery End Card
s_win09a = """
  <g transform="translate(540, 750)">
    <ellipse cx="0" cy="0" rx="280" ry="380" fill="#0B2433" stroke="#22D3EE" stroke-width="8"/>
    <circle cx="0" cy="180" r="22" fill="#F59E0B" stroke="#FFFFFF" stroke-width="4"/>
  </g>
  <g class="hud" transform="translate(240, 1100)">
    <rect width="600" height="110" rx="24" fill="#0284C7" stroke="#FFFFFF" stroke-width="3"/>
    <text x="140" y="68" fill="#FFFFFF" font-size="34" font-weight="900" letter-spacing="2">FOLLOW FOR MORE</text>
  </g>
"""
PANELS.append(("win_09_outro_a.jpg", page_html(bg_stratosphere, s_win09a)))

# 09b: View from Airplane Window at Cruising Altitude
s_win09b = """
  <!-- Looking Out Window onto Sunset Wing & Jet Engine -->
  <g transform="translate(540, 850)">
    <ellipse cx="0" cy="0" rx="420" ry="580" fill="#071726" stroke="#334155" stroke-width="20"/>
    <circle cx="150" cy="80" r="280" fill="url(#sun-gold)"/>
    <path d="M -300 200 L 250 -50 L 320 0 L -180 320 Z" fill="#64748B"/>
  </g>
"""
PANELS.append(("win_09_outro_b.jpg", page_html(bg_stratosphere, s_win09b)))


# ==================== VIDEO 3: BIRD ELECTROCUTION (18 SHOTS) ====================
# 01a: Bird Perched on High-Voltage Line with Electric Corona
s_b01a = """
  <circle cx="540" cy="700" r="320" fill="url(#glow-yellow)"/>
  <!-- High Voltage Transmission Cable -->
  <line x1="80" y1="720" x2="1000" y2="720" stroke="#FACC15" stroke-width="18" filter="url(#neon)"/>
  <!-- Bird Silhouette -->
  <g transform="translate(540, 620)">
    <ellipse cx="0" cy="0" rx="90" ry="60" fill="#D97706" stroke="#FEF08A" stroke-width="4"/>
    <circle cx="65" cy="-25" r="32" fill="#B45309" stroke="#FEF08A" stroke-width="4"/>
    <polygon points="90,-25 125,-20 90,-10" fill="#FBBF24"/>
    <!-- Feet clutching cable -->
    <line x1="-30" y1="50" x2="-30" y2="100" stroke="#B45309" stroke-width="8"/>
    <line x1="20" y1="50" x2="20" y2="100" stroke="#B45309" stroke-width="8"/>
  </g>
  <g class="hud" transform="translate(620, 360)">
    <rect width="360" height="90" rx="20" fill="rgba(20,15,10,0.9)" stroke="#FACC15" stroke-width="3"/>
    <text x="30" y="42" fill="#FEF08A" font-size="26" font-weight="900">100,000 VOLTS</text>
    <text x="30" y="68" fill="#F8FAFC" font-size="18">Zero Harm to Bird</text>
  </g>
"""
PANELS.append(("bird_01_hook_a.jpg", page_html(bg_electric, s_b01a)))

# 01b: 100,000 Volt Transmission Tower
s_b01b = """
  <!-- Giant Steel Lattice Transmission Pylon -->
  <g transform="translate(540, 750)">
    <path d="M -60 -450 L 60 -450 L 180 500 L -180 500 Z" fill="#1E293B" stroke="#94A3B8" stroke-width="6"/>
    <!-- Crossarms -->
    <line x1="-380" y1="-280" x2="380" y2="-280" stroke="#94A3B8" stroke-width="12"/>
    <line x1="-480" y1="-100" x2="480" y2="-100" stroke="#94A3B8" stroke-width="14"/>
  </g>
"""
PANELS.append(("bird_01_hook_b.jpg", page_html(bg_electric, s_b01b)))

# 02a: Water Downhill Analogy (Voltage Difference)
s_b02a = """
  <!-- Steeper slope with rushing water stream -->
  <g transform="translate(140, 520)">
    <polygon points="60,100 740,420 740,500 60,180" fill="#0284C7" stroke="#38BDF8" stroke-width="6"/>
    <!-- Flow arrows -->
    <line x1="200" y1="180" x2="360" y2="260" stroke="#FFFFFF" stroke-width="10"/>
    <line x1="420" y1="290" x2="580" y2="370" stroke="#FFFFFF" stroke-width="10"/>
    <text x="80" y="60" fill="#38BDF8" font-size="32" font-weight="900">SLOPE = VOLTAGE DIFFERENCE = FLOW</text>
  </g>
"""
PANELS.append(("bird_02_voltage_a.jpg", page_html(bg_electric, s_b02a)))

# 02b: Flat Surface = Zero Flow
s_b02b = """
  <!-- Flat horizontal pipe with zero water flow -->
  <g transform="translate(140, 520)">
    <rect x="60" y="240" width="680" height="120" rx="16" fill="rgba(100,116,139,0.3)" stroke="#94A3B8" stroke-width="6"/>
    <circle cx="400" cy="300" r="30" fill="#EF4444"/>
    <text x="80" y="160" fill="#F87171" font-size="32" font-weight="900">NO SLOPE = NO DIFFERENCE = NO CURRENT</text>
  </g>
"""
PANELS.append(("bird_02_voltage_b.jpg", page_html(bg_electric, s_b02b)))

# 03a: Both Feet on Same Wire: Foot 1 = 100kV, Foot 2 = 100kV
s_b03a = """
  <g transform="translate(540, 800)">
    <!-- Main Transmission Cable -->
    <line x1="-420" y1="60" x2="420" y2="60" stroke="#FACC15" stroke-width="20" filter="url(#neon)"/>
    <!-- Left Leg and Claw -->
    <line x1="-120" y1="-140" x2="-120" y2="60" stroke="#B45309" stroke-width="12"/>
    <circle cx="-120" cy="60" r="26" fill="#FBBF24" stroke="#FFFFFF" stroke-width="5"/>
    <text x="-190" y="130" fill="#FEF08A" font-size="28" font-weight="900">100,000 V</text>
    <!-- Right Leg and Claw -->
    <line x1="120" y1="-140" x2="120" y2="60" stroke="#B45309" stroke-width="12"/>
    <circle cx="120" cy="60" r="26" fill="#FBBF24" stroke="#FFFFFF" stroke-width="5"/>
    <text x="50" y="130" fill="#FEF08A" font-size="28" font-weight="900">100,000 V</text>
  </g>
"""
PANELS.append(("bird_03_same_wire_a.jpg", page_html(bg_electric, s_b03a)))

# 03b: Zero Voltage Potential Difference (ΔV = 0)
s_b03b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(24,18,12,0.92)" stroke="#10B981" stroke-width="3"/>
    <text x="60" y="80" fill="#34D399" font-size="34" font-weight="900">VOLTAGE POTENTIAL: ΔV = 0</text>
    <text x="60" y="150" fill="#E2E8F0" font-size="26">Left Foot: 100,000 Volts</text>
    <text x="60" y="200" fill="#E2E8F0" font-size="26">Right Foot: 100,000 Volts</text>
    <text x="60" y="270" fill="#FACC15" font-size="32" font-weight="900">100,000 - 100,000 = 0 VOLTS DIFFERENTIAL</text>
    <text x="60" y="330" fill="#34D399" font-size="24">Without voltage difference, electricity cannot move!</text>
  </g>
"""
PANELS.append(("bird_03_same_wire_b.jpg", page_html(bg_electric, s_b03b)))

# 04a: Path of Least Resistance (Copper/Aluminum vs Flesh)
s_b04a = """
  <g transform="translate(540, 800)">
    <!-- Low Resistance Cable Line -->
    <line x1="-420" y1="80" x2="420" y2="80" stroke="#10B981" stroke-width="22" filter="url(#neon)"/>
    <!-- Bypassed High-Resistance Bird Body -->
    <path d="M -160 80 Q 0 -160 160 80" stroke="#EF4444" stroke-width="8" fill="none" stroke-dasharray="14,10"/>
    <text x="-120" y="-80" fill="#F87171" font-size="26" font-weight="900">HIGH RESISTANCE (FLESH)</text>
    <text x="-180" y="160" fill="#34D399" font-size="28" font-weight="900">LOW RESISTANCE (ALUMINUM WIRE)</text>
  </g>
"""
PANELS.append(("bird_04_resistance_a.jpg", page_html(bg_electric, s_b04a)))

# 04b: Ohm's Law Current Distribution
s_b04b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(24,18,12,0.92)" stroke="#FACC15" stroke-width="3"/>
    <text x="60" y="80" fill="#FACC15" font-size="32" font-weight="900">OHM'S LAW (I = V / R)</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">Aluminum Wire Resistance: ~0.00001 Ohms</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">Bird Body Resistance: ~10,000 Ohms</text>
    <text x="60" y="260" fill="#34D399" font-size="26" font-weight="800">99.99999% of electricity rushes through the wire!</text>
  </g>
"""
PANELS.append(("bird_04_resistance_b.jpg", page_html(bg_electric, s_b04b)))

# 05a: No Ground Connection
s_b05a = """
  <!-- Bird Perched High with Giant Air Insulator Gap to Earth -->
  <g transform="translate(540, 680)">
    <line x1="-420" y1="0" x2="420" y2="0" stroke="#FACC15" stroke-width="14"/>
    <circle cx="0" cy="-45" r="40" fill="#D97706"/>
    <!-- Huge Air Gap -->
    <line x1="0" y1="60" x2="0" y2="480" stroke="rgba(255,255,255,0.2)" stroke-width="6" stroke-dasharray="14,14"/>
    <!-- Ground / Earth Layer Below -->
    <rect x="-420" y="500" width="840" height="100" rx="16" fill="#3E2413" stroke="#78350F" stroke-width="4"/>
    <text x="-120" y="560" fill="#D97706" font-size="28" font-weight="900">GROUND (0V)</text>
  </g>
"""
PANELS.append(("bird_05_ground_a.jpg", page_html(bg_electric, s_b05a)))

# 05b: Open Circuit = Zero Current Flow
s_b05b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(24,18,12,0.92)" stroke="#38BDF8" stroke-width="3"/>
    <text x="60" y="80" fill="#38BDF8" font-size="32" font-weight="900">THE OPEN CIRCUIT</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">The bird is charged to 100,000 volts,</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">but because it has NO connection to the ground (0V),</text>
    <text x="60" y="250" fill="#FDE047" font-size="26" font-weight="800">there is nowhere for the electricity to go!</text>
  </g>
"""
PANELS.append(("bird_05_ground_b.jpg", page_html(bg_electric, s_b05b)))

# 06a: Big Bird Eagle Wingspan Bridging Two Lines (Short Circuit Flash!)
s_b06a = """
  <circle cx="540" cy="800" r="380" fill="url(#glow-red)"/>
  <!-- Two Parallel Lines -->
  <line x1="80" y1="550" x2="1000" y2="550" stroke="#EF4444" stroke-width="16" filter="url(#neon)"/>
  <line x1="80" y1="1050" x2="1000" y2="1050" stroke="#EF4444" stroke-width="16" filter="url(#neon)"/>
  <!-- Eagle with 2m Outstretched Wings touching BOTH lines -->
  <g transform="translate(540, 800)">
    <line x1="-360" y1="-250" x2="0" y2="0" stroke="#EF4444" stroke-width="16"/>
    <line x1="360" y1="250" x2="0" y2="0" stroke="#EF4444" stroke-width="16"/>
    <!-- Electric Explosive Arc Flash in Center -->
    <circle cx="0" cy="0" r="120" fill="#FEF08A" stroke="#EF4444" stroke-width="10" filter="url(#neon)"/>
  </g>
"""
PANELS.append(("bird_06_danger_a.jpg", page_html(bg_electric, s_b06a)))

# 06b: Two Points of Contact = Fatal Current
s_b06b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(24,18,12,0.92)" stroke="#EF4444" stroke-width="3"/>
    <text x="60" y="80" fill="#F87171" font-size="34" font-weight="900">TWO POINTS = INSTANT DANGER</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">When wingtip touches Phase A and other touches Phase B,</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">or touches a grounded metal pole:</text>
    <text x="60" y="260" fill="#F87171" font-size="26" font-weight="900">A massive multi-thousand amp short circuit fires!</text>
  </g>
"""
PANELS.append(("bird_06_danger_b.jpg", page_html(bg_electric, s_b06b)))

# 07a: Utility Pole 1.5m Safe Separation Diagram
s_b07a = """
  <!-- Crossarm with 1.5 Meter Safe Spacing -->
  <g transform="translate(540, 800)">
    <rect x="-420" y="-30" width="840" height="60" rx="12" fill="#334155" stroke="#94A3B8" stroke-width="4"/>
    <!-- Line 1 and Line 2 Insulators -->
    <circle cx="-320" cy="-30" r="35" fill="#FACC15" stroke="#FFFFFF" stroke-width="6"/>
    <circle cx="320" cy="-30" r="35" fill="#FACC15" stroke="#FFFFFF" stroke-width="6"/>
    <!-- Double-ended dimension line -->
    <line x1="-320" y1="-140" x2="320" y2="-140" stroke="#10B981" stroke-width="8"/>
    <polygon points="-300,-155 -300,-125 -320,-140" fill="#10B981"/>
    <polygon points="300,-155 300,-125 320,-140" fill="#10B981"/>
    <text x="-120" y="-170" fill="#34D399" font-size="36" font-weight="900">1.5 METERS</text>
  </g>
"""
PANELS.append(("bird_07_spacing_a.jpg", page_html(bg_electric, s_b07a)))

# 07b: Eagle Safe Standoff Protection
s_b07b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(24,18,12,0.92)" stroke="#10B981" stroke-width="3"/>
    <text x="60" y="80" fill="#34D399" font-size="32" font-weight="900">ENGINEERING SAFE SPACING</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">Power companies space transmission wires</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">at least 1.5m (60 inches) apart so large raptors</text>
    <text x="60" y="250" fill="#FDE047" font-size="26" font-weight="800">cannot bridge adjacent phases with their wings.</text>
  </g>
"""
PANELS.append(("bird_07_spacing_b.jpg", page_html(bg_electric, s_b07b)))

# 08a: Lineman in Faraday Suit from Helicopter
s_b08a = """
  <!-- Lineman working on live 500kV line in Conductive Suit -->
  <g transform="translate(540, 750)">
    <line x1="-420" y1="120" x2="420" y2="120" stroke="#FACC15" stroke-width="18" filter="url(#neon)"/>
    <!-- Lineman Silhouette in Silver/Gold Mesh -->
    <circle cx="0" cy="-60" r="50" fill="#CBD5E1" stroke="#FACC15" stroke-width="6"/>
    <rect x="-60" y="0" width="120" height="180" rx="30" fill="#64748B" stroke="#FACC15" stroke-width="6"/>
    <!-- Golden Bonding Wand connecting to Wire -->
    <line x1="50" y1="80" x2="160" y2="120" stroke="#FEF08A" stroke-width="12" stroke-linecap="round"/>
  </g>
"""
PANELS.append(("bird_08_linemen_a.jpg", page_html(bg_electric, s_b08a)))

# 08b: The Faraday Cage Effect
s_b08b = """
  <g class="hud" transform="translate(140, 520)">
    <rect width="800" height="460" rx="28" fill="rgba(24,18,12,0.92)" stroke="#FACC15" stroke-width="3"/>
    <text x="60" y="80" fill="#FACC15" font-size="32" font-weight="900">THE FARADAY SUIT</text>
    <text x="60" y="140" fill="#E2E8F0" font-size="24">Woven with stainless steel micro-fibers,</text>
    <text x="60" y="190" fill="#E2E8F0" font-size="24">the suit brings the lineman to the same potential.</text>
    <text x="60" y="250" fill="#34D399" font-size="26" font-weight="800">No voltage difference = completely safe on 500kV!</text>
  </g>
"""
PANELS.append(("bird_08_linemen_b.jpg", page_html(bg_electric, s_b08b)))

# 09a: High Voltage Safety End Card
s_b09a = """
  <g transform="translate(540, 700)">
    <polygon points="0,-220 240,180 -240,180" fill="#FACC15" stroke="#000000" stroke-width="10"/>
    <polygon points="10,-120 -50,20 0,20 -30,120 50,-20 0,-20" fill="#000000"/>
  </g>
  <g class="hud" transform="translate(240, 1080)">
    <rect width="600" height="110" rx="24" fill="#EAB308" stroke="#FFFFFF" stroke-width="3"/>
    <text x="140" y="68" fill="#000000" font-size="34" font-weight="900" letter-spacing="2">FOLLOW FOR MORE</text>
  </g>
"""
PANELS.append(("bird_09_outro_a.jpg", page_html(bg_electric, s_b09a)))

# 09b: Cinematic Power Line Sunset
s_b09b = """
  <circle cx="540" cy="950" r="480" fill="url(#sun-gold)"/>
  <path d="M 0 1150 Q 540 1000 1080 1150 L 1080 1920 L 0 1920 Z" fill="#0B0E14"/>
  <!-- Birds flying off transmission wire into sunset -->
  <line x1="80" y1="650" x2="1000" y2="650" stroke="#FACC15" stroke-width="8"/>
  <path d="M 400 520 Q 420 500 440 520 Q 460 500 480 520" stroke="#0B0E14" stroke-width="6" fill="none"/>
  <path d="M 520 480 Q 540 460 560 480 Q 580 460 600 480" stroke="#0B0E14" stroke-width="6" fill="none"/>
"""
PANELS.append(("bird_09_outro_b.jpg", page_html(bg_electric, s_b09b)))


def main():
    print(f"\n--- Rendering 54 Rich Kurzgesagt-Grade Editorial Panels with Playwright ---")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        for fname, html in PANELS:
            out_file = artifact_dir / fname
            page.set_content(html, wait_until="networkidle")
            page.screenshot(path=str(out_file), type="jpeg", quality=95)
            print(f"  ✓ Rendered: {out_file.name}")
        browser.close()
    print(f"\nAll {len(PANELS)} rich editorial panels successfully rendered!")


if __name__ == "__main__":
    main()
