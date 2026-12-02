"""
style_skill_library.py — Reusable Niche Style Presets (OpenStoryline Pattern)
=============================================================================
Saves and applies per-niche pacing, tone, sentence rhythm, and visual/audio profiles
to any storyline without rewriting pipeline code.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass
class NicheStylePreset:
    style_id: str
    tone: str
    target_subshot_sec: float
    max_words_per_beat: int
    voice_profile: str
    music_theme: str
    hook_style: str


STYLE_PRESETS: Dict[str, NicheStylePreset] = {
    "cosmic_documentary": NicheStylePreset(
        style_id="cosmic_documentary",
        tone="authoritative_awe",
        target_subshot_sec=4.0,
        max_words_per_beat=26,
        voice_profile="rv_audio",
        music_theme="ai_cosmic_thriller",
        hook_style="consequence_question",
    ),
    "tech_breakthrough": NicheStylePreset(
        style_id="tech_breakthrough",
        tone="fast_punchy_analytical",
        target_subshot_sec=3.6,
        max_words_per_beat=24,
        voice_profile="rv_audio",
        music_theme="ai_cosmic_thriller",
        hook_style="impossible_stat",
    ),
    "history_survival": NicheStylePreset(
        style_id="history_survival",
        tone="visceral_tension",
        target_subshot_sec=4.2,
        max_words_per_beat=28,
        voice_profile="rv_audio",
        music_theme="lunar_odyssey_epic",
        hook_style="countdown_crisis",
    ),
    "cricket_thriller": NicheStylePreset(
        style_id="cricket_thriller",
        tone="high_adrenaline_stadium",
        target_subshot_sec=3.2,
        max_words_per_beat=22,
        voice_profile="rv_audio",
        music_theme="lunar_odyssey_epic",
        hook_style="last_ball_stakes",
    ),
    "investigative_crime_hindi": NicheStylePreset(
        style_id="investigative_crime_hindi",
        tone="sober_investigative_noir",
        target_subshot_sec=3.4,
        max_words_per_beat=24,
        voice_profile="rv_audio",
        music_theme="investigative_crime",
        hook_style="reverse_chronological_cold_open",
    ),
    "investigative_crime_en": NicheStylePreset(
        style_id="investigative_crime_en",
        tone="analytical_cold_case_noir",
        target_subshot_sec=3.5,
        max_words_per_beat=25,
        voice_profile="rv_audio",
        music_theme="investigative_crime",
        hook_style="reverse_chronological_cold_open",
    ),
}


class StyleSkillLibrary:
    @staticmethod
    def get_preset(style_id: str) -> NicheStylePreset:
        return STYLE_PRESETS.get(style_id, STYLE_PRESETS["cosmic_documentary"])

    @staticmethod
    def list_styles() -> list[str]:
        return list(STYLE_PRESETS.keys())


style_skill_library = StyleSkillLibrary()
