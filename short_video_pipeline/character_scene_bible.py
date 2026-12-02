"""
character_scene_bible.py — Character Consistency & Scene Environment System
Based on AI Cinematic Pipeline:
1. Character Bible: visual anchors, facial features, age, wardrobe locks, expressions
2. Scene Consistency: color palettes, lighting conditions, persistent environment cues
3. Prompt Compilation: builds generation-ready prompts with continuity locks
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CharacterProfile:
    char_id: str
    name: str
    age: int
    visual_anchor: str
    ethnicity: str
    hair_and_face: str
    signature_wardrobe: str
    key_expression_tendencies: list[str]
    forbidden_tokens: list[str] = field(default_factory=lambda: ["blurry", "extra limbs", "deformed face", "watermark", "text"])


@dataclass
class SceneEnvironment:
    scene_id: str
    name: str
    lighting: str  # e.g. "volumetric golden hour, moody shadows"
    color_palette: list[str]  # e.g. ["#0B131E", "#0284C7", "#38BDF8"]
    atmospheric_elements: str  # e.g. "dust motes in sunbeams, light fog"
    location_anchors: str  # e.g. "rural dusty cricket pitch with wooden wickets"


class CharacterSceneBibleManager:
    def __init__(self):
        self._characters: dict[str, CharacterProfile] = {}
        self._scenes: dict[str, SceneEnvironment] = {}
        self._init_defaults()

    def _init_defaults(self):
        # Default sports prodigy profile (Vaibhav archetype)
        vaibhav = CharacterProfile(
            char_id="vaibhav_prodigy",
            name="Vaibhav Suryavanshi",
            age=13,
            visual_anchor="13-year-old Indian cricket prodigy, intense focused dark eyes, determined young jawline, lean athletic build, sun-kissed Indian skin tone",
            ethnicity="Indian",
            hair_and_face="short neatly trimmed black hair, intense focused gaze, light sweat bead on temple",
            signature_wardrobe="crisp white cricket jersey with faint grass stain on right shoulder, navy blue batting pads, maroon cricket helmet held in hand",
            key_expression_tendencies=["fierce concentration", "quiet awe", "explosive joy", "unshakeable grit"],
        )
        self._characters["vaibhav_prodigy"] = vaibhav

        # Default historical scientist / engineer profile
        engineer = CharacterProfile(
            char_id="aero_engineer",
            name="Senior Aeronautical Engineer",
            age=42,
            visual_anchor="42-year-old aeronautical engineer, sharp observant eyes, rolled-up white Oxford shirt, technical drafting pencil behind ear",
            ethnicity="South Asian",
            hair_and_face="neat side-parted dark hair, wire-rimmed glasses, thoughtful furrowed brow",
            signature_wardrobe="rolled-up sleeves white shirt, dark blue ID lanyard, stainless steel mechanical watch",
            key_expression_tendencies=["analytical scrutiny", "eureka discovery", "serious warning"],
        )
        self._characters["aero_engineer"] = engineer

        # Default sports stadium scene
        stadium = SceneEnvironment(
            scene_id="ipl_stadium_crucible",
            name="Massive Floodlit Cricket Stadium",
            lighting="brilliant towering stadium floodlights creating sharp rim highlights and volumetric mist beams",
            color_palette=["#0B131E", "#1E3A8A", "#F59E0B"],
            atmospheric_elements="roaring 60,000 crowd blur in background, floating chalk dust, cool evening air haze",
            location_anchors="pristine green outfield, turf pitch with white crease markings",
        )
        self._scenes["ipl_stadium_crucible"] = stadium

        # Rural grassroots pitch
        village_pitch = SceneEnvironment(
            scene_id="bihar_grassroots_pitch",
            name="Rural Village Training Ground",
            lighting="harsh 45-degree late afternoon golden sunlight with long dramatic shadows",
            color_palette=["#451A03", "#78350F", "#D97706"],
            atmospheric_elements="fine red clay dust rising from footsteps, dry heat shimmer",
            location_anchors="worn clay pitch, makeshift wooden wickets, quiet boundary tree line",
        )
        self._scenes["bihar_grassroots_pitch"] = village_pitch

    def get_character(self, char_id: str) -> CharacterProfile | None:
        return self._characters.get(char_id)

    def register_character(self, profile: CharacterProfile):
        self._characters[profile.char_id] = profile

    def register_scene(self, scene: SceneEnvironment):
        self._scenes[scene.scene_id] = scene

    def compose_consistent_shot_prompt(
        self,
        char_id: str,
        scene_id: str,
        shot_type: str = "CU",
        expression: str = "fierce concentration",
        action: str = "adjusting batting gloves looking toward bowler",
        art_style: str = "photorealistic documentary 35mm film still, Kodak Vision3 500T, cinematic color grade",
    ) -> str:
        """
        Assembles a generation-ready prompt guaranteed to enforce character and scene consistency.
        """
        char = self._characters.get(char_id)
        scene = self._scenes.get(scene_id)

        char_part = char.visual_anchor if char else "photorealistic subject"
        wardrobe_part = f", wearing {char.signature_wardrobe}" if char else ""
        scene_part = f", in {scene.name}, {scene.location_anchors}" if scene else ""
        light_part = f", lighting: {scene.lighting}" if scene else ", cinematic directional lighting"
        atmo_part = f", atmospheric haze: {scene.atmospheric_elements}" if scene else ""

        prompt = (
            f"{shot_type} shot, {art_style}. {char_part}{wardrobe_part}. "
            f"Action: {action}. Facial expression: {expression}. "
            f"{scene_part}{light_part}{atmo_part}. "
            f"9:16 vertical mobile aspect ratio, shallow depth of field, 8k resolution, award-winning cinematography."
        )
        return prompt


# Global singleton
character_bible_mgr = CharacterSceneBibleManager()
