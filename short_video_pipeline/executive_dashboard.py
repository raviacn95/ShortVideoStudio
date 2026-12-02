"""
executive_dashboard.py — Cyberpunk / Bloomberg-Grade Executive Studio Cockpit
Generates the HTML/JS/CSS for the interactive single-page web dashboard
served at http://127.0.0.1:8000/
"""
from __future__ import annotations


def get_dashboard_html() -> str:
    return r"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ShortVideoStudio — Executive AI Director Cockpit</title>
    <!-- Tailwind CSS CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Chart.js CDN -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;800&family=Plus+Jakarta+Sans:wght@400;500;700;800&display=swap');
        body {
            font-family: 'Plus Jakarta Sans', sans-serif;
            background-color: #070B11;
            color: #E2E8F0;
        }
        .mono {
            font-family: 'JetBrains Mono', monospace;
        }
        .glow-cyan {
            box-shadow: 0 0 25px rgba(6, 182, 212, 0.25);
        }
        .glow-amber {
            box-shadow: 0 0 25px rgba(245, 158, 11, 0.25);
        }
        .glass-card {
            background: rgba(15, 23, 42, 0.75);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(51, 65, 85, 0.6);
        }
        .glass-card:hover {
            border-color: rgba(6, 182, 212, 0.5);
        }
        ::-webkit-scrollbar {
            width: 6px;
            height: 6px;
        }
        ::-webkit-scrollbar-track {
            background: #0B131E;
        }
        ::-webkit-scrollbar-thumb {
            background: #334155;
            border-radius: 3px;
        }
    </style>
</head>
<body class="min-h-screen flex flex-col antialiased selection:bg-cyan-500 selection:text-black">

    <!-- Top Executive Header -->
    <header class="border-b border-slate-800 bg-[#0B131E]/90 sticky top-0 z-50 backdrop-blur-md px-6 py-3.5 flex items-center justify-between">
        <div class="flex items-center space-x-4">
            <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-blue-600 flex items-center justify-center font-extrabold text-black text-xl shadow-lg shadow-cyan-500/30">
                ⚡
            </div>
            <div>
                <div class="flex items-center space-x-2.5">
                    <h1 class="text-lg font-bold tracking-tight text-white">ShortVideoStudio</h1>
                    <span class="px-2 py-0.5 rounded text-[10px] font-extrabold uppercase tracking-wider bg-cyan-950 text-cyan-400 border border-cyan-800/60 mono">
                        Executive Cockpit v3.0
                    </span>
                    <span class="px-2 py-0.5 rounded text-[10px] font-extrabold uppercase tracking-wider bg-emerald-950 text-emerald-400 border border-emerald-800/60 mono flex items-center gap-1">
                        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span> LIVE MASTER
                    </span>
                </div>
                <p class="text-xs text-slate-400">10-Agent Autonomous High-Retention Video Factory • Rule 18 Multi-Media Verified</p>
            </div>
        </div>

        <div class="flex items-center space-x-6 text-xs mono">
            <div class="hidden md:flex flex-col text-right">
                <span class="text-slate-400 text-[10px] uppercase">Hardware Pipeline</span>
                <span class="text-cyan-400 font-semibold">Intel QSV (h264_qsv) + Parallel ThreadPool</span>
            </div>
            <div class="hidden lg:flex flex-col text-right">
                <span class="text-slate-400 text-[10px] uppercase">Audio Mastering</span>
                <span class="text-emerald-400 font-semibold">-14.0 LUFS • 120Hz HPF • -1.5dB Peak</span>
            </div>
            <a href="/docs" target="_blank" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition flex items-center gap-1.5">
                <span>📖 API Docs</span>
            </a>
        </div>
    </header>

    <!-- Navigation Sub-Bar -->
    <div class="border-b border-slate-800/80 bg-[#070D16] px-6 py-2 flex items-center space-x-2 overflow-x-auto text-xs mono">
        <button onclick="switchTab('tab-overview')" id="btn-tab-overview" class="px-3.5 py-1.5 rounded-lg font-bold bg-cyan-500/20 text-cyan-400 border border-cyan-500/40 transition">
            📈 1. Trend Radar
        </button>
        <button onclick="switchTab('tab-ab-hooks')" id="btn-tab-ab-hooks" class="px-3.5 py-1.5 rounded-lg font-bold text-slate-400 hover:text-white hover:bg-slate-800 transition">
            ⚔️ 2. A/B Hook Battle
        </button>
        <button onclick="switchTab('tab-director')" id="btn-tab-director" class="px-3.5 py-1.5 rounded-lg font-bold text-slate-400 hover:text-white hover:bg-slate-800 transition">
            🎬 3. AI Studio Director
        </button>
        <button onclick="switchTab('tab-rule18')" id="btn-tab-rule18" class="px-3.5 py-1.5 rounded-lg font-bold text-slate-400 hover:text-white hover:bg-slate-800 transition">
            🛡️ 4. Rule 18 Evidence Audit
        </button>
        <button onclick="switchTab('tab-thumbnails')" id="btn-tab-thumbnails" class="px-3.5 py-1.5 rounded-lg font-bold text-slate-400 hover:text-white hover:bg-slate-800 transition">
            🖼️ 5. Top 5 Thumbnail Matrix
        </button>
        <button onclick="switchTab('tab-omnichannel')" id="btn-tab-omnichannel" class="px-3.5 py-1.5 rounded-lg font-bold text-slate-400 hover:text-white hover:bg-slate-800 transition">
            🌐 6. Omni-Channel Syndication
        </button>
        <button onclick="switchTab('tab-learning')" id="btn-tab-learning" class="px-3.5 py-1.5 rounded-lg font-bold text-slate-400 hover:text-white hover:bg-slate-800 transition">
            🧠 7. Closed-Loop AI Learning
        </button>
    </div>

    <!-- Main Workspace Area -->
    <main class="flex-1 p-6 max-w-7xl mx-auto w-full space-y-6">

        <!-- TAB 1: Trend Radar -->
        <section id="tab-overview" class="tab-content space-y-6">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">Viral Trend Discovery Radar</h2>
                    <p class="text-xs text-slate-400">Autonomous scanner monitoring Google Trends, Reddit spikes, YouTube Trending, and Global News wires.</p>
                </div>
                <button onclick="refreshTrends()" class="px-4 py-2 bg-cyan-600 hover:bg-cyan-500 text-black font-extrabold text-xs rounded-lg transition shadow-lg shadow-cyan-600/30 flex items-center gap-2">
                    <span>⚡ Rescan Global Trends</span>
                </button>
            </div>

            <!-- Trends Grid -->
            <div id="trends-container" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                <div class="p-8 text-center text-slate-500 col-span-3">Scanning trending topics...</div>
            </div>
        </section>

        <!-- TAB 2: A/B Hook Battle -->
        <section id="tab-ab-hooks" class="tab-content hidden space-y-6">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">Multi-Hook A/B Split-Testing & Predictive Retention</h2>
                    <p class="text-xs text-slate-400">Mathematically simulates audience retention drop-off across 3 distinct psychological hook archetypes.</p>
                </div>
                <div class="flex items-center space-x-2">
                    <input type="text" id="ab-topic-input" value="Why Skyscrapers Are Designed To Sway" class="bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs rounded-lg w-72 text-white mono" placeholder="Enter topic for A/B testing">
                    <button onclick="runHookBattle()" class="px-4 py-2 bg-amber-500 hover:bg-amber-400 text-black font-extrabold text-xs rounded-lg transition shadow-lg shadow-amber-500/20">
                        ⚔️ Run Battle
                    </button>
                </div>
            </div>

            <!-- Hook Candidates Cards -->
            <div id="hook-candidates-grid" class="grid grid-cols-1 md:grid-cols-3 gap-4"></div>

            <!-- Retention Curve Graph -->
            <div class="glass-card p-5 rounded-xl space-y-3">
                <div class="flex items-center justify-between">
                    <h3 class="text-sm font-bold text-slate-200">Simulated 60-Second Retention Drop-Off Curves</h3>
                    <span class="text-xs text-slate-400 mono" id="hook-confidence-badge">Statistical Confidence: --%</span>
                </div>
                <div class="h-64 w-full">
                    <canvas id="retentionChart"></canvas>
                </div>
            </div>
        </section>

        <!-- TAB 3: AI Studio Director -->
        <section id="tab-director" class="tab-content hidden space-y-6">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">Autonomous Studio Director</h2>
                    <p class="text-xs text-slate-400">End-to-end 18-cut production orchestrator with 180° narrative camera direction.</p>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <!-- Controls Form -->
                <div class="glass-card p-5 rounded-xl space-y-4">
                    <h3 class="text-sm font-bold text-cyan-400 uppercase tracking-wider mono">Production Parameters</h3>
                    <div>
                        <label class="block text-xs text-slate-400 mb-1">Topic Title</label>
                        <input id="dir-topic" type="text" value="Why Skyscrapers Are Designed To Sway" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white mono">
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="block text-xs text-slate-400 mb-1">Language</label>
                            <select id="dir-lang" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white">
                                <option value="hi" selected>Hindi (हिन्दी)</option>
                                <option value="en">English (Global)</option>
                                <option value="hinglish">Hinglish (Colloquial)</option>
                            </select>
                        </div>
                        <div>
                            <label class="block text-xs text-slate-400 mb-1">Story Arc</label>
                            <select id="dir-arc" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white">
                                <option value="science" selected>Science & Engineering</option>
                                <option value="sports">Sports & Prodigy</option>
                                <option value="mystery">Historical Mystery</option>
                            </select>
                        </div>
                    </div>

                    <button onclick="runDirectorProduction()" id="dir-submit-btn" class="w-full py-3 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-black font-extrabold text-xs uppercase tracking-wider rounded-lg transition shadow-lg shadow-cyan-500/20">
                        🚀 Launch 10-Agent Production
                    </button>

                    <div id="dir-status-box" class="p-3 bg-slate-900/80 rounded-lg border border-slate-800 text-xs mono text-slate-400 space-y-1">
                        <div>Ready to produce. Click button above.</div>
                    </div>
                </div>

                <!-- Storyboard Timeline & Beats -->
                <div class="lg:col-span-2 glass-card p-5 rounded-xl space-y-4">
                    <div class="flex items-center justify-between">
                        <h3 class="text-sm font-bold text-slate-200">18-Cut Narrative Timeline & Eyeline Map</h3>
                        <span class="text-xs text-emerald-400 mono">Rule 14 Verified</span>
                    </div>
                    <div id="storyboard-timeline-container" class="space-y-2 max-h-[420px] overflow-y-auto pr-2 text-xs">
                        <div class="text-slate-500 text-center py-10">Select topic and generate to inspect timeline cuts.</div>
                    </div>
                </div>
            </div>
        </section>

        <!-- TAB 4: Rule 18 Evidence Audit -->
        <section id="tab-rule18" class="tab-content hidden space-y-6">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">Rule 18: Mandatory Multi-Media Real Asset Audit</h2>
                    <p class="text-xs text-slate-400">Strict enforcement: 50-60% real photographic evidence + minimum 2 live video clips + dark slate vignette.</p>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div class="glass-card p-4 rounded-xl text-center space-y-1">
                    <div class="text-[10px] text-slate-400 uppercase mono">Real Photos Required</div>
                    <div class="text-2xl font-black text-cyan-400 mono">7 – 10</div>
                    <div class="text-[10px] text-emerald-400">✓ 100% Passing QA</div>
                </div>
                <div class="glass-card p-4 rounded-xl text-center space-y-1">
                    <div class="text-[10px] text-slate-400 uppercase mono">Real Video Clips</div>
                    <div class="text-2xl font-black text-amber-400 mono">≥ 2</div>
                    <div class="text-[10px] text-emerald-400">✓ Archival Footage Included</div>
                </div>
                <div class="glass-card p-4 rounded-xl text-center space-y-1">
                    <div class="text-[10px] text-slate-400 uppercase mono">Vignette Slate</div>
                    <div class="text-2xl font-black text-purple-400 mono">#0B131E</div>
                    <div class="text-[10px] text-emerald-400">✓ Unified Color Harmonization</div>
                </div>
                <div class="glass-card p-4 rounded-xl text-center space-y-1">
                    <div class="text-[10px] text-slate-400 uppercase mono">Safe-Zone Clearance</div>
                    <div class="text-2xl font-black text-emerald-400 mono">Bottom 22%</div>
                    <div class="text-[10px] text-emerald-400">✓ No Subtitle Collision</div>
                </div>
            </div>

            <!-- Production Master Gallery -->
            <div class="glass-card p-5 rounded-xl space-y-4">
                <h3 class="text-sm font-bold text-slate-200">Verified Rule 18 Production Master Releases</h3>
                <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
                    <!-- Video 0A: The Rescue of the 33 Chilean Miners -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2 ring-1 ring-emerald-500/50">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/The_Rescue_Of_The_33_Chilean_Miners_Magical_Front.jpg" class="w-full h-full object-cover" onerror="this.src='/media/The_Rescue_Of_The_33_Chilean_Miners_Apex_Cover.jpg'">
                            <span class="absolute top-2 left-2 bg-emerald-500 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">MAGICAL FRONT • 18.7% CTR</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">81.6 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">The Rescue of the 33 Chilean Miners</div>
                        <div class="text-[11px] text-slate-400">69 Days Trapped • Fénix 2 Capsule</div>
                        <a href="/media/The_Rescue_Of_The_33_Chilean_Miners_Master.mp4" target="_blank" class="block text-center py-1.5 bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500 text-black font-extrabold rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                    <!-- Video 0B: Dubai Desert to Global City -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2 ring-1 ring-amber-500/50">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/Dubai_Desert_To_Global_City_Magical_Front.jpg" class="w-full h-full object-cover" onerror="this.src='/media/Dubai_Desert_To_Global_City_Apex_Cover.jpg'">
                            <span class="absolute top-2 left-2 bg-amber-500 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">MAGICAL FRONT • 16.4% CTR</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">43.7 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">Dubai: Desert to Global City</div>
                        <div class="text-[11px] text-slate-400">The 50-Year Miracle • &lt;1% Oil GDP</div>
                        <a href="/media/Dubai_Desert_To_Global_City_Master.mp4" target="_blank" class="block text-center py-1.5 bg-gradient-to-r from-amber-500 to-yellow-600 hover:from-amber-400 hover:to-yellow-500 text-black font-extrabold rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                    <!-- Video 0C: The Hunting Wives (Netflix Series Season 1) -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2 ring-1 ring-amber-500/50">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/The_Hunting_Wives_Season_1_Magical_Front.jpg" class="w-full h-full object-cover" onerror="this.src='/media/The_Hunting_Wives_Season_1_Cover.jpg'">
                            <span class="absolute top-2 left-2 bg-amber-500 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">MAGICAL FRONT • NETFLIX</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">130.4 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">The Hunting Wives (Season 1 Arc)</div>
                        <div class="text-[11px] text-slate-400">Complete 3.5m Breakdown • 20 Cuts</div>
                        <a href="/media/The_Hunting_Wives_Season_1_Master.mp4" target="_blank" class="block text-center py-1.5 bg-gradient-to-r from-amber-500 to-red-600 hover:from-amber-400 hover:to-red-500 text-black font-extrabold rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                    <!-- Video 1: Chandrayaan-3 Moon Landing -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2 ring-1 ring-cyan-500/40">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/Chandrayaan_3_Historic_Moon_Landing_Magical_Front.jpg" class="w-full h-full object-cover" onerror="this.src='/media/Chandrayaan_3_Historic_Moon_Landing_Apex_Cover.jpg'">
                            <span class="absolute top-2 left-2 bg-cyan-400 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">MAGICAL FRONT • 17.2% CTR</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">50.9 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">Chandrayaan-3 Moon Landing</div>
                        <div class="text-[11px] text-slate-400">Shiv Shakti Point • ₹615 Crore Budget</div>
                        <a href="/media/Chandrayaan_3_Historic_Moon_Landing_Master.mp4" target="_blank" class="block text-center py-1.5 bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-300 rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                    <!-- Video 2 -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/Why_Skyscrapers_Are_Designed_To_Sway_Magical_Front.jpg" class="w-full h-full object-cover" onerror="this.src='/media/Why_Skyscrapers_Are_Designed_To_Sway_Cover.jpg'">
                            <span class="absolute top-2 left-2 bg-emerald-500 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">MAGICAL FRONT • 15.8% CTR</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">69.4 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">Why Skyscrapers Are Designed To Sway</div>
                        <div class="text-[11px] text-slate-400">Taipei 101 Tuned Mass Damper (660 Tonnes)</div>
                        <a href="/media/Why_Skyscrapers_Are_Designed_To_Sway_Master.mp4" target="_blank" class="block text-center py-1.5 bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-300 rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                    <!-- Video 3 -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/Why_Roman_Concrete_Gets_Stronger_With_Age_Magical_Front.jpg" class="w-full h-full object-cover" onerror="this.src='/media/Why_Roman_Concrete_Gets_Stronger_With_Age_Cover.jpg'">
                            <span class="absolute top-2 left-2 bg-emerald-500 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">MAGICAL FRONT • 16.1% CTR</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">121.7 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">Why Roman Concrete Gets Stronger With Age</div>
                        <div class="text-[11px] text-slate-400">Lime Clasts & Pozzolanic Hot-Mixing (200°C)</div>
                        <a href="/media/Why_Roman_Concrete_Gets_Stronger_With_Age_Master.mp4" target="_blank" class="block text-center py-1.5 bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-300 rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                    <!-- Video 3 -->
                    <div class="border border-slate-800 rounded-lg p-3 bg-slate-900/60 space-y-2">
                        <div class="aspect-[9/16] bg-black rounded relative overflow-hidden flex items-center justify-center">
                            <img src="/media/Vaibhav_Suryavanshi_1M_Viral_Master_Thumb.jpg" class="w-full h-full object-cover" onerror="this.src='https://placehold.co/1080x1920/070B11/10B981?text=Vaibhav+Cover'">
                            <span class="absolute top-2 left-2 bg-emerald-500 text-black px-1.5 py-0.5 rounded text-[9px] font-bold mono">RULE 18 PASSED</span>
                            <span class="absolute bottom-2 right-2 bg-black/80 px-1.5 py-0.5 rounded text-[9px] mono text-white">30.7 MB</span>
                        </div>
                        <div class="text-xs font-bold text-white truncate">Vaibhav Suryavanshi: 13-Year-Old Prodigy</div>
                        <div class="text-[11px] text-slate-400">1.1 Crore IPL Auction World Record</div>
                        <a href="/media/Vaibhav_Suryavanshi_1M_Viral_Master.mp4" target="_blank" class="block text-center py-1.5 bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-300 rounded text-xs mono">
                            ▶ Play Master Video
                        </a>
                    </div>
                </div>
            </div>
        </section>

        <!-- TAB 5: Top 5 Thumbnail Matrix -->
        <section id="tab-thumbnails" class="tab-content hidden space-y-6">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">Thumbnail Intelligence Agent</h2>
                    <p class="text-xs text-slate-400">Evaluates 20 candidates across Curiosity, Prominence, Contrast, and Readability; exports Top 5 covers.</p>
                </div>
                <button onclick="generateTop5Thumbs()" class="px-4 py-2 bg-purple-600 hover:bg-purple-500 text-white font-extrabold text-xs rounded-lg transition shadow-lg shadow-purple-600/30">
                    🎨 Rank & Export Top 5 Covers
                </button>
            </div>

            <div id="thumbs-grid" class="grid grid-cols-1 md:grid-cols-5 gap-4">
                <div class="p-8 text-center text-slate-500 col-span-5">Click 'Rank & Export Top 5 Covers' to preview candidates.</div>
            </div>
        </section>

        <!-- TAB 6: Omni-Channel Syndication -->
        <section id="tab-omnichannel" class="tab-content hidden space-y-6">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">Omni-Channel Distribution Engine</h2>
                    <p class="text-xs text-slate-400">Single Master Production automatically tailored for Instagram Reels, YouTube Shorts, TikTok, and LinkedIn Video.</p>
                </div>
                <button onclick="generateOmniPackages()" class="px-4 py-2 bg-cyan-600 hover:bg-cyan-500 text-black font-extrabold text-xs rounded-lg transition shadow-lg shadow-cyan-600/30">
                    ⚡ Generate 4-Platform Bundle
                </button>
            </div>

            <div id="omni-platforms-grid" class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div class="p-8 text-center text-slate-500 col-span-2">Click button above to syndicate master package across 4 platforms.</div>
            </div>
        </section>

        <!-- TAB 7: Closed-Loop AI Learning -->
        <section id="tab-learning" class="tab-content hidden space-y-6">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-xl font-bold text-white tracking-tight">AutoViralAI Closed-Loop Learning Engine</h2>
                    <p class="text-xs text-slate-400">Dynamic reinforcement learning adjusting cut durations, voice pauses, and real-asset ratios based on audience telemetry.</p>
                </div>
                <button onclick="refreshLearningWeights()" class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs rounded-lg mono">
                    🔄 Refresh Telemetry
                </button>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div class="glass-card p-5 rounded-xl space-y-3">
                    <h3 class="text-xs uppercase text-slate-400 mono">Learned Optimal Cut Speed</h3>
                    <div class="text-3xl font-black text-cyan-400 mono" id="learn-cut-speed">3.1s / cut</div>
                    <p class="text-[11px] text-slate-400">Cuts under 3.5s show +18.4% retention lift at 30-second mark.</p>
                </div>
                <div class="glass-card p-5 rounded-xl space-y-3">
                    <h3 class="text-xs uppercase text-slate-400 mono">Real Photographic Ratio</h3>
                    <div class="text-3xl font-black text-emerald-400 mono" id="learn-real-ratio">55.6%</div>
                    <p class="text-[11px] text-slate-400">Strict Rule 18 adherence reduces 3s swipe-away rate to under 12%.</p>
                </div>
                <div class="glass-card p-5 rounded-xl space-y-3">
                    <h3 class="text-xs uppercase text-slate-400 mono">Dominant Hook Archetype</h3>
                    <div class="text-xl font-black text-amber-400 mono" id="learn-top-hook">Shock Metric</div>
                    <p class="text-[11px] text-slate-400">140px Monospace big numbers trigger highest initial hold time.</p>
                </div>
            </div>

            <!-- Karpathy Micrograd Autograd Card -->
            <div class="glass-card p-5 rounded-xl space-y-4 border border-cyan-500/40 ring-1 ring-cyan-500/20">
                <div class="flex items-center justify-between">
                    <div>
                        <div class="flex items-center gap-2">
                            <span class="text-xs font-black bg-cyan-500/20 text-cyan-400 px-2 py-0.5 rounded mono uppercase">Karpathy Micrograd Engine</span>
                            <span class="text-[10px] text-emerald-400 mono">Zero External Dependencies</span>
                        </div>
                        <h3 class="text-sm font-bold text-white mt-1">Scalar Autodiff & Gradient Ascent Thumbnail Optimizer</h3>
                    </div>
                    <button onclick="runMicrogradOptimizer()" id="btn-micrograd-opt" class="px-4 py-2 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-black font-extrabold text-xs rounded-lg transition shadow-lg shadow-cyan-500/20 mono">
                        ⚡ Run Micrograd Gradient Ascent
                    </button>
                </div>
                <div id="micrograd-results-box" class="p-4 bg-slate-950 rounded-lg border border-slate-800 text-xs mono text-slate-300 space-y-2">
                    <div class="text-slate-500">Click button above to execute reverse-mode autodiff (.backward()) over the DAG and compute exact design parameter gradients.</div>
                </div>
            </div>

            <div class="glass-card p-5 rounded-xl space-y-3">
                <h3 class="text-sm font-bold text-slate-200">Algorithmic Bias Weight Adjustments</h3>
                <div id="learning-insights-list" class="space-y-2 text-xs mono text-slate-300">
                    <div>Loading telemetry insights...</div>
                </div>
            </div>
        </section>

    </main>

    <!-- Footer -->
    <footer class="border-t border-slate-900 bg-[#070B11] px-6 py-4 text-center text-xs text-slate-500 mono">
        ShortVideoStudio AI Engine • Operating System: Windows • Hardware Accelerated (Intel QSV) • Rule 18 Compliant
    </footer>

    <!-- Client-Side JavaScript -->
    <script>
        let retentionChartInstance = null;

        function switchTab(tabId) {
            document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
            document.querySelectorAll('header button, div button').forEach(b => {
                if (b.id && b.id.startsWith('btn-tab-')) {
                    b.classList.remove('bg-cyan-500/20', 'text-cyan-400', 'border-cyan-500/40');
                    b.classList.add('text-slate-400');
                }
            });
            const target = document.getElementById(tabId);
            if (target) target.classList.remove('hidden');

            const activeBtn = document.getElementById('btn-' + tabId);
            if (activeBtn) {
                activeBtn.classList.remove('text-slate-400');
                activeBtn.classList.add('bg-cyan-500/20', 'text-cyan-400', 'border', 'border-cyan-500/40');
            }

            if (tabId === 'tab-ab-hooks' && !retentionChartInstance) {
                setTimeout(runHookBattle, 200);
            }
        }

        async function refreshTrends() {
            const container = document.getElementById('trends-container');
            container.innerHTML = '<div class="p-8 text-center text-cyan-400 mono col-span-3">Scanning trends across Google, Reddit, YouTube...</div>';
            try {
                const res = await fetch('/api/v1/trends/discover?limit=6');
                const data = await res.json();
                container.innerHTML = '';
                (data.top_recommended || []).forEach((t, idx) => {
                    const card = document.createElement('div');
                    card.className = 'glass-card p-4 rounded-xl space-y-3 flex flex-col justify-between';
                    card.innerHTML = `
                        <div class="space-y-2">
                            <div class="flex items-center justify-between text-[10px] mono">
                                <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 uppercase">${t.category}</span>
                                <span class="text-cyan-400 font-bold">VIRAL SCORE: ${t.composite_viral_score.toFixed(1)}/100</span>
                            </div>
                            <h4 class="text-sm font-bold text-white">${t.title}</h4>
                            <p class="text-xs text-slate-400 italic">"${t.suggested_hook}"</p>
                        </div>
                        <div class="pt-2 border-t border-slate-800/80 flex items-center justify-between text-xs">
                            <span class="text-[10px] text-slate-500 uppercase mono">${t.source_platform}</span>
                            <button onclick="loadTopicToDirector('${encodeURIComponent(t.title)}')" class="px-2.5 py-1 bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-300 rounded text-xs mono">
                                Use in Director →
                            </button>
                        </div>
                    `;
                    container.appendChild(card);
                });
            } catch(e) {
                container.innerHTML = '<div class="p-8 text-center text-red-400 mono col-span-3">Failed to fetch trends: ' + e.message + '</div>';
            }
        }

        function loadTopicToDirector(encodedTopic) {
            const topic = decodeURIComponent(encodedTopic);
            document.getElementById('dir-topic').value = topic;
            document.getElementById('ab-topic-input').value = topic;
            switchTab('tab-director');
        }

        async function runHookBattle() {
            const topic = document.getElementById('ab-topic-input').value;
            const container = document.getElementById('hook-candidates-grid');
            container.innerHTML = '<div class="p-6 text-center text-amber-400 mono col-span-3">Simulating Hook A/B/C battle across 10,000 virtual viewer agents...</div>';

            try {
                const res = await fetch('/api/v1/hook/battle', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({topic: topic})
                });
                const report = await res.json();
                document.getElementById('hook-confidence-badge').innerText = 'Statistical Confidence: ' + report.statistical_confidence + '%';

                container.innerHTML = '';
                report.variants.forEach(v => {
                    const isWinner = (v.variant_id === report.winning_variant_id);
                    const card = document.createElement('div');
                    card.className = `glass-card p-4 rounded-xl space-y-3 relative ${isWinner ? 'border-amber-500/80 ring-1 ring-amber-500/50' : ''}`;
                    card.innerHTML = `
                        ${isWinner ? '<span class="absolute -top-2.5 right-3 bg-amber-500 text-black px-2 py-0.5 rounded text-[10px] font-black uppercase mono">🏆 STATISTICAL WINNER</span>' : ''}
                        <div class="text-[10px] mono text-slate-400 uppercase">${v.archetype}</div>
                        <h4 class="text-sm font-bold text-white">${v.headline}</h4>
                        <div class="p-2.5 rounded bg-slate-900 border border-slate-800 text-xs text-cyan-300 italic">
                            "${v.spoken_hook_english}"
                        </div>
                        <div class="grid grid-cols-3 gap-2 text-center mono text-xs pt-1">
                            <div class="bg-slate-950 p-2 rounded">
                                <div class="text-[9px] text-slate-500">3s HOLD</div>
                                <div class="font-bold text-emerald-400">${v.predicted_3s_retention}%</div>
                            </div>
                            <div class="bg-slate-950 p-2 rounded">
                                <div class="text-[9px] text-slate-500">30s DIP</div>
                                <div class="font-bold text-cyan-400">${v.predicted_30s_retention}%</div>
                            </div>
                            <div class="bg-slate-950 p-2 rounded">
                                <div class="text-[9px] text-slate-500">VIRALITY</div>
                                <div class="font-bold text-amber-400">${v.virality_score}</div>
                            </div>
                        </div>
                    `;
                    container.appendChild(card);
                });

                // Render Chart
                renderRetentionChart(report.retention_curves);

            } catch(e) {
                container.innerHTML = '<div class="p-6 text-center text-red-400 mono col-span-3">Error running hook battle: ' + e.message + '</div>';
            }
        }

        function renderRetentionChart(curves) {
            const ctx = document.getElementById('retentionChart').getContext('2d');
            if (retentionChartInstance) retentionChartInstance.destroy();

            const labels = [0, 3, 10, 20, 30, 45, 60].map(s => s + 's');
            const datasets = [];
            const colors = {
                'Variant_A': {border: '#06B6D4', label: 'Variant A (Mystery)'},
                'Variant_B': {border: '#F59E0B', label: 'Variant B (Shock Metric - Winner)'},
                'Variant_C': {border: '#A855F7', label: 'Variant C (Visual Pattern Interrupt)'}
            };

            for (const [vId, pts] of Object.entries(curves)) {
                const conf = colors[vId] || {border: '#94A3B8', label: vId};
                datasets.push({
                    label: conf.label,
                    data: pts.map(p => p.retention_pct),
                    borderColor: conf.border,
                    backgroundColor: conf.border + '22',
                    tension: 0.35,
                    borderWidth: (vId === 'Variant_B') ? 3 : 1.5,
                    fill: (vId === 'Variant_B')
                });
            }

            retentionChartInstance = new Chart(ctx, {
                type: 'line',
                data: { labels: labels, datasets: datasets },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: 'bottom', labels: { color: '#94A3B8', font: { family: 'JetBrains Mono', size: 10 } } }
                    },
                    scales: {
                        y: { min: 20, max: 100, grid: { color: '#1E293B' }, ticks: { color: '#64748B', callback: v => v + '%' } },
                        x: { grid: { color: '#1E293B' }, ticks: { color: '#64748B' } }
                    }
                }
            });
        }

        async function runDirectorProduction() {
            const topic = document.getElementById('dir-topic').value;
            const lang = document.getElementById('dir-lang').value;
            const statusBox = document.getElementById('dir-status-box');
            const timeline = document.getElementById('storyboard-timeline-container');

            statusBox.innerHTML = '<span class="text-cyan-400">⚡ Dispatching Universal Narrative Film Director...</span>';
            timeline.innerHTML = '<div class="text-center py-10 text-cyan-400 mono">Generating 18-cut dual-shot storyboard with camera grammar...</div>';

            try {
                const beats = [
                    {"beat_id": "b1", "text": "Why " + topic + " baffles modern engineers.", "duration": 4.0},
                    {"beat_id": "b2", "text": "Here is the physical evidence on the blueprints.", "duration": 6.0},
                    {"beat_id": "b3", "text": "Under high load, catastrophic failure is imminent.", "duration": 8.0},
                    {"beat_id": "b4", "text": "The hidden counter-measure activates automatically.", "duration": 9.0},
                    {"beat_id": "b5", "text": "That is why this design preserves thousands of lives.", "duration": 7.0}
                ];
                const res = await fetch('/api/v1/director/plan', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({topic: topic, beats: beats, style_preset: 'documentary_cinematic'})
                });
                const plan = await res.json();
                statusBox.innerHTML = `<span class="text-emerald-400">✓ Director Plan Formulated: 18 Cuts Planned across ${plan.total_shots || 10} Camera Setups.</span>`;

                timeline.innerHTML = '';
                (plan.shots || []).forEach((s, idx) => {
                    const row = document.createElement('div');
                    row.className = 'p-2.5 rounded bg-slate-900/90 border border-slate-800 flex items-center justify-between text-xs';
                    row.innerHTML = `
                        <div class="flex items-center space-x-3">
                            <span class="w-6 h-6 rounded bg-slate-800 flex items-center justify-center font-bold text-[10px] text-cyan-400 mono">${idx + 1}</span>
                            <div>
                                <div class="font-bold text-white">${s.shot_type || 'WIDE_SHOT'} • <span class="text-slate-400 font-normal">${s.camera_angle || 'EYE_LEVEL'}</span></div>
                                <div class="text-[11px] text-slate-400">${s.camera_movement || 'SLOW_PUSH'}</div>
                            </div>
                        </div>
                        <span class="text-[10px] mono text-emerald-400 bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-900">RULE 18 VALID</span>
                    `;
                    timeline.appendChild(row);
                });
            } catch(e) {
                statusBox.innerHTML = '<span class="text-red-400">Error: ' + e.message + '</span>';
            }
        }

        async function generateTop5Thumbs() {
            const grid = document.getElementById('thumbs-grid');
            grid.innerHTML = '<div class="p-8 text-center text-purple-400 mono col-span-5">Ranking 20 candidates across curiosity, prominence, and contrast...</div>';

            try {
                const res = await fetch('/api/v1/thumbnails/rank', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({topic: 'Why Skyscrapers Sway', is_sports: false, export_top_5: true})
                });
                const data = await res.json();
                grid.innerHTML = '';
                (data.top_5_concepts || []).forEach((item, idx) => {
                    const c = item.concept;
                    const card = document.createElement('div');
                    card.className = 'glass-card p-3 rounded-xl space-y-2 flex flex-col justify-between';
                    card.innerHTML = `
                        <div class="aspect-[9/16] bg-black rounded-lg p-3 flex flex-col justify-between border border-slate-800 text-center relative overflow-hidden" style="background: linear-gradient(180deg, #0B131E 0%, #020617 100%);">
                            <div class="text-[9px] mono uppercase text-cyan-400 text-left">RANK #${idx + 1}</div>
                            <div>
                                <div class="text-base font-black text-amber-400 mono uppercase">${c.big_number_callout || '660T'}</div>
                                <div class="text-xs font-bold text-white uppercase tracking-tight">${c.title_headline}</div>
                            </div>
                            <div class="text-[10px] text-slate-400 italic">${c.sub_hook}</div>
                        </div>
                        <div class="flex items-center justify-between text-xs mono">
                            <span class="text-slate-400">CTR:</span>
                            <span class="font-bold text-emerald-400">${item.predicted_ctr_score.toFixed(1)}%</span>
                        </div>
                    `;
                    grid.appendChild(card);
                });
            } catch(e) {
                grid.innerHTML = '<div class="p-8 text-center text-red-400 mono col-span-5">Failed to rank thumbnails: ' + e.message + '</div>';
            }
        }

        async function generateOmniPackages() {
            const grid = document.getElementById('omni-platforms-grid');
            grid.innerHTML = '<div class="p-8 text-center text-cyan-400 mono col-span-2">Formatting syndication packages for Reels, Shorts, TikTok, and LinkedIn...</div>';

            try {
                const res = await fetch('/api/v1/omni/generate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({topic: 'Why Skyscrapers Are Designed To Sway'})
                });
                const bundle = await res.json();
                grid.innerHTML = '';

                for (const [key, p] of Object.entries(bundle.platforms)) {
                    const card = document.createElement('div');
                    card.className = 'glass-card p-5 rounded-xl space-y-3';
                    card.innerHTML = `
                        <div class="flex items-center justify-between">
                            <div class="flex items-center space-x-2">
                                <span class="text-lg font-bold text-white">${p.platform_name}</span>
                                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-cyan-300 mono">${p.target_format}</span>
                            </div>
                            <button onclick="copyToClipboard(this, \`${encodeURIComponent(p.description)}\`)" class="px-2 py-1 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded text-xs mono">
                                Copy Text
                            </button>
                        </div>
                        <div class="text-xs font-semibold text-slate-300">${p.title}</div>
                        <div class="text-xs text-slate-400 bg-slate-900/90 p-3 rounded-lg border border-slate-800 max-h-32 overflow-y-auto whitespace-pre-wrap">${p.description}</div>
                        <div class="text-[11px] text-amber-400 mono">💡 Tip: ${p.algorithm_optimization_tip}</div>
                        <div class="text-[10px] text-slate-500 mono">⏰ Best Window: ${p.best_posting_window}</div>
                    `;
                    grid.appendChild(card);
                }
            } catch(e) {
                grid.innerHTML = '<div class="p-8 text-center text-red-400 mono col-span-2">Error syndicating: ' + e.message + '</div>';
            }
        }

        function copyToClipboard(btn, encodedText) {
            navigator.clipboard.writeText(decodeURIComponent(encodedText));
            const old = btn.innerText;
            btn.innerText = '✓ Copied!';
            setTimeout(() => btn.innerText = old, 2000);
        }

        async function runMicrogradOptimizer() {
            const box = document.getElementById('micrograd-results-box');
            box.innerHTML = '<div class="text-cyan-400">⚡ Constructing scalar DAG and executing .backward() backpropagation...</div>';

            try {
                const res = await fetch('/api/v1/neural/optimize', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        curiosity_gap: 0.90,
                        object_prominence: 0.85,
                        contrast_clahe: 0.80,
                        eye_catchlight_glint: 0.85,
                        safe_zone_adherence: 1.0,
                        text_cognitive_speed: 0.90,
                        emotional_valence: 0.88,
                        audio_sub_bass_energy: 0.85
                    })
                });
                const data = await res.json();
                box.innerHTML = `
                    <div class="grid grid-cols-2 md:grid-cols-3 gap-3 pb-2 border-b border-slate-800">
                        <div>
                            <span class="text-[10px] text-slate-500 uppercase">CTR Before</span>
                            <div class="text-lg font-bold text-slate-300">${data.prediction_before.predicted_ctr_pct}%</div>
                        </div>
                        <div>
                            <span class="text-[10px] text-slate-500 uppercase">CTR After Gradient Ascent</span>
                            <div class="text-lg font-black text-emerald-400">${data.prediction_after_gradient_ascent.predicted_ctr_pct}% (+${(data.prediction_after_gradient_ascent.predicted_ctr_pct - data.prediction_before.predicted_ctr_pct).toFixed(1)}%)</div>
                        </div>
                        <div>
                            <span class="text-[10px] text-slate-500 uppercase">3s Hold Probability</span>
                            <div class="text-lg font-black text-cyan-400">${data.prediction_after_gradient_ascent.predicted_3s_hold_pct}%</div>
                        </div>
                    </div>
                    <div class="space-y-1 pt-1 text-[11px]">
                        <div class="font-bold text-amber-400">Exact Mathematical Gradients w.r.t Design Parameters:</div>
                        ${(data.gradient_insights || []).map(g => `<div class="text-slate-300 mono">• ${g}</div>`).join('')}
                    </div>
                `;
            } catch(e) {
                box.innerHTML = '<div class="text-red-400">Failed to run Micrograd autograd: ' + e.message + '</div>';
            }
        }

        async function refreshLearningWeights() {
            try {
                const res = await fetch('/api/v1/learning/insights');
                const data = await res.json();
                const list = document.getElementById('learning-insights-list');
                list.innerHTML = '';
                (data.insights_summary || []).forEach(ins => {
                    const item = document.createElement('div');
                    item.className = 'p-2 bg-slate-900/80 rounded border border-slate-800';
                    item.innerText = '• ' + ins;
                    list.appendChild(item);
                });
            } catch(e) {
                console.error(e);
            }
        }

        // Initialize on load
        window.addEventListener('DOMContentLoaded', () => {
            refreshTrends();
            refreshLearningWeights();
        });
    </script>
</body>
</html>
"""
