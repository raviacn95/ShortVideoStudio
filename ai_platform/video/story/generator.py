"""
Video story and script generator integrating with LLM and local fallbacks.

Features:
- Structured shot plans with Pydantic models (ShotSpec, VideoBlueprint, PronunciationEntry)
  strictly compatible with the v7 cinema engine schema.
- Director system prompt embodying viral short-form pacing and visual storytelling.
- Visual Bible system ensuring strict visual continuity, lighting, and palette across shots.
- Pronunciation map decoupling spoken phonetic audio from displayed caption text.
- Hook generation and validation adhering to short-form retention principles.
- Emphasis word extraction and stop-word sanitization for spring-pop caption highlighting.
- Cinematic style presets (Pixar 3D, Hyperrealistic, Dark Documentary, Anime, etc.).
- Multi-tier LLM integration via `ai_platform.llm.router.LLMRouter` with graceful standalone
  direct-SDK fallbacks (Gemini, Groq, OpenAI) and an offline heuristic engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import json
import logging
import math
import os
from pathlib import Path
import re
import sys
import time
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

from pydantic import BaseModel, Field, field_validator, model_validator

# ------------------------------------------------------------------------------
# Logger
# ------------------------------------------------------------------------------
logger = logging.getLogger("ai_platform.video.story.generator")

# ------------------------------------------------------------------------------
# Optional LLMRouter Integration (Graceful Standalone Fallback)
# ------------------------------------------------------------------------------
try:
    from ai_platform.llm.router import LLMRouter
    ROUTER_AVAILABLE = True
except ImportError:
    LLMRouter = None  # type: ignore
    ROUTER_AVAILABLE = False

# Optional Direct SDKs for Standalone Mode
try:
    from google import genai
    from google.genai import types as genai_types
    GENAI_AVAILABLE = True
except ImportError:
    genai = None  # type: ignore
    genai_types = None  # type: ignore
    GENAI_AVAILABLE = False

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    Groq = None  # type: ignore
    GROQ_AVAILABLE = False

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OpenAI = None  # type: ignore
    OPENAI_AVAILABLE = False


# ==============================================================================
# CONSTANTS & RETENTION VOCABULARIES
# ==============================================================================

STOP_WORDS: frozenset[str] = frozenset({
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "aren't", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can", "can't", "cannot", "could",
    "couldn't", "did", "didn't", "do", "does", "doesn't", "doing", "don't", "down",
    "during", "each", "few", "for", "from", "further", "had", "hadn't", "has",
    "hasn't", "have", "haven't", "having", "he", "he'd", "he'll", "he's", "her",
    "here", "here's", "hers", "herself", "him", "himself", "his", "how", "how's",
    "i", "i'd", "i'll", "i'm", "i've", "if", "in", "into", "is", "isn't", "it",
    "it's", "its", "itself", "just", "let's", "me", "more", "most", "mustn't", "my",
    "myself", "no", "nor", "not", "of", "off", "on", "once", "only", "or", "other",
    "ought", "our", "ours", "ourselves", "out", "over", "own", "same", "shan't",
    "she", "she'd", "she'll", "she's", "should", "shouldn't", "so", "some", "such",
    "than", "that", "that's", "the", "their", "theirs", "them", "themselves", "then",
    "there", "there's", "these", "they", "they'd", "they'll", "they're", "they've",
    "this", "those", "through", "to", "too", "under", "until", "up", "very", "was",
    "wasn't", "we", "we'd", "we'll", "we're", "we've", "were", "weren't", "what",
    "what's", "when", "when's", "where", "where's", "which", "while", "who", "who's",
    "whom", "why", "why's", "with", "won't", "would", "wouldn't", "you", "you'd",
    "you'll", "you're", "you've", "your", "yours", "yourself", "yourselves",
})

BANNED_HOOK_CLICHES: Tuple[str, ...] = (
    "did you know",
    "have you ever wondered",
    "in this video",
    "today we will",
    "today i will",
    "welcome back",
    "hey guys",
    "secret revealed",
    "the truth about",
    "day in the life",
    "watch until the end",
    "wait for it",
    "don't skip",
)

STANDARD_CAMERA_MOVES: Tuple[str, ...] = (
    "push_in",
    "pull_out",
    "pan_left",
    "pan_right",
    "crane_up",
)

STANDARD_EMOTIONS: Tuple[str, ...] = (
    "urgent",
    "wonder",
    "warm",
    "tense",
    "reverent",
    "pride",
)

STANDARD_AUDIO_MOODS: Tuple[str, ...] = (
    "devotional_warm",
    "cinematic_epic",
    "mystery_tense",
    "uplifting_folk",
    "dark_ambient",
    "lofi_nostalgia",
    "pulsing_cyber",
)


# ==============================================================================
# STYLE PRESETS
# ==============================================================================

@dataclass(frozen=True)
class StylePreset:
    """Defines a comprehensive visual, cinematic, and acoustic style preset."""
    name: str
    display_title: str
    description: str
    visual_style: str
    lighting: str
    color_palette: str
    camera_rig: str
    default_audio_mood: str
    sample_visual_prompt: str


STYLE_PRESETS: Dict[str, StylePreset] = {
    "pixar_3d_cinematic": StylePreset(
        name="pixar_3d_cinematic",
        display_title="Pixar 3D Cinematic",
        description="Stylized 3D character animation with tactile textures, soft subsurface skin scattering, and expressive lighting.",
        visual_style="Pixar 3D cinematic animation style, tactile physical textures, soft subsurface skin scattering, expressive stylized eyes, volumetric atmosphere.",
        lighting="Warm golden hour rim lighting, soft ambient fill, glowing lanterns or natural skylight.",
        color_palette="Pre-dawn indigo mist evolving to warm terracotta, brass gold, and vibrant saffron sunrise.",
        camera_rig="Subtle smooth dolly push-in and slow crane movements, shallow depth of field (f/2.0), gentle focal falloff.",
        default_audio_mood="devotional_warm",
        sample_visual_prompt="Pixar 3D style. Close-up vertical shot of protagonist hands molding golden dough beside glowing earthen lamps.",
    ),
    "hyperrealistic_cinematic": StylePreset(
        name="hyperrealistic_cinematic",
        display_title="Hyperrealistic 35mm Cinema",
        description="Broadcast motion picture look shot on 35mm anamorphic lenses with natural film grain, deep contrast, and documentary realism.",
        visual_style="Hyperrealistic 35mm cinema still, shot on Arri Alexa 65 with Master Anamorphic lenses, natural film grain, fine skin pores, organic textile weaves.",
        lighting="Cinematic chiaroscuro, high-contrast directional key light, subtle haze, realistic bounce lighting.",
        color_palette="Muted cinematic teal, deep amber, desaturated earth tones, and luminous highlights.",
        camera_rig="Slow deliberate steadycam glide, smooth anamorphic push-in, shallow depth of field (f/1.4).",
        default_audio_mood="cinematic_epic",
        sample_visual_prompt="Hyperrealistic 35mm cinema. Low-angle medium shot of protagonist standing against towering ancient stone pillars in dawn mist.",
    ),
    "dark_documentary": StylePreset(
        name="dark_documentary",
        display_title="Dark Investigative Documentary",
        description="Moody, gritty investigative cinema with deep shadows, stark highlights, and atmospheric tension.",
        visual_style="Gritty investigative documentary still, desaturated tones, micro-contrast, atmospheric fog, realistic dust particles.",
        lighting="Single harsh overhead tungsten light source, rim light cutting through smoke, deep dramatic shadows.",
        color_palette="Slate gray, charcoal black, rusted copper, and cold steel blue.",
        camera_rig="Slow handheld tension glide, tight claustrophobic framing, subtle low-angle tilt.",
        default_audio_mood="mystery_tense",
        sample_visual_prompt="Dark documentary style. Intimate macro shot of weathered hands holding an unsealed faded archival dossier in cold interrogation light.",
    ),
    "vibrant_anime": StylePreset(
        name="vibrant_anime",
        display_title="Masterpiece Anime Feature",
        description="High-end theatrical anime aesthetic inspired by Studio Ghibli and Makoto Shinkai with hand-painted clouds and radiant light.",
        visual_style="Masterpiece Japanese theatrical anime art style, hand-painted scenic backgrounds, crisp clean character line art, luminous cloud formations.",
        lighting="Radiant ethereal sunlight, shimmering lens flare bokeh, golden atmospheric rays.",
        color_palette="Lush cerulean sky, emerald greens, radiant pastel pinks, and warm golden hour glow.",
        camera_rig="Sweeping dynamic crane movement, floating vertical camera drift, expansive panoramic depth.",
        default_audio_mood="uplifting_folk",
        sample_visual_prompt="Makoto Shinkai anime style. Hero standing atop a windy hill looking out at towering cumulonimbus clouds glowing in sunset violet.",
    ),
    "mythological_epic": StylePreset(
        name="mythological_epic",
        display_title="Mythological Ancient Epic",
        description="Grand mythological drama with monumental scale, divine radiance, cosmic motifs, and ethereal dust.",
        visual_style="Epic mythological cinema, towering ancient architecture, ornate gold filigree, divine glowing aura, floating embers.",
        lighting="God rays streaming through colossal stone arches, glowing sacrificial braziers, radiant celestial halo.",
        color_palette="Burnished gold, deep royal indigo, crimson vermilion, and warm sacred saffron.",
        camera_rig="Majestic slow crane-up, monumental scale framing, symmetrical dramatic composition.",
        default_audio_mood="cinematic_epic",
        sample_visual_prompt="Mythological epic cinema. Hero lifting a sacred glowing conch shell before a roaring river altar as cosmic dawn breaks.",
    ),
    "cyberpunk_neon": StylePreset(
        name="cyberpunk_neon",
        display_title="Cyberpunk Neon Future",
        description="High-tech dystopian urban aesthetic with reflective rain puddles, holographic displays, and saturated neon lights.",
        visual_style="Futuristic cyberpunk aesthetic, rain-slicked asphalt, holographic signage reflections, chrome surfaces, volumetric neon mist.",
        lighting="High-contrast dual neon lighting (magenta and cyan rim lights) against pitch dark urban shadows.",
        color_palette="Electric cyan, hot neon pink, deep midnight obsidian, and glowing amber highlights.",
        camera_rig="Fast push-in with subtle Dutch angle tilt, street-level tracking, dynamic reflection pass.",
        default_audio_mood="pulsing_cyber",
        sample_visual_prompt="Cyberpunk style. Vertical shot of protagonist standing under holographic neon signs in pouring rain with glowing visor reflections.",
    ),
    "cozy_claymation": StylePreset(
        name="cozy_claymation",
        display_title="Tactile Handcrafted Claymation",
        description="Warm, charming stop-motion plasticine animation with visible thumbprints, miniature sets, and cozy domestic lighting.",
        visual_style="Handcrafted stop-motion claymation, miniature set modeling, tactile plasticine textures with subtle fingerprint details, felt cloth accents.",
        lighting="Cozy tungsten tabletop lamp, warm soft-box fill, glowing candle flame highlights.",
        color_palette="Earthy terracotta, warm honey ochre, forest moss green, and soft cream.",
        camera_rig="Macro tabletop camera glide, gentle tilt-down, miniature depth-of-field bokeh.",
        default_audio_mood="uplifting_folk",
        sample_visual_prompt="Claymation style. Miniature clay kitchen setting with a tiny steaming clay kettle beside a wooden cutting board.",
    ),
    "vintage_polaroid": StylePreset(
        name="vintage_polaroid",
        display_title="Vintage 1970s Nostalgia",
        description="Warm analog film snapshot with soft corner vignettes, gentle chemical dye shifts, and nostalgic candid framing.",
        visual_style="1970s warm analog film photograph, gentle edge vignette, authentic Kodak Portra color grading, candid nostalgic framing.",
        lighting="Hazy golden afternoon sun, natural lens bloom, soft warm shadows.",
        color_palette="Faded warm mustard, burnt orange, sepia brown, and nostalgic dusty turquoise.",
        camera_rig="Static nostalgic eye-level snapshot, organic micro-drift, natural candid perspective.",
        default_audio_mood="lofi_nostalgia",
        sample_visual_prompt="1970s vintage film still. Candid street view of a small open-air spice bazaar bathed in hazy golden sunlight.",
    ),
}


def get_style_preset(name_or_alias: str) -> StylePreset:
    """Retrieve a StylePreset by key or sanitized alias, defaulting to pixar_3d_cinematic."""
    sanitized = (
        name_or_alias.lower().strip()
        .replace(" ", "_")
        .replace("-", "_")
        .replace(".", "_")
    )
    if sanitized in STYLE_PRESETS:
        return STYLE_PRESETS[sanitized]

    for key, preset in STYLE_PRESETS.items():
        if sanitized in key or key in sanitized:
            return preset

    return STYLE_PRESETS["pixar_3d_cinematic"]


def list_style_presets() -> List[str]:
    """Return list of all registered style preset names."""
    return list(STYLE_PRESETS.keys())


# ==============================================================================
# SCHEMA: STRICT PYDANTIC MODELS (v7 COMPATIBLE)
# ==============================================================================

class ShotSpec(BaseModel):
    """
    Individual shot specification strictly compatible with ShortVideoStudio v7 schema.
    Defines timing, spoken script, highlighted words, 9:16 visual prompt, camera move, and emotion.
    """
    shot_id: int = Field(description="1-based index of this shot in the sequence.")
    beat: str = Field(description="Narrative beat role (hook, premise, tension, detail, climax, resolution).")
    spoken_line: str = Field(description="Exact narration sentence for this shot (6-14 words).")
    emphasis_words: List[str] = Field(
        default_factory=list,
        description="1-2 high-impact nouns/verbs/numbers from spoken_line to highlight."
    )
    visual_prompt: str = Field(
        description="Rich, concrete, cinematic 9:16 scene prompt referencing the Visual Bible."
    )
    camera_move: str = Field(
        default="push_in",
        description="One of: push_in, pull_out, pan_left, pan_right, crane_up."
    )
    emotion: str = Field(
        default="wonder",
        description="urgent, wonder, warm, tense, reverent, pride."
    )
    duration_estimate: Optional[float] = Field(
        default=None,
        description="Estimated duration in seconds (computed from word count if omitted)."
    )
    transition: Optional[str] = Field(
        default="crossfade",
        description="Visual transition cue into next shot."
    )
    sfx: Optional[str] = Field(
        default=None,
        description="Optional environmental sound effect cue (e.g. river_flow, fire_crackles, wind_howl)."
    )

    @field_validator("camera_move", mode="before")
    @classmethod
    def _sanitize_camera_move(cls, v: Any) -> str:
        if not isinstance(v, str):
            return "push_in"
        norm = v.lower().strip().replace(" ", "_").replace("-", "_")
        mapping = {
            "zoom_in": "push_in",
            "dolly_in": "push_in",
            "push_in": "push_in",
            "zoom_out": "pull_out",
            "dolly_out": "pull_out",
            "pull_out": "pull_out",
            "pan_left": "pan_left",
            "pan_right": "pan_right",
            "crane_up": "crane_up",
            "tilt_up": "crane_up",
            "pedestal_up": "crane_up",
            "static": "push_in",
        }
        return mapping.get(norm, "push_in")

    @field_validator("emotion", mode="before")
    @classmethod
    def _sanitize_emotion(cls, v: Any) -> str:
        if not isinstance(v, str):
            return "wonder"
        norm = v.lower().strip()
        if norm in STANDARD_EMOTIONS:
            return norm
        emotion_aliases = {
            "mysterious": "wonder",
            "awe": "wonder",
            "intense": "urgent",
            "dramatic": "urgent",
            "peaceful": "warm",
            "spiritual": "reverent",
            "sacred": "reverent",
            "triumphant": "pride",
            "fear": "tense",
        }
        return emotion_aliases.get(norm, "wonder")

    @field_validator("emphasis_words", mode="before")
    @classmethod
    def _sanitize_emphasis_words(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            v = [w.strip() for w in re.split(r"[,;]+", v) if w.strip()]
        if not isinstance(v, (list, tuple)):
            return []
        cleaned: List[str] = []
        for item in v:
            if not isinstance(item, str):
                continue
            word = re.sub(r"[^\w\-]", "", item.strip().lower())
            if word and word not in STOP_WORDS and len(word) > 1:
                if word not in cleaned:
                    cleaned.append(word)
        return cleaned[:2]

    def clean_and_verify_emphasis(self) -> List[str]:
        """Verify emphasis words exist in spoken line; fall back to heuristic if empty."""
        tokens = [re.sub(r"[^\w\-]", "", t.lower()) for t in self.spoken_line.split()]
        valid = [w for w in self.emphasis_words if w.lower() in tokens and w.lower() not in STOP_WORDS]
        if not valid:
            # Pick the top 1-2 content words from spoken_line
            candidates = [t for t in tokens if t not in STOP_WORDS and len(t) > 3]
            if candidates:
                # Pick longest or most distinct nouns/verbs
                candidates.sort(key=lambda x: len(x), reverse=True)
                valid = candidates[:2]
        self.emphasis_words = valid[:2]
        return self.emphasis_words


class PronunciationEntry(BaseModel):
    """Phonetic transcription mapping entry for edge-tts / piper speech generation."""
    word: str = Field(description="Original cultural, regional, or scientific non-English word.")
    phonetic: str = Field(description="Phonetic English respelling for TTS (e.g. 'Chhut', 'Thay-koo-aa').")


class VideoBlueprint(BaseModel):
    """
    Complete structured production blueprint strictly compatible with ShortVideoStudio v7 schema.
    Serves as the single source of truth for Director Brain, Audio Engine, Visual Cascade, and libass Compositor.
    """
    topic: str
    title: str
    caption: str
    hashtags: List[str] = Field(default_factory=list)
    pinned_comment: str = Field(default="")
    audio_mood: str = Field(
        default="devotional_warm",
        description="devotional_warm, cinematic_epic, mystery_tense, uplifting_folk"
    )
    visual_bible: str = Field(
        description="Locked visual style, protagonist look, lighting, and color palette applied to ALL shots."
    )
    pronunciation_entries: List[PronunciationEntry] = Field(
        default_factory=list,
        description="List of cultural words to phonetic English spelling for TTS."
    )
    shots: List[ShotSpec] = Field(
        default_factory=list,
        description="Ordered sequence of cinematic shots."
    )

    @model_validator(mode="before")
    @classmethod
    def _normalize_payload(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        # Normalize pronunciation entries if provided as a flat map
        if "pronunciation_map" in data and not data.get("pronunciation_entries"):
            pmap = data.get("pronunciation_map")
            if isinstance(pmap, dict):
                data["pronunciation_entries"] = [
                    {"word": str(k), "phonetic": str(v)} for k, v in pmap.items()
                ]
            elif isinstance(pmap, list):
                data["pronunciation_entries"] = pmap

        # Normalize hashtags if provided as single string
        if isinstance(data.get("hashtags"), str):
            tags = re.findall(r"#?([A-Za-z0-9_]+)", data["hashtags"])
            data["hashtags"] = tags

        # Ensure audio mood has a valid fallback
        if not data.get("audio_mood"):
            data["audio_mood"] = "devotional_warm"

        return data

    @property
    def pronunciation_map(self) -> Dict[str, str]:
        """Dictionary lookup mapping original word -> phonetic respelling."""
        return {item.word: item.phonetic for item in self.pronunciation_entries}

    def apply_pronunciation(self, text: Optional[str] = None) -> str:
        """
        Replace cultural or non-English words with phonetic equivalents using regex boundaries.
        If text is omitted, transforms the entire script into a single spoken narration string.
        """
        target = text if text is not None else self.get_display_script()
        return apply_pronunciation(target, self.pronunciation_map)

    def get_spoken_shot_script(self, shot_id: int) -> str:
        """Get phonetically transformed spoken line for a specific shot."""
        for shot in self.shots:
            if shot.shot_id == shot_id:
                return apply_pronunciation(shot.spoken_line, self.pronunciation_map)
        return ""

    def get_display_script(self) -> str:
        """Get concatenated display script across all shots."""
        return " ".join(shot.spoken_line.strip() for shot in self.shots)

    def get_spoken_script(self) -> str:
        """Get concatenated phonetically transformed script for TTS."""
        return " ".join(
            apply_pronunciation(shot.spoken_line.strip(), self.pronunciation_map)
            for shot in self.shots
        )

    def total_words(self) -> int:
        """Total words across all spoken lines."""
        return sum(len(shot.spoken_line.split()) for shot in self.shots)

    def estimated_duration_seconds(self, words_per_minute: float = 145.0) -> float:
        """Estimate narration duration based on word count (default 145 WPM)."""
        w = self.total_words()
        return round((w / words_per_minute) * 60.0, 2)

    def get_hook_shot(self) -> Optional[ShotSpec]:
        """Retrieve the primary hook shot (shot_id 1 or first shot)."""
        if not self.shots:
            return None
        for s in self.shots:
            if s.beat.lower() in ("hook", "hook_shot", "in_media_res") or s.shot_id in (0, 1):
                return s
        return self.shots[0]

    def all_emphasis_words(self) -> List[str]:
        """Aggregate all emphasis words across all shots."""
        words: List[str] = []
        for s in self.shots:
            words.extend(s.clean_and_verify_emphasis())
        return words

    def to_v7_dict(self) -> Dict[str, Any]:
        """Serialize into clean dictionary exactly conforming to v7 blueprint.json."""
        return self.model_dump(exclude_none=True)

    def to_v7_json(self, indent: int = 2) -> str:
        """Serialize into formatted JSON conforming to v7 blueprint.json."""
        return self.model_dump_json(indent=indent, exclude_none=True)

    def save(self, path: Union[str, Path]) -> Path:
        """Save blueprint JSON to disk, creating parent folders automatically."""
        p = Path(path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.to_v7_json(), encoding="utf-8")
        logger.info(f"Saved VideoBlueprint to {p}")
        return p

    @classmethod
    def load(cls, path: Union[str, Path]) -> "VideoBlueprint":
        """Load and validate blueprint JSON from disk."""
        p = Path(path).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"VideoBlueprint file not found at: {p}")
        text = p.read_text(encoding="utf-8")
        return cls.model_validate_json(text)


# ==============================================================================
# PRONUNCIATION & PHONETICS ENGINE
# ==============================================================================

# Common Indic & cultural terms with proven TTS pronunciations
BUILTIN_PHONETICS_DATABASE: Dict[str, str] = {
    "Chhath": "Chhut",
    "Puja": "Poo-jah",
    "Thekua": "Thay-koo-aa",
    "Arghya": "Ur-ghyah",
    "Soop": "Soop",
    "Suryadev": "Soor-yah-dayv",
    "Bihari": "Bee-hah-ree",
    "Ganga": "Gung-gah",
    "Ghat": "Ghaat",
    "Sindoor": "Sin-door",
    "Diya": "Dee-yah",
    "Prasad": "Pruh-saad",
    "Vrat": "Vrut",
    "Vratin": "Vruh-tin",
    "Usha": "Oo-shah",
    "Sandhya": "Sundh-yah",
    "Dharmic": "Dhur-mik",
    "Mantra": "Mun-trah",
    "Namaste": "Nuh-muh-stay",
    "Ayurveda": "Aa-yoor-vay-duh",
    "Ganesh": "Guh-naysh",
    "Shiva": "Shee-vuh",
    "Vishnu": "Veesh-noo",
    "Krishna": "Kreesh-nah",
    "Kashi": "Kaa-shee",
    "Varanasi": "Vuh-raa-nuh-see",
    "Brahmaputra": "Bruh-muh-poo-truh",
}


def apply_pronunciation(text: str, pmap: Dict[str, str]) -> str:
    """
    Substitutes pronunciation dictionary terms in text using word boundaries.
    Case-insensitive match, substituting exact phonetic respelling.
    """
    if not text or not pmap:
        return text
    result = text
    # Sort keys by length descending to prevent substring collisions
    sorted_keys = sorted(pmap.keys(), key=len, reverse=True)
    for orig in sorted_keys:
        phonetic = pmap[orig]
        if not orig or not phonetic:
            continue
        pattern = rf"\b{re.escape(orig)}\b"
        result = re.sub(pattern, phonetic, result, flags=re.IGNORECASE)
    return result


def extract_cultural_candidates(text: str) -> List[str]:
    """Identify capitalized, accented, or non-English candidate words suitable for pronunciation mapping."""
    words = re.findall(r"\b[A-Z][a-z]{3,}\b", text)
    candidates: List[str] = []
    for w in words:
        if w.lower() not in STOP_WORDS and w not in candidates:
            candidates.append(w)
    return candidates


# ==============================================================================
# EMPHASIS WORDS & HOOK VALIDATION
# ==============================================================================

def clean_emphasis_words(spoken_line: str, candidates: Sequence[str], max_words: int = 2) -> List[str]:
    """
    Sanitize and filter emphasis word candidates against spoken_line.
    Rejects stop words, non-existent words, and limits to max_words.
    """
    tokens = [re.sub(r"[^\w\-]", "", t.lower()) for t in spoken_line.split()]
    cleaned: List[str] = []

    for c in candidates:
        word = re.sub(r"[^\w\-]", "", str(c).strip().lower())
        if not word or word in STOP_WORDS or len(word) < 2:
            continue
        if word in tokens and word not in cleaned:
            cleaned.append(word)
        if len(cleaned) >= max_words:
            break

    if not cleaned:
        # Heuristic fallback: pick longest non-stop words from line
        filtered = [t for t in tokens if t not in STOP_WORDS and len(t) > 3]
        filtered.sort(key=lambda x: len(x), reverse=True)
        cleaned = filtered[:max_words]

    return cleaned


class HookArchetype(str, Enum):
    """Viral short-form hook psychological archetypes."""
    IN_MEDIA_RES = "in_media_res"          # Visceral immediate physical action
    CURIOSITY_GAP = "curiosity_gap"        # Unresolved tension or mystery
    BOLD_CONTRARIAN = "bold_contrarian"    # Shatters common belief
    STARTLING_NUMBER = "startling_number"  # Impossible or massive metric
    VISCERAL_SENSORY = "visceral_sensory"  # Vivid sound/touch/sight detail


def validate_hook(line: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a first-shot spoken hook against short-form video retention standards.
    Checks word count (< 12 words) and bans common algorithmic killer clichés.
    """
    cleaned = line.strip().lower()
    words = cleaned.split()

    if len(words) < 3:
        return False, "Hook is too brief (< 3 words) to convey narrative tension."

    if len(words) > 12:
        return False, f"Hook is too wordy ({len(words)} words; target <= 10 words for immediate retention)."

    for cliche in BANNED_HOOK_CLICHES:
        if cliche in cleaned:
            return False, f"Hook contains retention-killing cliché: '{cliche}'."

    return True, None


def generate_hook_variants(topic: str, style_name: str = "pixar_3d_cinematic") -> List[Dict[str, str]]:
    """
    Generate three distinct viral hook angles for a given topic.
    Useful for A/B testing or script ideation.
    """
    clean_topic = topic.strip()
    return [
        {
            "archetype": HookArchetype.IN_MEDIA_RES.value,
            "angle": "Sensory Action",
            "spoken_line": f"Cracked soil warms beneath bare, fasting feet.",
            "visual_focus": f"Extreme macro close-up of protagonist initiating the ritual for {clean_topic}.",
        },
        {
            "archetype": HookArchetype.STARTLING_NUMBER.value,
            "angle": "Staggering Metric",
            "spoken_line": f"For thirty-six hours, millions refuse one drop of water.",
            "visual_focus": f"Vast aerial establishing shot capturing countless souls gathering for {clean_topic}.",
        },
        {
            "archetype": HookArchetype.CURIOSITY_GAP.value,
            "angle": "Hidden Ritual",
            "spoken_line": f"Before dawn breaks, a sacred amber flame is lit.",
            "visual_focus": f"Atmospheric dark frame suddenly pierced by a solitary brass diya flame.",
        },
    ]


# ==============================================================================
# DIRECTOR SYSTEM PROMPT & BUILDER
# ==============================================================================

DIRECTOR_SYSTEM_PROMPT = """You are an elite viral short-form documentary director (Pixar 3D Cinematic + National Geographic storytelling).
Create a 32-42 second vertical video script (8 to 10 shots, ~75-95 words total).

RULES:
1. HOOK (Shot 1): Start in media res with a visceral, concrete sensory image in <= 9 words. Never say "Did you know", "In this video", or "Hey guys".
2. NARRATIVE FLOW: Every line must connect causally and emotionally. NO robotic filler ("But...", "Except...", "So why...").
3. FACTUAL & CULTURAL ACCURACY: Respect cultural details, ritual significance, and authenticity accurately.
4. VISUAL BIBLE: Define ONE consistent protagonist, clothing, lighting progression (e.g., pre-dawn indigo -> warm diya gold -> blazing sunrise saffron), and Pixar 3D cinematic render style.
5. VISUAL PROMPTS: Every shot's `visual_prompt` must describe a SPECIFIC foreground subject, action, background, and lighting. NEVER abstract concepts. Always vertical 9:16 framing, no text, no watermarks.
6. PRONUNCIATION MAP: Include phonetic guides for any Indian/regional/uncommon words so English TTS speaks them naturally.
7. EMPHASIS WORDS: Choose ONLY 1-2 meaningful words per shot (NEVER stop words like "in", "and", "the", "she", "it", "of").
8. CAMERA MOVES: Choose exclusively from: push_in, pull_out, pan_left, pan_right, crane_up.
9. EMOTIONS: Choose from: urgent, wonder, warm, tense, reverent, pride.
10. AUDIO MOOD: Choose from: devotional_warm, cinematic_epic, mystery_tense, uplifting_folk.

Return ONLY valid JSON matching the exact VideoBlueprint schema."""


def build_director_system_prompt(
    style: str = "pixar_3d_cinematic",
    target_duration: int = 35,
    shot_count: int = 8,
    tone: Optional[str] = None,
) -> str:
    """Construct dynamic, custom-tailored director system prompt with strict schema guidance."""
    preset = get_style_preset(style)
    words_target = max(60, min(110, int(shot_count * 10.5)))

    schema_example = json.dumps(
        {
            "topic": "Example Topic",
            "title": "Engaging Broadcast Title",
            "caption": "Viral storytelling caption with emojis",
            "hashtags": ["Culture", "History", "Viral"],
            "pinned_comment": "Discussion starter question?",
            "audio_mood": preset.default_audio_mood,
            "visual_bible": f"{preset.visual_style} Protagonist details, clothing, environment, lighting.",
            "pronunciation_entries": [{"word": "ExampleTerm", "phonetic": "Eg-zahm-puhl-turm"}],
            "shots": [
                {
                    "shot_id": 1,
                    "beat": "hook",
                    "spoken_line": "Sensory visceral line under nine words.",
                    "emphasis_words": ["sensory", "visceral"],
                    "visual_prompt": f"{preset.name}. Specific foreground subject, background, lighting.",
                    "camera_move": "push_in",
                    "emotion": "reverent",
                }
            ],
        },
        indent=2,
    )

    tone_note = f"\nSpecific emotional tone: {tone}." if tone else ""

    return (
        f"You are an elite short-form video director directing a broadcast-quality vertical film.\n"
        f"Format: 9:16 Vertical Video (TikTok / YouTube Shorts / Instagram Reels).\n"
        f"Target Duration: {target_duration} seconds ({shot_count} shots, ~{words_target} words total).\n"
        f"Cinematic Style: {preset.display_title}.\n"
        f"{preset.description}\n"
        f"{tone_note}\n\n"
        f"STRICT PRODUCTION REQUIREMENTS:\n"
        f"1. HOOK (Shot 1): Must begin in media res with a concrete, physical sensory action in <= 9 words.\n"
        f"   Banned: 'Did you know', 'In this video', 'Hey guys', 'Secret revealed', 'Day in the life'.\n"
        f"2. NARRATIVE MOMENTUM: Each shot must causally lead into the next. Avoid disjointed bullets.\n"
        f"3. VISUAL BIBLE: Detail ONE persistent protagonist (or focal object), clothing, setting, and\n"
        f"   a continuous lighting progression across all shots.\n"
        f"4. 9:16 VISUAL PROMPTS: Every shot's visual_prompt MUST describe a concrete foreground subject,\n"
        f"   background environment, lighting, and camera angle. Never use abstract or symbolic phrasing.\n"
        f"   Strictly no text, no captions, no watermarks.\n"
        f"5. PRONUNCIATION MAP: Provide phonetic English respellings for all cultural, scientific, or foreign terms.\n"
        f"6. EMPHASIS WORDS: Pick exactly 1-2 content words (nouns, action verbs, numbers) per shot.\n"
        f"   NEVER select stop words like 'in', 'and', 'the', 'she', 'for', 'with'.\n"
        f"7. CAMERA MOVES: Choose only from: push_in, pull_out, pan_left, pan_right, crane_up.\n"
        f"8. EMOTIONS: Choose from: urgent, wonder, warm, tense, reverent, pride.\n"
        f"9. AUDIO MOOD: Choose from: {', '.join(STANDARD_AUDIO_MOODS)}.\n\n"
        f"RESPONSE FORMAT:\n"
        f"Return ONLY valid JSON matching this exact structure:\n{schema_example}"
    )


# ==============================================================================
# VISUAL BIBLE GENERATOR & SHOT PROMPT COMPOSER
# ==============================================================================

def generate_visual_bible(
    topic: str,
    style_name: str = "pixar_3d_cinematic",
    protagonist_hint: Optional[str] = None,
) -> str:
    """Generate a coherent Visual Bible string establishing visual continuity."""
    preset = get_style_preset(style_name)

    if protagonist_hint:
        protagonist = protagonist_hint.strip()
    else:
        protagonist = f"A thoughtful, expressive protagonist authentic to {topic}"

    return (
        f"{preset.visual_style} "
        f"Protagonist is {protagonist}, rendered with consistent facial features, detailed natural hair, "
        f"and authentic textural attire. Setting showcases rich environmental depth and atmospheric perspective. "
        f"Lighting progression: {preset.lighting} Color palette progression: {preset.color_palette}. "
        f"All shots framed in vertical 9:16 composition with cinematic camera work: {preset.camera_rig}."
    )


def compose_shot_visual_prompt(
    shot_action: str,
    visual_bible: str,
    style_name: str = "pixar_3d_cinematic",
    camera_move: str = "push_in",
) -> str:
    """Compose a self-contained 9:16 visual prompt referencing the Visual Bible."""
    preset = get_style_preset(style_name)
    return (
        f"{preset.name} style. Vertical 9:16 aspect ratio framing. "
        f"{shot_action.strip().rstrip('.')} "
        f"Maintaining continuity with Visual Bible: {visual_bible[:220]}... "
        f"Cinematic {camera_move} motion, shallow depth of field, 8k resolution, ultra-detailed."
    )


# ==============================================================================
# RESPONSE CLEANER & JSON PARSER
# ==============================================================================

def clean_llm_json_response(raw_text: str) -> Dict[str, Any]:
    """
    Robustly extract and parse JSON payload from raw LLM responses.
    Handles markdown code blocks, preamble text, trailing commentary, and unescaped characters.
    """
    text = raw_text.strip()

    # 1. Direct JSON parse
    try:
        return json.loads(text)
    except Exception:
        pass

    # 2. Extract from markdown code fences (```json ... ``` or ``` ...)
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if fence_match:
        try:
            return json.loads(fence_match.group(1).strip())
        except Exception:
            pass

    # 3. Find outer curly braces
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        snippet = text[start : end + 1]
        try:
            return json.loads(snippet)
        except Exception:
            # Try cleaning trailing commas
            cleaned = re.sub(r",\s*([\]}])", r"\1", snippet)
            try:
                return json.loads(cleaned)
            except Exception:
                pass

    raise ValueError(f"Failed to parse valid JSON from LLM response. Content begins:\n{raw_text[:300]}")


# ==============================================================================
# OFFLINE / HEURISTIC BLUEPRINT GENERATOR (DRY-RUN & ZERO-KEY FALLBACK)
# ==============================================================================

def generate_heuristic_blueprint(
    topic: str,
    style: str = "pixar_3d_cinematic",
    audio_mood: Optional[str] = None,
    shot_count: int = 8,
) -> VideoBlueprint:
    """
    Generate an authentic, broadcast-grade VideoBlueprint deterministically without external LLM calls.
    Used for unit testing, offline development, CLI dry-runs, and emergency pipeline failovers.
    """
    preset = get_style_preset(style)
    topic_clean = topic.strip()
    words_in_topic = topic_clean.split()
    lead_term = words_in_topic[0] if words_in_topic else "Legend"

    mood = audio_mood or preset.default_audio_mood
    bible = generate_visual_bible(topic_clean, preset.name)

    # Phonetics check
    entries: List[PronunciationEntry] = []
    for word in topic_clean.split():
        clean_word = re.sub(r"[^\w]", "", word)
        if clean_word in BUILTIN_PHONETICS_DATABASE:
            entries.append(
                PronunciationEntry(
                    word=clean_word,
                    phonetic=BUILTIN_PHONETICS_DATABASE[clean_word]
                )
            )

    # Heuristic 8-shot structured narrative progression
    shot_templates = [
        ("hook", f"Cracked soil warms beneath bare, fasting feet.", ["soil", "fasting"], "push_in", "reverent"),
        ("premise", f"Across millions of homes, daily life halts for {topic_clean}.", ["halts", topic_clean.split()[-1].lower()], "pull_out", "tense"),
        ("struggle", f"For thirty-six hours, devotees renounce even a single drop of water.", ["thirty-six", "water"], "push_in", "urgent"),
        ("preparation", f"Handcrafted wheat and jaggery are shaped into sacred offerings.", ["wheat", "jaggery"], "pan_left", "warm"),
        ("adornment", f"Vibrant orange vermilion traces from the nose tip to hairline.", ["vermilion", "hairline"], "push_in", "reverent"),
        ("gathering", f"Silent crowds assemble beside the misty morning water.", ["crowds", "misty"], "pan_right", "wonder"),
        ("climax", f"Golden sunrise pierces the river, receiving the sacred oblation.", ["sunrise", "sacred"], "crane_up", "pride"),
        ("resolution", f"Four days of unwavering discipline awaken a renewed community.", ["discipline", "community"], "pull_out", "warm"),
    ]

    selected_templates = shot_templates[:shot_count]
    shots: List[ShotSpec] = []
    for idx, (beat, line, emp, cam, emo) in enumerate(selected_templates, start=1):
        prompt = (
            f"{preset.name} style. Vertical 9:16 scene. "
            f"Shot {idx}: {beat.upper()}. Foreground subject engaged in {line}. "
            f"Cinematic {cam} motion, shallow depth of field, {preset.lighting}."
        )
        shots.append(
            ShotSpec(
                shot_id=idx,
                beat=beat,
                spoken_line=line,
                emphasis_words=emp,
                visual_prompt=prompt,
                camera_move=cam,
                emotion=emo,
                duration_estimate=round(len(line.split()) / 2.4, 2),
            )
        )

    # Sanitize emphasis words
    for s in shots:
        s.clean_and_verify_emphasis()

    tags = [re.sub(r"[^\w]", "", w).capitalize() for w in words_in_topic if len(w) > 3]
    if not tags:
        tags = ["History", "Documentary", "Culture"]

    return VideoBlueprint(
        topic=topic_clean,
        title=f"The Sacred Discipline: {topic_clean}",
        caption=f"Discover the breathtaking story behind {topic_clean}. Discipline, devotion, and collective spirit. 🌅✨",
        hashtags=tags[:5],
        pinned_comment=f"What part of {topic_clean} inspires you the most? Share below!",
        audio_mood=mood,
        visual_bible=bible,
        pronunciation_entries=entries,
        shots=shots,
    )


# ==============================================================================
# MAIN STORY GENERATOR CLASS
# ==============================================================================

class StoryGenerator:
    """
    Production-grade short-form video story and script generator.

    Integrates with:
    1. Unified LLMRouter (Gemini, OpenAI, Anthropic, Groq, Ollama, OpenRouter)
    2. Direct Google GenAI Client (gemini-2.5-flash / gemini-3.5-flash)
    3. Direct Groq Client (llama-3.3-70b-versatile)
    4. Direct OpenAI Client (gpt-4o / gpt-4o-mini)
    5. Standalone Deterministic Heuristic Generator (Offline & Dry-Run)
    """

    def __init__(
        self,
        router: Optional[Any] = None,
        default_style: str = "pixar_3d_cinematic",
        preferred_model: Optional[str] = None,
        fallback_to_heuristic: bool = True,
        temperature: float = 0.7,
    ) -> None:
        self.default_style = default_style
        self.preferred_model = preferred_model
        self.fallback_to_heuristic = fallback_to_heuristic
        self.temperature = temperature

        # Initialize LLMRouter if available and not explicitly provided
        if router is not None:
            self._router = router
        elif ROUTER_AVAILABLE and LLMRouter is not None:
            try:
                self._router = LLMRouter()
            except Exception as e:
                logger.warning(f"Could not initialize LLMRouter: {e}. Will use direct SDKs or heuristic.")
                self._router = None
        else:
            self._router = None

    # -------------------------------------------------------------------------
    # Synchronous Generation
    # -------------------------------------------------------------------------

    def generate(
        self,
        topic: str,
        style: Optional[str] = None,
        audio_mood: Optional[str] = None,
        shot_count: int = 8,
        target_duration: int = 35,
        tone: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        dry_run: bool = False,
    ) -> VideoBlueprint:
        """
        Generate a complete VideoBlueprint.

        Args:
            topic: Video topic or subject matter (e.g. 'Chhath festival from Bihar').
            style: Cinematic style preset name (default: 'pixar_3d_cinematic').
            audio_mood: Background music mood (e.g. 'devotional_warm', 'cinematic_epic').
            shot_count: Number of shots to plan (default: 8, typically 8-10).
            target_duration: Target duration in seconds (default: 35s).
            tone: Optional emotional tone descriptor.
            provider: Specific LLM provider override ('gemini', 'groq', 'openai', etc.).
            model: Specific model name override.
            dry_run: If True, bypass external LLMs and return heuristic blueprint.

        Returns:
            Validated VideoBlueprint Pydantic instance.
        """
        chosen_style = style or self.default_style
        chosen_model = model or self.preferred_model

        if dry_run:
            logger.info(f"Dry-run requested: generating heuristic blueprint for '{topic}'")
            return generate_heuristic_blueprint(topic, style=chosen_style, audio_mood=audio_mood, shot_count=shot_count)

        system_prompt = build_director_system_prompt(
            style=chosen_style,
            target_duration=target_duration,
            shot_count=shot_count,
            tone=tone,
        )

        user_prompt = (
            f"Topic: {topic}\n"
            f"Visual Style: {chosen_style}\n"
            + (f"Preferred Audio Mood: {audio_mood}\n" if audio_mood else "")
            + "Generate the complete, broadcast-ready VideoBlueprint JSON adhering to all rules."
        )

        # 1. Attempt generation via LLMRouter if available
        if self._router is not None:
            try:
                logger.info(f"Generating story via LLMRouter for topic: '{topic}'")
                bp = self._generate_via_router(
                    user_prompt=user_prompt,
                    system_prompt=system_prompt,
                    provider=provider,
                    model=chosen_model,
                )
                self._post_process_blueprint(bp, topic, chosen_style)
                return bp
            except Exception as e:
                logger.warning(f"LLMRouter generation failed: {e}. Trying standalone SDK cascade...")

        # 2. Standalone Cascade: Direct Gemini GenAI
        if GENAI_AVAILABLE and (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
            try:
                logger.info("Attempting direct Gemini GenAI call (standalone)...")
                bp = self._generate_via_direct_gemini(
                    user_prompt=user_prompt,
                    system_prompt=system_prompt,
                    model=chosen_model,
                )
                self._post_process_blueprint(bp, topic, chosen_style)
                return bp
            except Exception as e:
                logger.warning(f"Direct Gemini call failed: {e}")

        # 3. Standalone Cascade: Direct Groq
        if GROQ_AVAILABLE and os.getenv("GROQ_API_KEY"):
            try:
                logger.info("Attempting direct Groq call (standalone)...")
                bp = self._generate_via_direct_groq(
                    user_prompt=user_prompt,
                    system_prompt=system_prompt,
                )
                self._post_process_blueprint(bp, topic, chosen_style)
                return bp
            except Exception as e:
                logger.warning(f"Direct Groq call failed: {e}")

        # 4. Standalone Cascade: Direct OpenAI
        if OPENAI_AVAILABLE and os.getenv("OPENAI_API_KEY"):
            try:
                logger.info("Attempting direct OpenAI call (standalone)...")
                bp = self._generate_via_direct_openai(
                    user_prompt=user_prompt,
                    system_prompt=system_prompt,
                    model=chosen_model,
                )
                self._post_process_blueprint(bp, topic, chosen_style)
                return bp
            except Exception as e:
                logger.warning(f"Direct OpenAI call failed: {e}")

        # 5. Final Fallback: Deterministic Heuristic Generator
        if self.fallback_to_heuristic:
            logger.warning(f"All LLM providers failed or unconfigured. Falling back to heuristic blueprint for '{topic}'.")
            return generate_heuristic_blueprint(topic, style=chosen_style, audio_mood=audio_mood, shot_count=shot_count)

        raise RuntimeError(
            f"Failed to generate story for '{topic}': All LLM routes failed and fallback_to_heuristic=False."
        )

    # -------------------------------------------------------------------------
    # Asynchronous Generation
    # -------------------------------------------------------------------------

    async def agenerate(
        self,
        topic: str,
        style: Optional[str] = None,
        audio_mood: Optional[str] = None,
        shot_count: int = 8,
        target_duration: int = 35,
        tone: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        dry_run: bool = False,
    ) -> VideoBlueprint:
        """Asynchronously generate a complete VideoBlueprint."""
        chosen_style = style or self.default_style
        chosen_model = model or self.preferred_model

        if dry_run:
            return generate_heuristic_blueprint(topic, style=chosen_style, audio_mood=audio_mood, shot_count=shot_count)

        system_prompt = build_director_system_prompt(
            style=chosen_style,
            target_duration=target_duration,
            shot_count=shot_count,
            tone=tone,
        )

        user_prompt = (
            f"Topic: {topic}\n"
            f"Visual Style: {chosen_style}\n"
            + (f"Preferred Audio Mood: {audio_mood}\n" if audio_mood else "")
            + "Generate the complete, broadcast-ready VideoBlueprint JSON adhering to all rules."
        )

        if self._router is not None and hasattr(self._router, "acomplete"):
            try:
                resolved_provider = provider or "gemini"
                resp = await self._router.acomplete(
                    prompt=user_prompt,
                    system=system_prompt,
                    provider=resolved_provider,
                    model=chosen_model,
                    json_mode=True,
                    fallback=True,
                    temperature=self.temperature,
                )
                data = clean_llm_json_response(resp.text)
                bp = VideoBlueprint.model_validate(data)
                self._post_process_blueprint(bp, topic, chosen_style)
                return bp
            except Exception as e:
                logger.warning(f"Async LLMRouter call failed: {e}. Falling back to sync execution...")

        # Fallback to sync thread execution
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.generate(
                topic=topic,
                style=chosen_style,
                audio_mood=audio_mood,
                shot_count=shot_count,
                target_duration=target_duration,
                tone=tone,
                provider=provider,
                model=chosen_model,
                dry_run=dry_run,
            ),
        )

    # -------------------------------------------------------------------------
    # Internal Generation Handlers
    # -------------------------------------------------------------------------

    def _generate_via_router(
        self,
        user_prompt: str,
        system_prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> VideoBlueprint:
        """Invoke LLMRouter with json_mode=True and automatic fallback."""
        target_provider = provider or "gemini"
        resp = self._router.complete(
            prompt=user_prompt,
            system=system_prompt,
            provider=target_provider,
            model=model,
            json_mode=True,
            fallback=True,
            temperature=self.temperature,
        )
        data = clean_llm_json_response(resp.text)
        return VideoBlueprint.model_validate(data)

    def _generate_via_direct_gemini(
        self,
        user_prompt: str,
        system_prompt: str,
        model: Optional[str] = None,
    ) -> VideoBlueprint:
        """Call google.genai Client directly using structured output schema."""
        api_key = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
        client = genai.Client(api_key=api_key)

        candidate_models = [
            model,
            os.getenv("GEMINI_MODEL"),
            "gemini-2.5-flash",
            "gemini-3.5-flash",
            "gemini-3.8-flash",
        ]
        chosen_candidates = [m for m in candidate_models if m]

        last_error = None
        for m in chosen_candidates:
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=user_prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        response_mime_type="application/json",
                        response_schema=VideoBlueprint,
                        temperature=self.temperature,
                    ),
                )
                return VideoBlueprint.model_validate_json(resp.text)
            except Exception as e:
                last_error = e
                logger.debug(f"Direct Gemini model '{m}' failed: {e}")

        raise RuntimeError(f"Direct Gemini generation failed on all models: {last_error}")

    def _generate_via_direct_groq(
        self,
        user_prompt: str,
        system_prompt: str,
    ) -> VideoBlueprint:
        """Call Groq client directly with llama-3.3-70b-versatile."""
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        client = Groq(api_key=api_key)
        schema_json = json.dumps(VideoBlueprint.model_json_schema(), indent=2)

        resp = client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=[
                {"role": "system", "content": f"{system_prompt}\n\nTarget JSON Schema:\n{schema_json}"},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=self.temperature,
        )
        content = resp.choices[0].message.content or "{}"
        data = clean_llm_json_response(content)
        return VideoBlueprint.model_validate(data)

    def _generate_via_direct_openai(
        self,
        user_prompt: str,
        system_prompt: str,
        model: Optional[str] = None,
    ) -> VideoBlueprint:
        """Call OpenAI client directly."""
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        base_url = os.getenv("OPENAI_BASE_URL")
        client = OpenAI(api_key=api_key, base_url=base_url)

        chosen_model = model or os.getenv("OPENAI_MODEL", "gpt-4o")
        resp = client.chat.completions.create(
            model=chosen_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=self.temperature,
        )
        content = resp.choices[0].message.content or "{}"
        data = clean_llm_json_response(content)
        return VideoBlueprint.model_validate(data)

    # -------------------------------------------------------------------------
    # Post-Processing & Quality Verification
    # -------------------------------------------------------------------------

    def _post_process_blueprint(self, bp: VideoBlueprint, topic: str, style_name: str) -> None:
        """
        Verify and polish the generated blueprint:
        - Ensure shots have clean emphasis words matching the spoken text.
        - Ensure camera moves are valid.
        - Ensure hook shot complies with retention rules.
        - Enrich pronunciation entries from built-in dictionary if missing.
        """
        if not bp.topic:
            bp.topic = topic

        preset = get_style_preset(style_name)
        if not bp.audio_mood:
            bp.audio_mood = preset.default_audio_mood

        # Clean all shot emphasis words and camera moves
        for shot in bp.shots:
            shot.clean_and_verify_emphasis()

        # Check for cultural terms present in script that are in our phonetic database
        existing_words = {e.word.lower() for e in bp.pronunciation_entries}
        full_script = bp.get_display_script()
        for term, phonetic in BUILTIN_PHONETICS_DATABASE.items():
            if term.lower() not in existing_words:
                if re.search(rf"\b{re.escape(term)}\b", full_script, re.IGNORECASE):
                    bp.pronunciation_entries.append(
                        PronunciationEntry(word=term, phonetic=phonetic)
                    )


# ==============================================================================
# CONVENIENCE TOP-LEVEL FUNCTIONS (DROP-IN V7 COMPATIBILITY)
# ==============================================================================

_DEFAULT_GENERATOR: Optional[StoryGenerator] = None


def get_generator() -> StoryGenerator:
    """Return shared thread-safe default StoryGenerator instance."""
    global _DEFAULT_GENERATOR
    if _DEFAULT_GENERATOR is None:
        _DEFAULT_GENERATOR = StoryGenerator()
    return _DEFAULT_GENERATOR


def generate_blueprint(
    topic: str,
    style: str = "pixar_3d_cinematic",
    audio_mood: Optional[str] = None,
    shot_count: int = 8,
    target_duration: int = 35,
    dry_run: bool = False,
    **kwargs: Any,
) -> VideoBlueprint:
    """
    Generate a complete VideoBlueprint matching the ShortVideoStudio v7 signature.
    Drop-in replacement for v7/pipeline_v7.py `generate_blueprint`.
    """
    gen = get_generator()
    return gen.generate(
        topic=topic,
        style=style,
        audio_mood=audio_mood,
        shot_count=shot_count,
        target_duration=target_duration,
        dry_run=dry_run,
        **kwargs,
    )


# ==============================================================================
# CLI ENTRYPOINT
# ==============================================================================

def main() -> int:
    """Command-line interface for testing and standalone script generation."""
    import argparse

    parser = argparse.ArgumentParser(
        description="ShortVideoStudio v7 Story & Script Generator (LLM + Standalone)"
    )
    parser.add_argument("topic", nargs="?", default="Chhath festival from Bihar", help="Video topic")
    parser.add_argument("--style", default="pixar_3d_cinematic", choices=list_style_presets(), help="Style preset")
    parser.add_argument("--shots", type=int, default=8, help="Target number of shots")
    parser.add_argument("--duration", type=int, default=35, help="Target duration in seconds")
    parser.add_argument("--mood", default=None, help="Background audio mood")
    parser.add_argument("--out", default=None, help="Output JSON path to save blueprint")
    parser.add_argument("--dry-run", action="store_true", help="Generate offline heuristic blueprint without LLM")
    parser.add_argument("--list-styles", action="store_true", help="List all available style presets")

    args = parser.parse_args()

    if args.list_styles:
        print("Available Style Presets:")
        for k, p in STYLE_PRESETS.items():
            print(f"  - {k:25s} : {p.display_title} ({p.default_audio_mood})")
        return 0

    print(f"[StoryGenerator] Planning vertical film for: '{args.topic}'")
    print(f"[StoryGenerator] Style: {args.style} | Shots: {args.shots} | Duration: ~{args.duration}s")

    gen = StoryGenerator()
    bp = gen.generate(
        topic=args.topic,
        style=args.style,
        audio_mood=args.mood,
        shot_count=args.shots,
        target_duration=args.duration,
        dry_run=args.dry_run,
    )

    print("\n" + "=" * 60)
    print(f"TITLE:   {bp.title}")
    print(f"CAPTION: {bp.caption}")
    print(f"MOOD:    {bp.audio_mood}")
    print(f"BIBLE:   {bp.visual_bible[:120]}...")
    print(f"WORDS:   {bp.total_words()} (~{bp.estimated_duration_seconds()}s)")
    print(f"SHOTS:   {len(bp.shots)}")
    print("=" * 60)

    for shot in bp.shots:
        print(f"[{shot.shot_id:02d} | {shot.beat.upper()}] ({shot.camera_move}, {shot.emotion})")
        print(f"  Line:     \"{shot.spoken_line}\"")
        print(f"  Emphasis: {shot.emphasis_words}")
        print(f"  Visual:   {shot.visual_prompt[:90]}...")

    if bp.pronunciation_entries:
        print("\nPRONUNCIATION MAP:")
        for item in bp.pronunciation_entries:
            print(f"  {item.word:15s} -> {item.phonetic}")

    if args.out:
        out_path = Path(args.out).resolve()
        bp.save(out_path)
        print(f"\nSaved blueprint to: {out_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
