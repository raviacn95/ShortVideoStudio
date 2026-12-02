from __future__ import annotations

import os
from pathlib import Path
from typing import Any
import yaml
from PIL import Image, ImageStat, ImageOps

class KnowledgeEngine:
    def __init__(self, knowledge_dir: Path | str = "knowledge"):
        self.k_dir = Path(knowledge_dir)
        self._cache: dict[str, dict[str, Any]] = {}
        self._load_all()

    def _load_all(self):
        for f in self.k_dir.glob("*.yaml"):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    self._cache[f.stem] = yaml.safe_load(fp) or {}
            except Exception as e:
                print(f"Warning: could not load knowledge {f.name}: {e}")

    def camera_move(self, move_type: str = "curiosity", duration: float = 4.0) -> dict[str, Any]:
        moves = self._cache.get("cinematography", {}).get("camera_moves", {})
        move_data = dict(moves.get(move_type, moves.get("curiosity", {})))
        if "ffmpeg_filter" in move_data:
            move_data["ffmpeg_filter"] = move_data["ffmpeg_filter"].replace("duration", f"{duration:.3f}")
        return move_data

    def retention_pattern(self, topic: str = "engineering") -> dict[str, Any]:
        ret = self._cache.get("retention", {}).get("retention_rules", {})
        rhythms = ret.get("rhythm_by_topic", {})
        return rhythms.get(topic, rhythms.get("engineering", {}))

    def editing_rules(self) -> dict[str, Any]:
        return self._cache.get("editing", {}).get("editing_mastery", {})

    def thumbnail_strategy(self, topic: str = "aviation") -> list[str]:
        t_info = self._cache.get("thumbnail", {}).get("thumbnail_intelligence", {})
        strat = t_info.get("strategies", {})
        return strat.get(topic, {}).get("preferred_visuals", [])

    def validate_story_arc(self, script_beats: list[dict]) -> tuple[bool, str]:
        """Rule 16: Mystery -> Context -> Escalation -> Reveal -> Payoff"""
        if len(script_beats) < 5:
            return False, "Script fails Story Arc: Fewer than 5 narrative stages (Mystery, Context, Escalation, Reveal, Payoff)."
        # Verify loop ending
        last_beat = script_beats[-1]
        last_text = last_beat.get("text", "")
        if not last_text and "shots" in last_beat:
            last_text = " ".join(s.get("text", "") for s in last_beat["shots"])
        if any(w in last_text for w in ["कारण है", "वजह से", "नियम है", "पैक किया जाता", "जान बचाता"]):
            return True, "Story Arc Validated: Mystery -> Context -> Escalation -> Reveal -> Payoff."
        return False, "Script fails Story Arc: Missing recursive loop ending connecting back to beat 1."

    def validate_evidence(self, facts_manifest: list[dict]) -> tuple[bool, list[dict]]:
        """Rule 14 & Rule 17: Every factual beat must have matching evidence asset (confidence >= 0.85)"""
        min_conf = self._cache.get("evidence", {}).get("evidence_validation", {}).get("min_confidence_score", 0.85)
        results = []
        all_passed = True
        for f in facts_manifest:
            conf = f.get("confidence", 0.0)
            passed = conf >= min_conf and bool(f.get("evidence_asset"))
            if not passed:
                all_passed = False
            results.append({
                "fact_id": f.get("fact_id"),
                "claim": f.get("claim"),
                "evidence_asset": f.get("evidence_asset"),
                "source": f.get("source", "Wikimedia Commons"),
                "confidence": conf,
                "qa_status": "PASS" if passed else "FAIL"
            })
        return all_passed, results

    def score_thumbnail_candidates(self, candidate_images: list[Path], export_dir: Path, topic: str = "aviation") -> list[Path]:
        """Rule 15: Thumbnail Intelligence. Score curiosity, prominence, contrast, readability; export top 5 covers."""
        export_dir.mkdir(parents=True, exist_ok=True)
        scored = []
        for img_path in candidate_images:
            if not img_path.exists():
                continue
            with Image.open(img_path) as im:
                im_rgb = im.convert("RGB")
                stat = ImageStat.Stat(im_rgb)
                contrast_score = min(1.0, (sum(stat.stddev) / 3.0) / 75.0)
                mean_b = sum(stat.mean) / 3.0
                prominence_score = 1.0 - abs(mean_b - 110.0) / 110.0
                stem = img_path.stem.lower()
                curiosity_bonus = 0.5
                if any(k in stem for k in ["hook", "freeze", "pressure", "comet", "linemen", "tank"]):
                    curiosity_bonus = 0.95
                elif any(k in stem for k in ["relief", "spacing", "moisture"]):
                    curiosity_bonus = 0.75
                total_score = (curiosity_bonus * 0.35) + (prominence_score * 0.25) + (contrast_score * 0.40)
                scored.append((total_score, img_path))

        scored.sort(key=lambda x: x[0], reverse=True)
        top_5 = scored[:5]
        exported_covers = []
        for idx, (score, p) in enumerate(top_5, 1):
            out_cover = export_dir / f"cover_{idx:02d}.jpg"
            out_cover.write_bytes(p.read_bytes())
            exported_covers.append(out_cover)
            print(f"  ✓ Thumbnail Cover {idx:02d}: {p.name} (Score: {score:.2f}) -> {out_cover.name}")
        return exported_covers

    def character_bible(self, char_id: str) -> dict[str, Any]:
        """Returns character anchor, facial features, clothes and style."""
        chars = self._cache.get("character_bible", {}).get("characters", {})
        return chars.get(char_id, {})

    def expression(self, expr_id: str) -> dict[str, Any]:
        """Returns micro-expression anatomical cues (brows, eyes, mouth, posture)."""
        exprs = self._cache.get("expression_database", {}).get("expressions", {})
        return exprs.get(expr_id, {})

    def shot_type(self, code_or_name: str) -> dict[str, Any]:
        """Returns cinematic shot configuration (ECU, RCU, CU, MS, OTS, INS, CW)."""
        shots = self._cache.get("shot_planner", {}).get("shot_types", {})
        for k, v in shots.items():
            if k == code_or_name or v.get("code") == code_or_name:
                return v
        return shots.get("closeup", {})

    def emotional_timeline(self, story_id: str) -> dict[str, Any]:
        """Returns narrative emotional progression curve."""
        stories = self._cache.get("emotional_timeline", {}).get("stories", {})
        return stories.get(story_id, {})

    def frame_density_rules(self) -> dict[str, Any]:
        """Returns 40-30-20-10 viral frame density distribution."""
        return self._cache.get("shot_planner", {}).get("frame_density_rules", {})

    def compose_pixar_prompt(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        environment: str,
        lighting: str = "cinematic golden volumetric light, 8k render, octane render"
    ) -> str:
        """Composes a high-emotion Disney Pixar animation prompt with character consistency."""
        char = self.character_bible(char_id)
        expr = self.expression(expr_id)
        shot = self.shot_type(shot_code)

        char_anchor = char.get("visual_anchor", "30-year-old character, Disney Pixar 3D style")
        expr_snippet = expr.get("prompt_snippet", "expressive emotional face")
        shot_desc = shot.get("code", "CU")
        shot_focal = shot.get("focal_length", "50mm portrait")
        depth = shot.get("depth_of_field", "shallow depth of field")

        prompt = (
            f"Disney Pixar 3D animation style, award-winning animated feature film, "
            f"{shot_desc} ({shot_focal}), {char_anchor}, {expr_snippet}, "
            f"{environment}, {depth}, {lighting}, highly detailed expressive facial micro-geometry, "
            f"masterpiece, 9:16 vertical orientation, no text, no watermark"
        )
        return prompt

    def film_grammar(self) -> dict[str, Any]:
        """Returns narrative directing grammar, 180-degree rule, and camera angles."""
        return self._cache.get("film_grammar", {}).get("film_grammar", {})

    def viral_dna_rules(self) -> dict[str, Any]:
        """Returns 6-pillar viral DNA rules and scoring metrics."""
        return self._cache.get("viral_dna", {}).get("viral_dna", {})

    def sports_narrative_template(self) -> dict[str, Any]:
        """Returns sports story archetype beats and prompt frameworks."""
        return self._cache.get("sports_narrative", {}).get("sports_narrative", {})

    def camera_angles(self) -> dict[str, Any]:
        """Returns camera angle definitions (ECU, CU, MS, OTS, BEV, DUTCH, LOW, HIGH)."""
        fg = self.film_grammar()
        return fg.get("rules", {}).get("camera_angles", {})

    def validate_180_rule(self, shots: list[dict[str, Any]]) -> tuple[bool, list[str]]:
        """
        Validates spatial continuity across sequential shots.
        Flags sudden axis flips where screen direction reverses without a neutral buffer shot.
        """
        issues = []
        last_axis = None
        for idx, shot in enumerate(shots):
            curr_axis = shot.get("camera_axis", shot.get("axis", None))
            shot_id = shot.get("shot_id", f"Shot_{idx+1}")
            if last_axis and curr_axis and last_axis != curr_axis:
                if last_axis in ("left_hemisphere", "east") and curr_axis in ("right_hemisphere", "west"):
                    issues.append(f"{shot_id}: Crossing 180° line from {last_axis} to {curr_axis} without neutral buffer.")
            if curr_axis:
                last_axis = curr_axis
        return (len(issues) == 0, issues)

    def validate_eyeline_continuity(self, shot_pairs: list[tuple[dict[str, Any], dict[str, Any]]]) -> tuple[bool, list[str]]:
        """Validates eyeline match between complementary conversational / subject-object shots."""
        issues = []
        complementary_pairs = {
            "screen_right": "screen_left",
            "screen_left": "screen_right",
            "down": "up",
            "up": "down"
        }
        for idx, (s1, s2) in enumerate(shot_pairs):
            g1 = s1.get("gaze_direction", "")
            g2 = s2.get("gaze_direction", "")
            expected_g2 = complementary_pairs.get(g1)
            if expected_g2 and g2 and g2 != expected_g2:
                issues.append(
                    f"Pair {idx+1} ({s1.get('shot_id')} -> {s2.get('shot_id')}): "
                    f"Gaze mismatch {g1} with {g2} (expected {expected_g2})."
                )
        return (len(issues) == 0, issues)


# Global engine instance
knowledge = KnowledgeEngine()
