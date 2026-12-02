from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from knowledge_engine import knowledge

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")

class CharacterBibleEngine:
    """Layer 1 & Layer 7: Character Bible & Consistency Manager."""
    def __init__(self):
        self._characters = knowledge._cache.get("character_bible", {}).get("characters", {})

    def get_character(self, char_id: str) -> dict[str, Any]:
        return self._characters.get(char_id, {})

    def get_anchor(self, char_id: str) -> str:
        char = self.get_character(char_id)
        return char.get("visual_anchor", "expressive character, 3D animated feature film aesthetic")

    def get_emotion_range(self, char_id: str) -> list[str]:
        return self.get_character(char_id).get("emotion_range", ["curiosity_1", "shock_1"])


class EmotionEngine:
    """Layer 2 & Layer 3: Emotion Engine & 30+ Expression Library."""
    def __init__(self):
        self._expressions = knowledge._cache.get("expression_database", {}).get("expressions", {})

    def get_expression(self, expr_id: str) -> dict[str, Any]:
        return self._expressions.get(expr_id, {})

    def get_prompt_snippet(self, expr_id: str) -> str:
        return self.get_expression(expr_id).get("prompt_snippet", "emotional facial expression")

    def get_anatomical_cues(self, expr_id: str) -> dict[str, str]:
        expr = self.get_expression(expr_id)
        return {
            "brows": expr.get("brows", "arched"),
            "eyes": expr.get("eyes", "wide"),
            "mouth": expr.get("mouth", "parted"),
            "body": expr.get("body", "tense"),
        }


class ShotPlanner:
    """Layer 4 & Layer 8: Cinematic Shot Planner & Viral Frame Density."""
    def __init__(self):
        self._shots = knowledge._cache.get("shot_planner", {}).get("shot_types", {})
        self._rules = knowledge._cache.get("shot_planner", {}).get("frame_density_rules", {})

    def get_shot(self, shot_code: str) -> dict[str, Any]:
        for k, v in self._shots.items():
            if k == shot_code or v.get("code") == shot_code:
                return v
        return self._shots.get("closeup", {})

    def validate_frame_density(self, shot_list: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(shot_list)
        if total == 0:
            return {"valid": False, "stats": {}}
        counts = {"story_scene": 0, "facial_expressions": 0, "environmental_detail": 0, "typography_cards": 0}
        for s in shot_list:
            cat = s.get("category", "story_scene")
            counts[cat] = counts.get(cat, 0) + 1

        stats = {k: round((v / total) * 100, 1) for k, v in counts.items()}
        # Target: 40% scene, 30% face, 20% env, 10% card
        valid = stats["facial_expressions"] >= 25.0 and stats["story_scene"] >= 35.0
        return {"valid": valid, "stats": stats, "counts": counts}


class EmotionPromptGenerator:
    """Layer 6: Emotion-to-Image Prompt Synthesizer."""
    def __init__(self, char_engine: CharacterBibleEngine, emo_engine: EmotionEngine, shot_planner: ShotPlanner):
        self.char_engine = char_engine
        self.emo_engine = emo_engine
        self.shot_planner = shot_planner

    def generate_prompt(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        scene_desc: str,
        lighting: str = "cinematic atmospheric lighting, soft subsurface scattering, 8k render, octane render"
    ) -> str:
        char_anchor = self.char_engine.get_anchor(char_id)
        expr_snippet = self.emo_engine.get_prompt_snippet(expr_id)
        shot = self.shot_planner.get_shot(shot_code)
        shot_tag = f"{shot.get('code', 'CU')} ({shot.get('focal_length', '50mm')})"
        depth = shot.get("depth_of_field", "shallow depth of field")

        prompt = (
            f"3D animated feature film aesthetic, award-winning cinematic animation, "
            f"{shot_tag}, {char_anchor}, {expr_snippet}, {scene_desc}, "
            f"{depth}, {lighting}, highly detailed expressive facial micro-geometry, "
            f"subsurface scattering skin, masterpiece, 9:16 vertical composition, no text, no watermark"
        )
        return prompt

    def generate_flux_prompt(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        scene_desc: str,
    ) -> str:
        """Generates natural language prompt tailored for FLUX.1-dev rectified flow model."""
        char_anchor = self.char_engine.get_anchor(char_id)
        expr_snippet = self.emo_engine.get_prompt_snippet(expr_id)
        shot = self.shot_planner.get_shot(shot_code)
        shot_tag = f"{shot.get('code', 'CU')} shot captured with {shot.get('focal_length', '50mm')} lens"
        return (
            f"A 3D animated cinematic feature film vertical frame. {shot_tag}. "
            f"{char_anchor}. The character exhibits {expr_snippet}. Setting: {scene_desc}. "
            f"Volumetric rim light, soft shadows, lifelike subsurface scattering, crisp pupil catch-lights. "
            f"Rendered in high dynamic range, hyper-detailed skin textures, emotional storytelling realism."
        )

    def generate_sdxl_lora_prompt(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        scene_desc: str,
        lora_weight: float = 0.85
    ) -> dict[str, str]:
        """Generates prompt with explicit LoRA syntax for SDXL (Juggernaut / RealVisXL / DreamShaper)."""
        char_anchor = self.char_engine.get_anchor(char_id)
        expr_snippet = self.emo_engine.get_prompt_snippet(expr_id)
        shot = self.shot_planner.get_shot(shot_code)
        lora_tag = f"<lora:emotion_{expr_id}_v1:{lora_weight}>"
        pos = (
            f"3D animated feature film aesthetic, {shot.get('code', 'CU')}, {char_anchor}, "
            f"{lora_tag}, {expr_snippet}, {scene_desc}, cinematic lighting, subsurface scattering, 8k, octane render"
        )
        neg = "ugly, deformed eyes, extra fingers, cartoonish flat shading, text, watermark, blurry, lowres, logo"
        return {"positive": pos, "negative": neg}


class ReactionShotRenderer:
    """
    Renders high-intensity 3D animated feature film emotional reaction frames.
    Combines 3D character shading, intense eye highlights, volumetric spotlights,
    depth-of-field blur, and anatomical expression geometry.
    """
    def __init__(self, char_engine: CharacterBibleEngine, emo_engine: EmotionEngine):
        self.char_engine = char_engine
        self.emo_engine = emo_engine

    def render_reaction_frame(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        bg_theme: str,
        badge_text: str,
        out_path: Path,
        tear_drop: bool = False,
        screen_glow_color: tuple[int, int, int] | None = None
    ) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        w, h = 1080, 1920
        im = Image.new("RGB", (w, h), (11, 19, 30))
        draw = ImageDraw.Draw(im)

        # 1. Atmospheric Background with Volumetric Light Cone
        if bg_theme == "attic_dark":
            bg_top = (8, 12, 20)
            bg_bot = (18, 24, 38)
            beam_color = (250, 204, 21, 35) # golden sunbeam
        elif bg_theme == "landfill_chaos":
            bg_top = (28, 20, 18)
            bg_bot = (15, 23, 42)
            beam_color = (245, 158, 11, 40)
        elif bg_theme == "auditorium_ovation":
            bg_top = (12, 38, 28)
            bg_bot = (10, 18, 28)
            beam_color = (52, 211, 153, 50) # theatrical spotlight
        else:
            bg_top = (15, 23, 42)
            bg_bot = (7, 12, 22)
            beam_color = (56, 189, 248, 35)

        # Vertical Gradient Background
        for y in range(h):
            prog = y / float(h)
            r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * prog)
            g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * prog)
            b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * prog)
            draw.line([(0, y), (w, y)], fill=(r, g, b))

        # Spotlight Beam
        beam_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        b_draw = ImageDraw.Draw(beam_layer)
        b_draw.polygon([(w // 2, 0), (w + 200, h), (w // 2 - 400, h)], fill=beam_color)
        im = Image.alpha_composite(im.convert("RGBA"), beam_layer).convert("RGB")
        draw = ImageDraw.Draw(im)

        # 2. Cinematic Character Silhouette & 3D Shading
        char = self.char_engine.get_character(char_id)
        cues = self.emo_engine.get_anatomical_cues(expr_id)

        # Positioning based on shot_code: ECU = giant face filling 75% height; RCU = 60%; CU = 50%
        if shot_code == "ECU":
            head_cx, head_cy = w // 2, int(h * 0.44)
            head_rx, head_ry = 340, 420
        elif shot_code == "RCU":
            head_cx, head_cy = w // 2, int(h * 0.46)
            head_rx, head_ry = 280, 350
        else: # CU / MS
            head_cx, head_cy = w // 2, int(h * 0.48)
            head_rx, head_ry = 230, 290

        # Shoulders / Torso
        torso_color = (25, 42, 68) if "blue" in char.get("clothes", {}).get("top", "") else (45, 55, 72)
        draw.ellipse([(head_cx - head_rx - 160, head_cy + head_ry - 80), (head_cx + head_rx + 160, h + 200)], fill=torso_color)

        # Face base with soft 3D skin tone
        skin_base = (210, 160, 130) if "aarav" in char_id or "rahul" in char_id else (195, 150, 125)
        draw.ellipse([(head_cx - head_rx, head_cy - head_ry), (head_cx + head_rx, head_cy + head_ry)], fill=skin_base)

        # Hair
        hair_color = (20, 24, 30) if not "silver" in char.get("hair", {}).get("color", "") else (200, 205, 215)
        draw.ellipse([(head_cx - head_rx - 15, head_cy - head_ry - 40), (head_cx + head_rx + 15, head_cy - int(head_ry * 0.15))], fill=hair_color)

        # Beard if applicable
        if "beard" in char.get("face", {}).get("features", ""):
            draw.ellipse([(head_cx - int(head_rx * 0.65), head_cy + int(head_ry * 0.35)), (head_cx + int(head_rx * 0.65), head_cy + head_ry + 10)], fill=(30, 32, 40))

        # Glasses if Rahul
        if "glasses" in char.get("face", {}).get("eyes", ""):
            draw.ellipse([(head_cx - 190, head_cy - 70), (head_cx - 30, head_cy + 90)], outline=(15, 20, 25), width=10)
            draw.ellipse([(head_cx + 30, head_cy - 70), (head_cx + 190, head_cy + 90)], outline=(15, 20, 25), width=10)
            draw.line([(head_cx - 30, head_cy + 10), (head_cx + 30, head_cy + 10)], fill=(15, 20, 25), width=8)

        # 3. Micro-Emotional Features: Eyes & Brows (The soul of 3D feature animation)
        eye_y = head_cy + 10
        eye_spacing = int(head_rx * 0.44)

        # Brows
        brow_y = eye_y - 85
        if "shock" in expr_id:
            # Raised arched brows
            draw.arc([(head_cx - eye_spacing - 70, brow_y - 30), (head_cx - eye_spacing + 70, brow_y + 30)], start=190, end=350, fill=(30, 35, 45), width=12)
            draw.arc([(head_cx + eye_spacing - 70, brow_y - 30), (head_cx + eye_spacing + 70, brow_y + 30)], start=190, end=350, fill=(30, 35, 45), width=12)
        elif "sadness" in expr_id or "crying" in expr_id:
            # Sorrow knot brows (angled up in center)
            draw.line([(head_cx - eye_spacing - 60, brow_y + 15), (head_cx - 15, brow_y - 25)], fill=(30, 35, 45), width=12)
            draw.line([(head_cx + 15, brow_y - 25), (head_cx + eye_spacing + 60, brow_y + 15)], fill=(30, 35, 45), width=12)
        elif "rage" in expr_id:
            # Angled down fierce brows
            draw.line([(head_cx - eye_spacing - 60, brow_y - 25), (head_cx - 15, brow_y + 20)], fill=(30, 35, 45), width=14)
            draw.line([(head_cx + 15, brow_y + 20), (head_cx + eye_spacing + 60, brow_y - 25)], fill=(30, 35, 45), width=14)
        else: # curiosity / calm
            draw.arc([(head_cx - eye_spacing - 60, brow_y - 35), (head_cx - eye_spacing + 60, brow_y + 25)], start=190, end=350, fill=(30, 35, 45), width=10)
            draw.arc([(head_cx + eye_spacing - 60, brow_y - 15), (head_cx + eye_spacing + 60, brow_y + 35)], start=190, end=350, fill=(30, 35, 45), width=10)

        # Sclera (Whites of eyes)
        eye_w, eye_h = (80, 95) if "shock" in expr_id else (70, 70)
        draw.ellipse([(head_cx - eye_spacing - eye_w, eye_y - eye_h), (head_cx - eye_spacing + eye_w, eye_y + eye_h)], fill=(245, 248, 252))
        draw.ellipse([(head_cx + eye_spacing - eye_w, eye_y - eye_h), (head_cx + eye_spacing + eye_w, eye_y + eye_h)], fill=(245, 248, 252))

        # Irises (Deep Warm Brown or Sparkling)
        iris_r = 44
        draw.ellipse([(head_cx - eye_spacing - iris_r, eye_y - iris_r), (head_cx - eye_spacing + iris_r, eye_y + iris_r)], fill=(75, 45, 25))
        draw.ellipse([(head_cx + eye_spacing - iris_r, eye_y - iris_r), (head_cx + eye_spacing + iris_r, eye_y + iris_r)], fill=(75, 45, 25))

        # Pupils (Dilated)
        pupil_r = 26 if "shock" in expr_id or "fear" in expr_id else 20
        draw.ellipse([(head_cx - eye_spacing - pupil_r, eye_y - pupil_r), (head_cx - eye_spacing + pupil_r, eye_y + pupil_r)], fill=(12, 12, 16))
        draw.ellipse([(head_cx + eye_spacing - pupil_r, eye_y - pupil_r), (head_cx + eye_spacing + pupil_r, eye_y + pupil_r)], fill=(12, 12, 16))

        # Catch-light Highlights (Essential Soul & Life Spark)
        draw.ellipse([(head_cx - eye_spacing - 16, eye_y - 20), (head_cx - eye_spacing - 2, eye_y - 6)], fill=(255, 255, 255))
        draw.ellipse([(head_cx + eye_spacing - 16, eye_y - 20), (head_cx + eye_spacing - 2, eye_y - 6)], fill=(255, 255, 255))
        draw.ellipse([(head_cx - eye_spacing + 8, eye_y + 8), (head_cx - eye_spacing + 16, eye_y + 16)], fill=(255, 255, 255, 180))
        draw.ellipse([(head_cx + eye_spacing + 8, eye_y + 8), (head_cx + eye_spacing + 16, eye_y + 16)], fill=(255, 255, 255, 180))

        # Mouth
        mouth_y = head_cy + int(head_ry * 0.58)
        if "shock" in expr_id:
            # Stunned open 'O'
            draw.ellipse([(head_cx - 40, mouth_y - 35), (head_cx + 40, mouth_y + 35)], fill=(35, 15, 20), outline=(140, 70, 70), width=4)
        elif "sadness" in expr_id:
            draw.arc([(head_cx - 50, mouth_y), (head_cx + 50, mouth_y + 50)], start=190, end=350, fill=(120, 50, 50), width=8)
        elif "rage" in expr_id:
            draw.polygon([(head_cx - 60, mouth_y - 15), (head_cx + 60, mouth_y - 15), (head_cx + 45, mouth_y + 25), (head_cx - 45, mouth_y + 25)], fill=(40, 10, 10))
        elif "joy" in expr_id or "relief" in expr_id:
            draw.arc([(head_cx - 60, mouth_y - 30), (head_cx + 60, mouth_y + 30)], start=10, end=170, fill=(130, 50, 50), width=10)

        # 4. Optional Tear Drop catching light
        if tear_drop or "crying" in expr_id:
            tear_x = head_cx + eye_spacing - 25
            tear_y = eye_y + 60
            tear_overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            t_draw = ImageDraw.Draw(tear_overlay)
            # Tear trail
            t_draw.line([(tear_x, tear_y - 20), (tear_x + 5, tear_y + 70)], fill=(220, 240, 255, 180), width=6)
            # Tear droplet
            t_draw.ellipse([(tear_x - 4, tear_y + 70), (tear_x + 16, tear_y + 98)], fill=(240, 250, 255, 235))
            t_draw.ellipse([(tear_x + 2, tear_y + 74), (tear_x + 7, tear_y + 82)], fill=(255, 255, 255))
            im = Image.alpha_composite(im.convert("RGBA"), tear_overlay).convert("RGB")
            draw = ImageDraw.Draw(im)

        # 5. Optional Phone Screen or Code Glow Reflection
        if screen_glow_color:
            glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            g_draw = ImageDraw.Draw(glow)
            g_draw.ellipse([(head_cx - 380, head_cy - 100), (head_cx + 380, head_cy + 480)], fill=(*screen_glow_color, 75))
            im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
            draw = ImageDraw.Draw(im)

        # 6. Apply Standard Evidence / Character Badge
        im = self._apply_character_badge(im, badge_text, (56, 189, 248))
        im.save(out_path, quality=95)
        return out_path

    def _apply_character_badge(self, im: Image.Image, badge_text: str, accent: tuple[int, int, int]) -> Image.Image:
        im = im.convert("RGBA")
        w, h = im.size
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Top-left Badge
        bx, by = 60, 80
        bw, bh = 540, 56
        draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=12, fill=(11, 19, 30, 240), outline=(255, 255, 255, 60), width=2)
        draw.ellipse([(bx + 18, by + 20), (bx + 34, by + 36)], fill=accent)
        try:
            font = ImageFont.truetype("arialbd.ttf", 22)
        except Exception:
            font = ImageFont.load_default()
        draw.text((bx + 48, by + 16), badge_text, font=font, fill=(241, 245, 249))

        return Image.alpha_composite(im, overlay).convert("RGB")


# Single global engine instances
character_bible_engine = CharacterBibleEngine()
emotion_engine = EmotionEngine()
shot_planner = ShotPlanner()
emotion_prompt_generator = EmotionPromptGenerator(character_bible_engine, emotion_engine, shot_planner)
reaction_shot_renderer = ReactionShotRenderer(character_bible_engine, emotion_engine)
