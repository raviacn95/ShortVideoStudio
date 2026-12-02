"""
Open-Source Diffusion Pipeline (FLUX.1-dev / SDXL / PuLID / IPAdapter / ControlNet)
----------------------------------------------------------------------------------
Provides automated prompt construction, ComfyUI workflow generation, and Diffusers
execution schema for commercial, royalty-free, local AI video character generation.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from knowledge_engine import knowledge
from emotion_story_engine import (
    character_bible_engine,
    emotion_engine,
    shot_planner,
    artifact_dir,
    workspace_dir,
)

class OpenDiffusionPipeline:
    def __init__(self):
        self.models_cfg = knowledge._cache.get("open_source_models", {})
        self.char_engine = character_bible_engine
        self.emo_engine = emotion_engine
        self.shot_planner = shot_planner

    def get_supported_models(self) -> list[str]:
        return list(self.models_cfg.get("base_models", {}).keys())

    def build_flux_prompt(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        scene_desc: str,
        lighting: str = "volumetric golden hour rim light, soft cinematic fill"
    ) -> dict[str, Any]:
        """
        Constructs natural language prompt for FLUX.1-dev (Flow Transformer).
        FLUX achieves superior fidelity with descriptive paragraphs rather than booru tags.
        """
        char = self.char_engine.get_character(char_id)
        anchor = char.get("visual_anchor", "expressive character, 3D animated feature film aesthetic")
        expr_snippet = self.emo_engine.get_prompt_snippet(expr_id)
        shot = self.shot_planner.get_shot(shot_code)
        shot_tag = f"{shot.get('code', 'CU')} shot ({shot.get('focal_length', '50mm')} lens, {shot.get('depth_of_field', 'shallow depth of field')})"

        prompt_text = (
            f"A masterwork 3D animated cinematic feature film vertical frame. {shot_tag}. "
            f"{anchor}. The character displays {expr_snippet}. Setting: {scene_desc}. "
            f"{lighting}. Lifelike subsurface scattering on skin, razor-sharp pupil highlights, "
            f"natural hair texture, rich environmental ambient occlusion. "
            f"9:16 vertical composition, pristine 8k render, octane render style."
        )

        return {
            "model": "black-forest-labs/FLUX.1-dev",
            "prompt": prompt_text,
            "guidance_scale": 3.5,
            "num_inference_steps": 28,
            "width": 1080,
            "height": 1920,
            "ip_adapter_weight": 0.85,
            "controlnet": {
                "openpose": True,
                "depth": True
            }
        }

    def build_sdxl_lora_prompt(
        self,
        char_id: str,
        expr_id: str,
        shot_code: str,
        scene_desc: str,
        base_model: str = "juggernaut_xl",
        lora_weight: float = 0.85
    ) -> dict[str, Any]:
        """
        Constructs prompt with explicit LoRA triggers and negative embeddings for SDXL.
        Supported bases: Juggernaut XL, RealVisXL, DreamShaper XL.
        """
        char = self.char_engine.get_character(char_id)
        anchor = char.get("visual_anchor", "3D animated feature film aesthetic")
        expr_snippet = self.emo_engine.get_prompt_snippet(expr_id)
        shot = self.shot_planner.get_shot(shot_code)

        lora_tag = f"<lora:emotion_{expr_id}_v1:{lora_weight}>"
        positive = (
            f"3D animated feature film aesthetic, masterpiece, {shot.get('code', 'CU')}, "
            f"{anchor}, {lora_tag}, {expr_snippet}, {scene_desc}, "
            f"cinematic volumetric lighting, subsurface scattering, 8k resolution, octane render"
        )
        negative = (
            "ugly, deformed eyes, extra fingers, cartoonish flat shading, text, watermark, "
            "blurry, lowres, logo, signature, bad anatomy, disfigured face, bad proportions"
        )

        model_info = self.models_cfg.get("base_models", {}).get(base_model, {})
        repo_id = model_info.get("repo_id", "RunDiffusion/Juggernaut-XL-v9")
        steps = model_info.get("recommended_steps", 30)
        cfg = model_info.get("recommended_guidance", 6.0)

        return {
            "model": repo_id,
            "base_type": "sdxl_1.0",
            "positive_prompt": positive,
            "negative_prompt": negative,
            "guidance_scale": cfg,
            "num_inference_steps": steps,
            "width": 1080,
            "height": 1920,
            "lora": {
                "name": f"emotion_{expr_id}_v1",
                "weight": lora_weight
            },
            "post_processing": {
                "face_restore": "CodeFormer",
                "fidelity": 0.70,
                "upscaler": "RealESRGAN_x4plus"
            }
        }

    def export_comfyui_workflow_json(
        self,
        shot_data: dict[str, Any],
        out_path: Path
    ) -> Path:
        """
        Generates production ComfyUI API JSON graph chaining:
        CheckpointLoader -> PuLID/IPAdapter -> LoRALoader -> ControlNetApply -> KSampler -> VAEDecode -> CodeFormer
        """
        workflow = {
            "1": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": "Juggernaut-XL_v9_RunDiffusionPhoto_v2.safetensors"}
            },
            "2": {
                "class_type": "PuLIDModelLoader",
                "inputs": {"pulid_file": "pulid_flux_v0.9.1.safetensors"}
            },
            "3": {
                "class_type": "ApplyPuLID",
                "inputs": {
                    "model": ["1", 0],
                    "pulid": ["2", 0],
                    "weight": 0.85,
                    "start_at": 0.0,
                    "end_at": 0.95
                }
            },
            "4": {
                "class_type": "LoraLoader",
                "inputs": {
                    "model": ["3", 0],
                    "clip": ["1", 1],
                    "lora_name": f"{shot_data.get('lora', {}).get('name', 'emotion_shock_v1')}.safetensors",
                    "strength_model": shot_data.get("lora", {}).get("weight", 0.85),
                    "strength_clip": 0.85
                }
            },
            "5": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "clip": ["4", 1],
                    "text": shot_data.get("positive_prompt", "")
                }
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "clip": ["4", 1],
                    "text": shot_data.get("negative_prompt", "")
                }
            },
            "7": {
                "class_type": "KSampler",
                "inputs": {
                    "model": ["4", 0],
                    "positive": ["5", 0],
                    "negative": ["6", 0],
                    "steps": shot_data.get("num_inference_steps", 30),
                    "cfg": shot_data.get("guidance_scale", 6.0),
                    "sampler_name": "dpmpp_2m_sde_gpu",
                    "scheduler": "karras"
                }
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {
                    "samples": ["7", 0],
                    "vae": ["1", 2]
                }
            },
            "9": {
                "class_type": "CodeFormerFaceRestore",
                "inputs": {
                    "image": ["8", 0],
                    "fidelity": 0.70
                }
            },
            "10": {
                "class_type": "SaveImage",
                "inputs": {
                    "filename_prefix": "viral_short_cut",
                    "images": ["9", 0]
                }
            }
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(workflow, f, indent=2)
        return out_path


# Global instance
open_diffusion_pipeline = OpenDiffusionPipeline()

if __name__ == "__main__":
    p = open_diffusion_pipeline
    print("Models:", p.get_supported_models())
    flux_p = p.build_flux_prompt("aarav_v1", "shock_2", "ECU", "dusty attic finding Nokia phone")
    print("\n--- FLUX.1 Dev Prompt Sample ---")
    print(flux_p["prompt"])

    sdxl_p = p.build_sdxl_lora_prompt("aarav_v1", "fear_2", "CU", "phone screen lighting up with DAD")
    print("\n--- SDXL + LoRA Prompt Sample ---")
    print("Positive:", sdxl_p["positive_prompt"])
    print("Negative:", sdxl_p["negative_prompt"])

    wf_file = workspace_dir / "comfyui_sample_workflow.json"
    p.export_comfyui_workflow_json(sdxl_p, wf_file)
    print(f"\nExported ComfyUI graph: {wf_file}")
