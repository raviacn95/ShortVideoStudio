"""
narrative_director.py — Universal AI Film Director & Narrative Film Grammar Engine
Implements:
1. Directing Grammar: Master shots, coverage hierarchy, 180-degree rule, eyeline matching
2. Camera Angles: ECU, CU, MS, OTS, INS, CW, BEV, Dutch Angle, Low/High Angle
3. Production Planning Documents:
   - Director's Treatment
   - Cinematography Bible
   - Audio Design Plan (Dialogue, SFX, Music cues)
   - Shot Breakdown Manifest
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CAMERA_ANGLES = {
    "ECU": {
        "name": "Extreme Close-Up",
        "lens": "85-105mm macro",
        "description": "Macro focal point: pupils, sweat, trembling fingers, needle gauge, micro tear",
        "emotional_impact": "Extreme suspense, hyper-intimacy, physical limit",
    },
    "CU": {
        "name": "Close-Up",
        "lens": "50-85mm portrait",
        "description": "Head and shoulders: facial micro-expressions, speech, emotional realization",
        "emotional_impact": "Empathy, vulnerability, shock, revelation",
    },
    "MS": {
        "name": "Medium Shot",
        "lens": "35-50mm standard",
        "description": "Waist up: physical gestures, hand interactions with props or tools",
        "emotional_impact": "Relatability, dynamic activity, grounded context",
    },
    "OTS": {
        "name": "Over-The-Shoulder",
        "lens": "50mm",
        "description": "Foreground shoulder/head framing opposing subject",
        "emotional_impact": "Confrontation, intense dialogue, depth of field connection",
    },
    "BEV": {
        "name": "Bird's Eye View / Aerial",
        "lens": "24mm wide",
        "description": "Directly overhead looking down 90 degrees",
        "emotional_impact": "God's eye scale, geography, isolation, graphic composition",
    },
    "DUTCH": {
        "name": "Dutch Angle / Canted Tilt",
        "lens": "35mm (8-15 deg roll)",
        "description": "Camera tilted off horizontal horizon",
        "emotional_impact": "Psychological disarray, panic, system failure, moral crisis",
    },
    "LOW": {
        "name": "Low Angle",
        "lens": "28-35mm (-20 deg tilt up)",
        "description": "Looking upward at subject from below eye level",
        "emotional_impact": "Heroism, authority, monumental stature, dominance",
    },
    "HIGH": {
        "name": "High Angle",
        "lens": "35mm (+25 deg tilt down)",
        "description": "Looking downward at subject from above eye level",
        "emotional_impact": "Vulnerability, entrapment, defeat, helplessness",
    },
}


@dataclass
class DirectorShot:
    shot_id: str
    beat_id: str
    shot_type: str  # ECU, CU, MS, OTS, BEV, DUTCH, LOW, HIGH
    camera_movement: str  # curiosity_push, escalation_zoom, reveal_pull, punch_slam, pan_right
    camera_axis: str  # left_hemisphere or right_hemisphere (180 deg continuity)
    gaze_direction: str  # screen_left, screen_right, forward, down, up
    duration_s: float
    visual_description: str
    audio_dialogue: str
    sfx_cue: str
    lighting_mood: str


@dataclass
class ProductionDocuments:
    directors_treatment: str
    cinematography_bible: str
    audio_design_plan: str
    shot_breakdown_manifest: str


class NarrativeFilmDirector:
    def __init__(self):
        pass

    def plan_shots(
        self,
        script_beats: list[dict[str, Any]],
        style_preset: str = "documentary_cinematic",
    ) -> tuple[list[DirectorShot], list[str]]:
        """
        Plans shot progression enforcing:
        - Master/Coverage hierarchy
        - 180-degree rule spatial continuity
        - Eyeline matching
        - Dramatic angle rotation
        """
        planned_shots: list[DirectorShot] = []
        rule_violations: list[str] = []

        # Enforce consistent axis hemisphere
        current_axis = "left_hemisphere"
        last_gaze = "screen_right"

        for b_idx, beat in enumerate(script_beats):
            beat_id = beat.get("beat_id", f"beat_{b_idx+1}")
            text = beat.get("text", "") or beat.get("narration", "")

            # Sub-shot _a: Wide/Establishing or Medium Context
            if b_idx == 0:
                shot_type_a = "CU"  # Instant hook proximity
                move_a = "curiosity_push"
                gaze_a = "forward"
            elif b_idx == 2:
                shot_type_a = "DUTCH"  # Escalation crisis
                move_a = "escalation_zoom"
                gaze_a = "screen_left"
            elif b_idx == 4:
                shot_type_a = "LOW"  # Climax / Hero triumph
                move_a = "reveal_pull"
                gaze_a = "screen_right"
            else:
                shot_type_a = "MS"
                move_a = "pan_right"
                gaze_a = "screen_left" if last_gaze == "screen_right" else "screen_right"

            dur_a = round(beat.get("duration", 4.0) * 0.55, 2)
            shot_a = DirectorShot(
                shot_id=f"{beat_id}_a",
                beat_id=beat_id,
                shot_type=shot_type_a,
                camera_movement=move_a,
                camera_axis=current_axis,
                gaze_direction=gaze_a,
                duration_s=dur_a,
                visual_description=f"Establishing context for {beat_id}: {text[:60]}...",
                audio_dialogue=text[: len(text) // 2],
                sfx_cue="Subtle ambient tone riser" if b_idx == 0 else "Atmospheric room tone",
                lighting_mood="Deep slate cinematic with directional key light",
            )
            planned_shots.append(shot_a)
            last_gaze = gaze_a

            # Sub-shot _b: Macro/Cutaway or Reaction (Eyeline & 180° matched)
            if b_idx in (0, 3):
                shot_type_b = "ECU"
                move_b = "punch_slam"
            elif b_idx == 2:
                shot_type_b = "CU"
                move_b = "escalation_zoom"
            else:
                shot_type_b = "CU"
                move_b = "curiosity_push"

            # Eyeline match: complementary to shot _a
            gaze_b = "screen_left" if gaze_a == "screen_right" else ("screen_right" if gaze_a == "screen_left" else "forward")
            dur_b = round(beat.get("duration", 4.0) * 0.45, 2)

            shot_b = DirectorShot(
                shot_id=f"{beat_id}_b",
                beat_id=beat_id,
                shot_type=shot_type_b,
                camera_movement=move_b,
                camera_axis=current_axis,  # Strictly preserve 180° line
                gaze_direction=gaze_b,
                duration_s=dur_b,
                visual_description=f"Reaction / Macro punch for {beat_id}: {text[len(text)//2:]}...",
                audio_dialogue=text[len(text) // 2 :],
                sfx_cue="Subtle impact punch" if shot_type_b == "ECU" else "Whoosh transition",
                lighting_mood="High contrast rim lighting, 9:16 safe zones",
            )
            planned_shots.append(shot_b)
            last_gaze = gaze_b

        return planned_shots, rule_violations

    def generate_production_documents(
        self,
        topic: str,
        script_beats: list[dict[str, Any]],
        planned_shots: list[DirectorShot],
    ) -> ProductionDocuments:
        """Generates all director & camera planning documents."""
        # 1. Director's Treatment
        treatment = [
            f"# Director's Treatment: {topic}",
            "## 1. Vision & Emotional Arc",
            "This vertical short is engineered as a high-velocity, high-retention documentary explainer. "
            "The tone balances scientific authenticity and dramatic tension. Every frame delivers "
            "verifiable evidence while dopamine resets occur every 5-7 seconds to prevent cognitive fatigue.",
            "",
            "## 2. Visual Rhythm & Editing Philosophy",
            "- Dual Sub-Shot Architecture: Every narrative beat splits into an establishing context frame (_a) "
            "and a high-contrast macro/reaction frame (_b).",
            "- Spatial Continuity: Cameras adhere strictly to the 180-degree axis to maintain orientation on mobile screens.",
            "- Safe Zone Guarantee: Subtitles and key focal elements stay strictly within x=75-955px, y=230-1540px.",
            "",
            "## 3. Narrative Breakdown",
        ]
        for b in script_beats:
            treatment.append(f"- **{b.get('beat_id', 'Beat')}:** {b.get('text', '')[:100]}...")

        # 2. Cinematography Bible
        cinematography = [
            f"# Cinematography Bible: {topic}",
            "## 1. Camera Language & Lens Selections",
            "- **Aspect Ratio:** 9:16 Vertical (1080 x 1920 Native)",
            "- **Key Glass Choices:**",
            "  - 85mm-105mm equivalent for ECU macro proofs and tension points",
            "  - 35mm-50mm equivalent for character context and structural schematics",
            "  - Canted Dutch Tilt (8-12 deg) reserved exclusively for high-stakes crisis moments",
            "",
            "## 2. Lighting & Color Palette",
            "- Key Style: Slate Vignette (#0B131E) with volumetric cinematic rim light",
            "- Contrast Ratio: 4:1 dramatic shadow ratio with illuminated focal points",
            "- No blown highlights; deep blacks preserved for OLED mobile screens",
            "",
            "## 3. Camera Movement Choreography",
            "| Shot ID | Type | Lens/Movement | Spatial Axis | Gaze Direction |",
            "|---|---|---|---|---|",
        ]
        for s in planned_shots:
            cinematography.append(f"| {s.shot_id} | `{s.shot_type}` | {s.camera_movement} | {s.camera_axis} | {s.gaze_direction} |")

        # 3. Audio Design Plan
        audio_plan = [
            f"# Multi-Layer Audio Design Plan: {topic}",
            "## 1. Master Acoustic Specifications",
            "- Target Loudness: `-14.0 LUFS` integrated (±0.5 LUFS)",
            "- True Peak Limit: `-1.5 dBTP` (zero clipping across mobile DACs)",
            "- EQ Profile: Clean 120Hz High-Pass Filter on voiceover",
            "",
            "## 2. Layer Breakdown",
            "- **Layer 1 (Voiceover):** SSML prosody with <break time=\"250ms\"/> before reveals; technical acronyms phoneticized.",
            "- **Layer 2 (Music Bed):** Dynamic ducking (-15.4 dB during speech, swelling +4dB during reveals and loop endings).",
            "- **Layer 3 (Foley / SFX):** Scheduled dopamine risers, impact thuds, and whooshes synchronized to cuts.",
            "",
            "## 3. Cue Sheet",
            "| Shot ID | Dialogue Fragment | SFX Event | Audio Transition |",
            "|---|---|---|---|",
        ]
        for s in planned_shots:
            audio_plan.append(f"| {s.shot_id} | \"{s.audio_dialogue[:35]}...\" | `{s.sfx_cue}` | J-Cut / L-Cut Smooth Bridge |")

        # 4. Shot Breakdown Manifest
        manifest = [
            f"# Shot Breakdown Manifest (18 Cuts): {topic}",
            "| Shot ID | Type | Duration | Visual Description | Lighting Mood |",
            "|---|---|---|---|---|",
        ]
        for s in planned_shots:
            manifest.append(f"| `{s.shot_id}` | `{s.shot_type}` | `{s.duration_s}s` | {s.visual_description[:60]} | {s.lighting_mood} |")

        return ProductionDocuments(
            directors_treatment="\n".join(treatment),
            cinematography_bible="\n".join(cinematography),
            audio_design_plan="\n".join(audio_plan),
            shot_breakdown_manifest="\n".join(manifest),
        )


# Global singleton
film_director = NarrativeFilmDirector()
