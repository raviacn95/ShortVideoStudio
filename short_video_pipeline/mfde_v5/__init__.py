"""
MFDE v5 — Viral Neural Thumbnail Studio
=======================================
Integrates:
- CLIP Frame Selection
- BiRefNet High-Res Matting & Edge Refinement
- Scene Understanding & Hero Bounding Analysis
- Emotion & Face/Eye-Contact Scoring
- Detail Restoration & Super-Resolution Sharpening
- Multi-Candidate A/B Ranking with Psychology + Micrograd
"""
from short_video_pipeline.mfde_v5.mfde_v5_orchestrator import mfde_v5_orchestrator, MFDEv5Candidate

__all__ = ["mfde_v5_orchestrator", "MFDEv5Candidate"]
