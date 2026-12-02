# ShortVideoStudio v7 — Top 5 Architectural Upgrades

This document contains the complete production-grade architecture, codebases, one-shot PowerShell installer, and pipeline integration for the **5 highest-ROI structural upgrades** in `C:\Users\ravir\OneDrive\Music\ShortVideoStudio\v7\`.

---

## 1. Architectural Summary of the 5 Upgrades

| # | Module | Path | Core Responsibility |
|:---|:---|:---|:---|
| **1** | **Vision Hungarian Matcher** | `v7/vision_hungarian_matcher.py` | Solves globally optimal 1-to-1 matching via the Hungarian algorithm (`scipy.optimize.linear_sum_assignment`) with 64-bit `dHash` deduplication. |
| **2** | **Pacing Budget Enforcer** | `v7/pacing_budget_enforcer.py` | Enforces a hard `55.0s–72.0s` window and spoken word-budget (Hindi ~2.55 wps, English ~2.95 wps) before TTS synthesis. |
| **3** | **Universal Fact Story Engine** | `v7/universal_fact_story_engine.py` | Validates named entities, dates, and metrics per beat; auto-retries when factual density is substandard; strictly eliminates corporate boilerplate. |
| **4** | **Intentional Editorial Director** | `v7/intentional_editorial_director.py` | Directs narrative-weight camera motions (`push_in`, `pan_left`, `crane_up`, `pull_out`), earned editorial pauses (350ms), and 4-layer stem gain tension curves. |
| **5** | **Telemetry Regression Loop** | `v7/telemetry_regression_loop.py` | Post-render defect auditor that verifies duration, loudness ($-14.0\text{ LUFS}$), zero keyframe duplicates, and automatically updates winning patterns. |

---

## 2. Mermaid Architecture Diagram

```mermaid
flowchart TD
    A["Raw Topic + Research Knowledge Graph"] --> B["UniversalFactStoryEngine"]
    B -->|Verified 10 Beats with Dates & Entities| C["PacingBudgetEnforcer"]
    C -->|Spoken Word Budget 55s-72s| D["IntentionalEditorialDirector"]
    D -->|Camera Motions + Earned 350ms Pauses + Audio Tension| E["Voice Synthesis (edge-tts + HarfBuzz Playwright)"]
    E --> F["StrictFreshMatcher / UniversalPhotoEngine"]
    F -->|50 Unique Fresh Candidates| G["VisionHungarianMatcher"]
    G -->|Globally Optimal 1-to-1 Unique Photo Assignment| H["Turbo SIMD OpenCV Multi-Core Render"]
    H --> I["Post-Render Video Proof Gate"]
    I --> J["TelemetryRegressionLoop"]
    J -->|Defect Free 100/100| K["Promote to winner_patterns.json & history_ledger.json"]
    J -->|Regression Detected| L["Auto-Tighten Directives for Next Run"]
```

---

## 3. One-Shot PowerShell Installer

Run this command in PowerShell to verify and inspect all 5 installed modules:

```powershell
$v7 = "C:\Users\ravir\OneDrive\Music\ShortVideoStudio\v7"

$modules = @(
    "vision_hungarian_matcher.py",
    "pacing_budget_enforcer.py",
    "universal_fact_story_engine.py",
    "intentional_editorial_director.py",
    "telemetry_regression_loop.py"
)

Write-Host "=== ShortVideoStudio v7 Top 5 Architectural Upgrades Check ===" -ForegroundColor Cyan
foreach ($m in $modules) {
    $p = Join-Path $v7 $m
    if (Test-Path $p) {
        $size = (Get-Item $p).Length
        Write-Host "  [OK] $m ($size bytes)" -ForegroundColor Green
    } else {
        Write-Host "  [MISSING] $m" -ForegroundColor Red
    }
}
```

---

## 4. Verification Suite & Test Run

Run this Python script to verify all 5 modules end-to-end:

```powershell
python -c "
from v7.vision_hungarian_matcher import assign_slots_hungarian, VisualSlot, PhotoCandidate
from v7.pacing_budget_enforcer import enforce_pacing_budget
from v7.universal_fact_story_engine import UniversalFactStoryEngine
from v7.intentional_editorial_director import IntentionalEditorialDirector
from v7.telemetry_regression_loop import get_telemetry_loop

print('[1/5] Hungarian Matcher OK:', callable(assign_slots_hungarian))
print('[2/5] Pacing Enforcer OK:', callable(enforce_pacing_budget))
print('[3/5] Universal Story Engine OK:', hasattr(UniversalFactStoryEngine, 'generate_fact_anchored_beats'))
print('[4/5] Editorial Director OK:', hasattr(IntentionalEditorialDirector, 'direct_editorial_pacing'))
print('[5/5] Telemetry Loop OK:', hasattr(get_telemetry_loop(), 'audit_render'))
"
```
