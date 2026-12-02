"""
storyboard_timeline_builder.py — OpenMontage & DramaClaw Documentary Timeline Builder
Orchestrates:
1. Multi-Track Documentary Timeline (Video, Overlay Subtitles, Audio Dialogue, SFX, Music Bed)
2. Storyboard Deck Generation with Visual Cards, Camera Instructions, and AI Generation Prompts
3. Visual Sourcing Waterfall (Archival Wikimedia -> Vector Schematics -> Big Number Cards -> AI Stills)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class StoryboardFrame:
    frame_index: int
    sub_shot_id: str
    beat_id: str
    time_start_s: float
    time_end_s: float
    duration_s: float
    shot_type: str  # ECU, CU, MS, OTS, BEV, DUTCH, LOW
    camera_movement: str
    visual_source_preference: str  # real_archive, vector_schematic, big_number, ai_gen
    visual_prompt: str
    caption_text: str
    audio_cue: str
    sfx_cue: str
    safe_zone_badge: str = "[ EVIDENCE ]"


@dataclass
class DocumentaryTimeline:
    title: str
    total_duration_s: float
    frame_rate: int
    canvas_resolution: tuple[int, int]  # (1080, 1920)
    video_track: list[StoryboardFrame]
    audio_tracks: dict[str, list[dict[str, Any]]]  # narration, music, sfx
    subtitle_track: list[dict[str, Any]]
    pattern_interrupts: list[dict[str, Any]]

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)


class StoryboardTimelineBuilder:
    def __init__(self):
        pass

    def build_timeline(
        self,
        title: str,
        script_beats: list[dict[str, Any]],
        style_preset: str = "documentary_hybrid",
    ) -> DocumentaryTimeline:
        """
        Builds a comprehensive documentary timeline and storyboard deck
        with 18-36 sub-shots, multi-track audio, and safe-zone subtitles.
        """
        frames: list[StoryboardFrame] = []
        subtitle_track: list[dict[str, Any]] = []
        sfx_events: list[dict[str, Any]] = []
        pattern_interrupts: list[dict[str, Any]] = []

        current_time = 0.0
        frame_idx = 1

        for b_idx, beat in enumerate(script_beats):
            beat_id = beat.get("beat_id", f"beat_{b_idx+1}")
            text = beat.get("text", "") or beat.get("narration", "")
            est_dur = beat.get("duration", 4.0)

            # Sub-shot _a (Context / Establishing)
            dur_a = round(est_dur * 0.55, 2)
            t_end_a = round(current_time + dur_a, 2)
            words = text.split()
            half_len = len(words) // 2
            text_a = " ".join(words[:half_len]) or text
            text_b = " ".join(words[half_len:]) or text

            # Visual source selection waterfall (Rule 8: 50-60% real photographic evidence)
            src_a = "real_archive" if b_idx in (0, 2, 4) else "vector_schematic"
            shot_type_a = "CU" if b_idx == 0 else ("DUTCH" if b_idx == 2 else "MS")
            move_a = "curiosity" if b_idx == 0 else "lateral_scan"

            frame_a = StoryboardFrame(
                frame_index=frame_idx,
                sub_shot_id=f"{beat_id}_a",
                beat_id=beat_id,
                time_start_s=current_time,
                time_end_s=t_end_a,
                duration_s=dur_a,
                shot_type=shot_type_a,
                camera_movement=move_a,
                visual_source_preference=src_a,
                visual_prompt=f"9:16 vertical {shot_type_a} shot, {beat.get('visual_prompt', text_a)}, cinematic documentary lighting",
                caption_text=text_a,
                audio_cue=f"Narration line 1 of {beat_id}",
                sfx_cue="ambient_hum" if b_idx == 0 else "room_tone",
                safe_zone_badge="[ ARCHIVAL EVIDENCE ]" if src_a == "real_archive" else "[ SCHEMATIC ]",
            )
            frames.append(frame_a)
            subtitle_track.append({
                "sub_id": f"sub_{frame_idx}",
                "start_s": current_time,
                "end_s": t_end_a,
                "text": text_a,
                "safe_zone": {"x": 75, "y": 1240, "max_w": 880},
            })
            frame_idx += 1
            current_time = t_end_a

            # Sub-shot _b (Macro punch / Big number / Reaction)
            dur_b = round(est_dur * 0.45, 2)
            t_end_b = round(current_time + dur_b, 2)
            has_big_num = bool(beat.get("big_number"))
            src_b = "big_number" if has_big_num else ("vector_schematic" if src_a == "real_archive" else "real_archive")
            shot_type_b = "ECU" if has_big_num or b_idx in (0, 3) else "CU"
            move_b = "punch" if has_big_num or b_idx == 0 else "escalation"

            frame_b = StoryboardFrame(
                frame_index=frame_idx,
                sub_shot_id=f"{beat_id}_b",
                beat_id=beat_id,
                time_start_s=current_time,
                time_end_s=t_end_b,
                duration_s=dur_b,
                shot_type=shot_type_b,
                camera_movement=move_b,
                visual_source_preference=src_b,
                visual_prompt=f"9:16 vertical {shot_type_b} shot, {beat.get('big_number') or text_b}, high contrast dark slate",
                caption_text=text_b,
                audio_cue=f"Narration line 2 of {beat_id}",
                sfx_cue="impact_punch" if has_big_num else "whoosh",
                safe_zone_badge="[ DATA METRIC ]" if has_big_num else "[ EVIDENCE ]",
            )
            frames.append(frame_b)
            subtitle_track.append({
                "sub_id": f"sub_{frame_idx}",
                "start_s": current_time,
                "end_s": t_end_b,
                "text": text_b,
                "safe_zone": {"x": 75, "y": 1240, "max_w": 880},
            })

            # Record SFX cue
            sfx_events.append({
                "time_s": current_time,
                "event": frame_b.sfx_cue,
                "gain_db": -6.0,
            })

            # Inject pattern interrupt every 5-7s
            if current_time >= 5.0 and (current_time % 6.0) < 3.0:
                pattern_interrupts.append({
                    "time_s": current_time,
                    "type": "punch_zoom",
                    "scale": 1.08,
                    "duration_s": 0.35,
                })

            frame_idx += 1
            current_time = t_end_b

        audio_tracks = {
            "dialogue": [{"track": "narration_master", "lufs": -14.0}],
            "music": [{"track": "cinematic_drone_bed", "duck_db": -15.4}],
            "sfx": sfx_events,
        }

        return DocumentaryTimeline(
            title=title,
            total_duration_s=round(current_time, 2),
            frame_rate=30,
            canvas_resolution=(1080, 1920),
            video_track=frames,
            audio_tracks=audio_tracks,
            subtitle_track=subtitle_track,
            pattern_interrupts=pattern_interrupts,
        )


# Global singleton
storyboard_builder = StoryboardTimelineBuilder()
