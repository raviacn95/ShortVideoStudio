"""
fastapi_engine.py — DramaClaw Production FastAPI Server & Automation Endpoints
Exposes complete script-to-video, storyboarding, viral scoring, shot planning,
and thumbnail intelligence endpoints for multi-stage video automation.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from short_video_pipeline.viral_dna_engine import viral_dna
from short_video_pipeline.retention_analyzer import retention_analyzer
from short_video_pipeline.narrative_director import film_director, CAMERA_ANGLES
from short_video_pipeline.character_scene_bible import character_bible_mgr
from short_video_pipeline.sports_story_agent import sports_story_agent
from short_video_pipeline.storyboard_timeline_builder import storyboard_builder
from short_video_pipeline.thumbnail_intelligence import thumbnail_agent
from short_video_pipeline.instagram_publisher import instagram_publisher, InstagramPublishPackage, PreflightReport
from short_video_pipeline.trend_discovery_agent import trend_agent
from short_video_pipeline.competitor_intel import competitor_agent
from short_video_pipeline.content_planner import content_planner
from short_video_pipeline.clips_studio import clips_studio
from short_video_pipeline.performance_learning import learning_engine, PostMetrics
from short_video_pipeline.hook_ab_tester import hook_tester
from short_video_pipeline.omni_channel_distributor import omni_distributor
from short_video_pipeline.executive_dashboard import get_dashboard_html

app = FastAPI(
    title="DramaClaw × ShortVideoStudio Automation Engine",
    description="Production-grade AI Filmmaking API with Viral DNA, Film Grammar, and Multi-Stage Video Pipelines",
    version="2.0.0",
)

# In-memory job store for background runs
JOB_STORE: dict[str, dict[str, Any]] = {}


# --- Request & Response Models ---

class ScriptGenerateRequest(BaseModel):
    topic: str = Field(default="Vaibhav Suryavanshi 13-Year-Old Cricket Prodigy", description="Topic or subject")
    is_sports: bool = Field(default=True, description="Whether to invoke the Sports & Hero Prodigy Agent")
    language: str = Field(default="hi", description="Language code: hi, en, or hinglish")
    athlete_name: Optional[str] = "Vaibhav Suryavanshi"
    sport: Optional[str] = "Cricket"
    record_feat: Optional[str] = "₹1.1 Crore IPL Auction at age 13"
    struggle_detail: Optional[str] = "father mortgaged ancestral farm in Samastipur"


class ViralScoreRequest(BaseModel):
    topic: str = Field(default="Science Explainer")
    beats: list[dict[str, Any]] = Field(..., description="List of script beats")
    auto_enhance: bool = Field(default=False, description="Automatically upgrade script to Grade A if below 80")


class DirectorPlanRequest(BaseModel):
    topic: str
    beats: list[dict[str, Any]]
    style_preset: str = "documentary_cinematic"


class StoryboardRequest(BaseModel):
    topic: str
    beats: list[dict[str, Any]]
    style_preset: str = "documentary_hybrid"


class ThumbnailRankRequest(BaseModel):
    topic: str
    is_sports: bool = False
    export_top_5: bool = True
    output_prefix: str = "cover"


class ProductionJobRequest(BaseModel):
    topic: str
    language: str = "hi"
    is_sports: bool = True
    athlete_name: Optional[str] = "Vaibhav Suryavanshi"
    smoke_test_seconds: Optional[float] = None


class HookBattleRequest(BaseModel):
    topic: str = Field(default="Why Skyscrapers Are Designed To Sway")
    key_metric: Optional[str] = "660 TONNES"


class OmniGenerateRequest(BaseModel):
    topic: str = Field(default="Why Skyscrapers Are Designed To Sway")
    video_path: Optional[str] = "Why_Skyscrapers_Are_Designed_To_Sway_Master.mp4"
    cover_path: Optional[str] = "Why_Skyscrapers_Are_Designed_To_Sway_Cover.jpg"
    key_facts: Optional[list[str]] = None
    language: str = "hi"


# --- Endpoints ---

@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
def executive_cockpit():
    """Serves the interactive Cyberpunk Executive Studio Cockpit Dashboard."""
    return HTMLResponse(content=get_dashboard_html())


@app.get("/media/{filename}")
def serve_media(filename: str):
    """Safely serves video masters and cover images for the executive cockpit."""
    p1 = Path(filename)
    if p1.exists() and p1.is_file():
        return FileResponse(str(p1))
    p2 = Path("output") / filename
    if p2.exists() and p2.is_file():
        return FileResponse(str(p2))
    p3 = Path("output/thumbnails") / filename
    if p3.exists() and p3.is_file():
        return FileResponse(str(p3))
    raise HTTPException(status_code=404, detail=f"Media file '{filename}' not found")


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "modules_loaded": [
            "ViralDNAEngine",
            "RetentionAnalyzer",
            "NarrativeFilmDirector",
            "CharacterSceneBible",
            "SportsStoryAgent",
            "StoryboardTimelineBuilder",
            "ThumbnailIntelligenceAgent",
        ],
        "hardware_acceleration": "Intel QSV (h264_qsv) + libx264 fallback",
    }


@app.post("/api/v1/script/generate")
def generate_script(req: ScriptGenerateRequest):
    """Generates structured narrative beats using the 5/6-stage story arc."""
    if req.is_sports or "vaibhav" in req.topic.lower():
        if "vaibhav" in req.topic.lower():
            reel = sports_story_agent.build_vaibhav_suryavanshi_reel()
        else:
            reel = sports_story_agent.generate_custom_sports_reel(
                athlete_name=req.athlete_name or "Champion Athlete",
                sport=req.sport or "Sports",
                record_feat=req.record_feat or "World Record",
                struggle_detail=req.struggle_detail or "relentless training",
                language=req.language,
            )
        beats = reel.to_script_beats(req.language)
        return {
            "topic": req.topic,
            "title": reel.title,
            "duration_est_s": reel.target_duration_total_s,
            "beats": beats,
            "loop_bridge": reel.loop_bridge_line,
            "hashtags": reel.suggested_hashtags,
        }
    else:
        # Default 5-stage documentary explainer
        default_beats = [
            {"beat_id": "beat_1", "role": "mystery_hook", "text": f"Why is {req.topic} considered an impossible paradox?", "duration": 4.5},
            {"beat_id": "beat_2", "role": "context", "text": f"To understand this, look at the physical principles at play.", "duration": 6.0},
            {"beat_id": "beat_3", "role": "escalation", "text": f"When extreme forces collide, conventional rules shatter.", "duration": 9.0},
            {"beat_id": "beat_4", "role": "reveal", "text": f"The hidden discovery was an ingenious design mechanism.", "duration": 10.0},
            {"beat_id": "beat_5", "role": "payoff_loop", "text": f"This principle saves millions of lives — and that is why...", "duration": 7.0},
        ]
        return {
            "topic": req.topic,
            "title": f"The Untold Truth Behind {req.topic}",
            "duration_est_s": 36.5,
            "beats": default_beats,
            "loop_bridge": "And that is exactly why...",
            "hashtags": ["#ScienceFacts", "#Engineering", "#MysterySolved"],
        }


@app.post("/api/v1/viral/score")
def score_viral_dna(req: ViralScoreRequest):
    """Scores script beats across 6 Viral DNA pillars."""
    scorecard = viral_dna.evaluate_script(req.beats, topic=req.topic)
    resp = {
        "overall_score": scorecard.overall_score,
        "grade": scorecard.grade,
        "status": scorecard.status,
        "cleared_for_render": scorecard.cleared_for_render,
        "pillars": {
            k: {"score": v.score, "weight": v.weight, "feedback": v.feedback, "details": v.details}
            for k, v in scorecard.pillars.items()
        },
        "actionable_suggestions": scorecard.actionable_suggestions,
    }
    if req.auto_enhance and not scorecard.cleared_for_render:
        enhanced = viral_dna.auto_enhance_script(req.beats, topic=req.topic)
        resp["auto_enhanced_beats"] = enhanced
        resp["new_scorecard"] = viral_dna.evaluate_script(enhanced, topic=req.topic).overall_score
    return resp


@app.post("/api/v1/director/plan")
def plan_director_shots(req: DirectorPlanRequest):
    """Plans cinematic shots, verifies 180° continuity, and generates production documents."""
    shots, violations = film_director.plan_shots(req.beats, req.style_preset)
    docs = film_director.generate_production_documents(req.topic, req.beats, shots)
    return {
        "topic": req.topic,
        "total_shots": len(shots),
        "rule_180_violations": violations,
        "planned_shots": [
            {
                "shot_id": s.shot_id,
                "shot_type": s.shot_type,
                "camera_movement": s.camera_movement,
                "camera_axis": s.camera_axis,
                "gaze_direction": s.gaze_direction,
                "duration_s": s.duration_s,
                "audio": s.audio_dialogue,
                "sfx": s.sfx_cue,
            }
            for s in shots
        ],
        "production_documents": {
            "directors_treatment": docs.directors_treatment,
            "cinematography_bible": docs.cinematography_bible,
            "audio_design_plan": docs.audio_design_plan,
            "shot_breakdown_manifest": docs.shot_breakdown_manifest,
        },
    }


@app.post("/api/v1/storyboard/build")
def build_storyboard(req: StoryboardRequest):
    """Generates documentary timeline and full storyboard deck."""
    timeline = storyboard_builder.build_timeline(req.topic, req.beats, req.style_preset)
    return {
        "title": timeline.title,
        "total_duration_s": timeline.total_duration_s,
        "canvas_resolution": timeline.canvas_resolution,
        "video_track_count": len(timeline.video_track),
        "frames": [
            {
                "frame": f.frame_index,
                "sub_shot_id": f.sub_shot_id,
                "time_window": f"{f.time_start_s}s - {f.time_end_s}s",
                "shot_type": f.shot_type,
                "camera": f.camera_movement,
                "visual_source": f.visual_source_preference,
                "caption": f.caption_text,
                "badge": f.safe_zone_badge,
                "prompt": f.visual_prompt,
            }
            for f in timeline.video_track
        ],
        "pattern_interrupts": timeline.pattern_interrupts,
    }


@app.post("/api/v1/thumbnails/candidates")
def rank_thumbnails(req: ThumbnailRankRequest):
    """Generates 20 thumbnail concepts, predicts CTR across 5 pillars, and exports top 5 covers."""
    concepts = thumbnail_agent.generate_20_candidate_concepts(req.topic, req.is_sports)
    scored = thumbnail_agent.score_concepts(concepts)
    exported_paths = []
    if req.export_top_5:
        exported_files = thumbnail_agent.render_and_export_top_5(scored, output_prefix=req.output_prefix)
        exported_paths = [str(p) for p in exported_files]

    return {
        "topic": req.topic,
        "total_candidates_evaluated": len(scored),
        "winner": {
            "rank": scored[0].rank,
            "headline": scored[0].concept.title_headline,
            "sub_hook": scored[0].concept.sub_hook,
            "predicted_ctr": scored[0].predicted_ctr_score,
            "visual_archetype": scored[0].concept.visual_archetype,
        },
        "top_5": [
            {
                "rank": s.rank,
                "headline": s.concept.title_headline,
                "sub_hook": s.concept.sub_hook,
                "predicted_ctr": s.predicted_ctr_score,
                "curiosity": s.curiosity_score,
                "prominence": s.prominence_score,
                "contrast": s.contrast_score,
                "readability": s.readability_score,
                "exported_path": str(s.exported_path) if s.exported_path else None,
            }
            for s in scored[:5]
        ],
        "exported_covers": exported_paths,
    }


@app.get("/api/v1/camera-angles")
def list_camera_angles():
    """Lists camera angles and their emotional and focal characteristics."""
    return CAMERA_ANGLES


# Background task runner for full pipeline
def _run_pipeline_bg(job_id: str, req: ProductionJobRequest):
    JOB_STORE[job_id]["status"] = "in_progress"
    try:
        # Import and invoke the ultimate stack orchestrator
        from short_video_pipeline.ultimate_orchestrator import ultimate_orchestrator
        result = ultimate_orchestrator.run(
            topic=req.topic,
            language=req.language,
            is_sports=req.is_sports,
            smoke_test_seconds=req.smoke_test_seconds,
        )
        JOB_STORE[job_id]["status"] = "completed"
        JOB_STORE[job_id]["result"] = result
    except Exception as e:
        JOB_STORE[job_id]["status"] = "failed"
        JOB_STORE[job_id]["error"] = str(e)


@app.post("/api/v1/pipeline/produce")
def trigger_production_pipeline(req: ProductionJobRequest, background_tasks: BackgroundTasks):
    """Triggers end-to-end multi-agent production job."""
    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    JOB_STORE[job_id] = {
        "job_id": job_id,
        "topic": req.topic,
        "status": "queued",
        "created_at": datetime.utcnow().isoformat(),
    }
    background_tasks.add_task(_run_pipeline_bg, job_id, req)
    return {
        "job_id": job_id,
        "status": "queued",
        "message": f"Job {job_id} launched in background. Check status at /api/v1/jobs/{job_id}",
    }


@app.get("/api/v1/jobs/{job_id}")
def get_job_status(job_id: str):
    if job_id not in JOB_STORE:
        raise HTTPException(status_code=404, detail="Job not found")
    return JOB_STORE[job_id]


# --- Instagram Auto-Publishing Endpoints ---

class InstagramPreflightRequest(BaseModel):
    video_path: str
    cover_path: Optional[str] = None


class InstagramPublishRequest(BaseModel):
    video_path: str
    cover_path: str
    topic: str
    key_facts: list[str] = Field(default_factory=list)
    force_live: bool = False
    output_dir: Optional[str] = None


@app.post("/api/v1/instagram/preflight")
def preflight_instagram_video(req: InstagramPreflightRequest):
    """Audits video against Instagram Reels specs (9:16, H.264/AAC, duration 3-90s)."""
    report: PreflightReport = instagram_publisher.preflight_check(req.video_path, req.cover_path)
    return report


@app.post("/api/v1/instagram/stage")
def stage_instagram_reel(req: InstagramPublishRequest):
    """Stages production-ready Instagram package with viral caption, hashtags, and first comment."""
    pkg: InstagramPublishPackage = instagram_publisher.stage_or_publish_reel(
        video_path=req.video_path,
        cover_path=req.cover_path,
        topic=req.topic,
        key_facts=req.key_facts,
        output_dir=req.output_dir,
        force_live=req.force_live,
    )
    return pkg


@app.post("/api/v1/instagram/publish")
def publish_instagram_reel(req: InstagramPublishRequest):
    """Publishes reel directly to Meta Instagram Graph API or stages bundle if token is not set."""
    pkg: InstagramPublishPackage = instagram_publisher.stage_or_publish_reel(
        video_path=req.video_path,
        cover_path=req.cover_path,
        topic=req.topic,
        key_facts=req.key_facts,
        output_dir=req.output_dir,
        force_live=True,
    )
    return pkg


# --- Trend Discovery & Social Automation Endpoints (Easel / Trend2Video / Reels-AF / Clips Studio) ---

class CompetitorAngleRequest(BaseModel):
    raw_topic: str = Field(..., description="Topic or competitor angle to out-engineer")
    channel: str = Field(default="moneyandwhy", description="Competitor channel: moneyandwhy, magnatesmedia, nasdaily, pubity, veritasium")


class CalendarPlanRequest(BaseModel):
    category: str = Field(default="science_paradox")
    custom_topics: list[str] = Field(default_factory=list)


class ClipsProcessRequest(BaseModel):
    source_video_path: str = Field(..., description="Path to long-form landscape or podcast video")
    topic_title: str = Field(default="Interview Highlight")
    target_clips_count: int = Field(default=3, ge=1, le=10)


class PerformanceFeedbackRequest(BaseModel):
    post_id: str
    topic: str
    views: int
    watch_time_ratio: float
    dropoff_3s_rate: float
    completion_rate: float
    shares: int = 0
    saves: int = 0
    comments: int = 0
    likes: int = 0
    hook_archetype: str = "counter_intuitive_mystery"
    avg_cut_duration_sec: float = 3.2
    real_asset_ratio: float = 0.60
    has_big_number: bool = True
    voice_profile: str = "rv_audio"
    thumbnail_contrast_score: float = 0.88


@app.get("/api/v1/trends/discover")
def discover_trends(limit: int = 10):
    """Scans Google Trends, Reddit, YouTube Trending, and Global News for viral short-video topics."""
    batch = trend_agent.evaluate_and_rank_trends(limit=limit)
    return batch


@app.post("/api/v1/competitors/angle")
def get_superior_angle(req: CompetitorAngleRequest):
    """Analyzes competitor hooks and returns an out-performing angle enforcing Rule 18 evidence."""
    angle = competitor_agent.generate_superior_angle(req.raw_topic, preferred_channel=req.channel)
    return angle


@app.get("/api/v1/calendar/weekly")
def get_weekly_calendar():
    """Generates an editorial calendar distributing 4 content pillars across prime retention windows."""
    plan = content_planner.generate_weekly_plan()
    return plan


@app.post("/api/v1/clips/process")
def process_longform_clips(req: ClipsProcessRequest):
    """Converts long-form videos (podcasts, interviews) to 9:16 vertical shorts with smart framing and covers."""
    report = clips_studio.process_longform_video(
        source_video_path=req.source_video_path,
        topic_title=req.topic_title,
        target_clips_count=req.target_clips_count,
    )
    return report


@app.post("/api/v1/learning/feedback")
def submit_post_feedback(req: PerformanceFeedbackRequest):
    """Ingests post metrics and updates closed-loop learning weights (AutoViralAI)."""
    metrics = PostMetrics(
        post_id=req.post_id,
        topic=req.topic,
        published_at=datetime.utcnow().isoformat(),
        views=req.views,
        watch_time_ratio=req.watch_time_ratio,
        dropoff_3s_rate=req.dropoff_3s_rate,
        completion_rate=req.completion_rate,
        shares=req.shares,
        saves=req.saves,
        comments=req.comments,
        likes=req.likes,
        hook_archetype=req.hook_archetype,
        avg_cut_duration_sec=req.avg_cut_duration_sec,
        real_asset_ratio=req.real_asset_ratio,
        has_big_number=req.has_big_number,
        voice_profile=req.voice_profile,
        thumbnail_contrast_score=req.thumbnail_contrast_score,
    )
    result = learning_engine.ingest_metrics(metrics)
    return result


@app.get("/api/v1/learning/insights")
def get_learning_insights():
    """Returns learned dynamic biases, optimal cut speeds, and hook multipliers."""
    return learning_engine.export_feedback_recommendations()


@app.post("/api/v1/hook/battle")
def run_hook_battle_api(req: HookBattleRequest):
    """Executes multi-hook A/B/C testing with retention curve simulation."""
    report = hook_tester.run_hook_battle(topic=req.topic, key_metric=req.key_metric)
    return report


@app.post("/api/v1/omni/generate")
def generate_omni_packages_api(req: OmniGenerateRequest):
    """Generates cross-platform publishing packages for Instagram, YouTube, TikTok, and LinkedIn."""
    vid_p = Path(req.video_path) if req.video_path else Path("Why_Skyscrapers_Are_Designed_To_Sway_Master.mp4")
    cov_p = Path(req.cover_path) if req.cover_path else Path("Why_Skyscrapers_Are_Designed_To_Sway_Cover.jpg")
    bundle = omni_distributor.generate_omni_packages(
        topic=req.topic,
        video_path=vid_p,
        cover_path=cov_p,
        key_facts=req.key_facts,
        language=req.language,
    )
    return bundle


# --- Karpathy Micrograd Scalar Autograd Endpoints ---

class NeuralOptimizeRequest(BaseModel):
    curiosity_gap: float = 0.85
    object_prominence: float = 0.80
    contrast_clahe: float = 0.75
    eye_catchlight_glint: float = 0.70
    safe_zone_adherence: float = 0.95
    text_cognitive_speed: float = 0.85
    emotional_valence: float = 0.80
    audio_sub_bass_energy: float = 0.85


@app.post("/api/v1/neural/optimize")
def optimize_thumbnail_gradient_api(req: NeuralOptimizeRequest):
    """
    Micrograd Neural Autograd Engine (Karpathy scalar autograd DAG).
    Computes exact d(CTR)/d(param) gradients and optimizes design parameters via gradient ascent.
    """
    from short_video_pipeline.micrograd_engine import viral_neural_engine

    features = req.dict()
    opt_params, insights = viral_neural_engine.optimize_thumbnail_parameters_via_gradient_ascent(features)
    pred_before = viral_neural_engine.predict_ctr_and_retention(features)
    pred_after = viral_neural_engine.predict_ctr_and_retention(opt_params)
    return {
        "engine": "Karpathy Micrograd Scalar Autodiff (Zero External Deps)",
        "prediction_before": pred_before,
        "prediction_after_gradient_ascent": pred_after,
        "optimized_parameters": opt_params,
        "gradient_insights": insights,
    }


# --- Upgraded Pipeline Endpoints (FFmpeg Contract, Hybrid QA, Plannotator, Vault, AG-UI) ---

class HybridAuditRequest(BaseModel):
    beats: list[dict[str, Any]]
    cuts: list[dict[str, Any]] = []
    mp4_path: Optional[str] = None
    enforce_media_minimums: bool = True
    max_duration_s: float = 105.0


class PlannotatorFeedbackRequest(BaseModel):
    job_id: str
    topic: Optional[str] = ""
    global_note: str = ""
    annotations: list[dict[str, Any]] = []


class VaultExportRequest(BaseModel):
    case_id: str
    title: str
    niche: str = "investigative_crime_hindi"
    beats: list[dict[str, Any]]
    evidence_sources: list[str] = []
    deliverables: dict[str, str] = {}
    qa_score: float = 95.0


@app.get("/api/v1/ffmpeg/contracts")
def get_ffmpeg_contracts():
    """Returns machine-readable FFmpeg tool schemas derived from argparse (ffmpeg-skill pattern)."""
    from short_video_pipeline.ffmpeg_contract import ffmpeg_contract

    return ffmpeg_contract.export_tool_contracts()


@app.get("/api/v1/ffmpeg/probe")
def probe_media_api(path: str):
    """Probes video/audio streams, resolution, FPS, and codecs via local ffprobe."""
    from dataclasses import asdict
    from short_video_pipeline.ffmpeg_contract import ffmpeg_contract

    return asdict(ffmpeg_contract.probe_media(path))


@app.get("/api/v1/design/tokens")
def get_design_tokens():
    """Returns centralized 9:16 ShortVideoStudio visual design tokens and safe-zone geometry."""
    from short_video_pipeline.design_system import export_design_tokens_json

    return export_design_tokens_json()


@app.get("/api/v1/trends/live")
def discover_live_trends(topic: Optional[str] = None, niche: str = "all", limit: int = 10):
    """Zero-key 30-day multi-platform trend discovery across Reddit, HN, Polymarket, and Google News."""
    from dataclasses import asdict
    from short_video_pipeline.storyline_studio.trend_radar import trend_radar
    from short_video_pipeline.storyline_studio.virality_scorer import virality_scorer

    trends = trend_radar.discover_trending(limit=limit, topic=topic, niche=niche)
    scored = virality_scorer.score_topics(trends)
    return {
        "topic_query": topic,
        "niche": niche,
        "trends": [asdict(t) for t in trends],
        "ranked": [asdict(s) for s in scored],
    }


@app.post("/api/v1/qa/hybrid-audit")
def run_hybrid_qa_audit(req: HybridAuditRequest):
    """Runs deterministic AGENTS.md rules + optional FFmpeg verification + compact delegate prompt."""
    from dataclasses import asdict
    from short_video_pipeline.hybrid_qa_critic import hybrid_qa_critic

    report = hybrid_qa_critic.audit(
        beats=req.beats,
        cuts=req.cuts,
        mp4_path=req.mp4_path,
        enforce_media_minimums=req.enforce_media_minimums,
        max_duration_s=req.max_duration_s,
    )
    return asdict(report)


@app.post("/api/v1/plannotator/render", response_class=HTMLResponse)
def render_plannotator_page(req: HybridAuditRequest):
    """Renders interactive dark-slate Plannotator HTML for beat annotation and proof review."""
    from short_video_pipeline.hybrid_qa_critic import hybrid_qa_critic
    from short_video_pipeline.plannotator import plannotator

    qa_rep = hybrid_qa_critic.audit(beats=req.beats, cuts=req.cuts, enforce_media_minimums=False)
    html_doc = plannotator.build_html(
        job_id="live_preview",
        topic=(req.beats[0].get("beat_id", "Storyboard Review") if req.beats else "Storyboard Review"),
        beats=req.beats,
        cuts=req.cuts,
        qa_report=qa_rep,
    )
    return HTMLResponse(content=html_doc)


@app.post("/api/v1/plannotator/feedback")
def save_plannotator_feedback(req: PlannotatorFeedbackRequest):
    """Saves structured beat-level user annotations for agent pickup."""
    from short_video_pipeline.plannotator import plannotator

    out = plannotator.save_feedback(req.job_id, req.annotations, global_note=req.global_note)
    return {"status": "saved", "feedback_path": str(out), "annotation_count": len(req.annotations)}


@app.post("/api/v1/vault/export")
def export_obsidian_vault_case(req: VaultExportRequest):
    """Exports case knowledge note (.md) and Obsidian JSON Canvas (.canvas)."""
    from short_video_pipeline.vault_and_ledger import vault_and_ledger

    paths = vault_and_ledger.export_obsidian_case(
        case_id=req.case_id,
        title=req.title,
        niche=req.niche,
        beats=req.beats,
        evidence_sources=req.evidence_sources,
        deliverables=req.deliverables,
        qa_score=req.qa_score,
    )
    return {k: str(v) for k, v in paths.items()}


@app.get("/api/v1/jobs/{job_id}/events")
def stream_job_events(job_id: str):
    """Streams AG-UI compatible Server-Sent Events for a job run."""
    from short_video_pipeline.ag_ui_events import AgUIEmitter

    return StreamingResponse(AgUIEmitter.stream_sse(job_id), media_type="text/event-stream")


class HDEnhanceRequest(BaseModel):
    src_path: str
    out_path: Optional[str] = None
    media_type: str = "image"  # image | video
    max_seconds: Optional[float] = 8.0


@app.post("/api/v1/media/enhance-hd")
def enhance_media_hd_api(req: HDEnhanceRequest):
    """Upgrades any sub-HD image or video clip to true 9:16 1080x1920 HD using Real-ESRGAN/Vulkan+CAS."""
    from dataclasses import asdict
    from short_video_pipeline.hd_media_enhancer import hd_enhancer

    if req.media_type == "video":
        out = hd_enhancer.ensure_hd_video_clip(req.src_path, out_clip=req.out_path, max_seconds=req.max_seconds)
        chk = hd_enhancer.check_video_hd(out)
    else:
        out = hd_enhancer.ensure_hd_image(req.src_path, out_path=req.out_path)
        chk = hd_enhancer.check_image_hd(out)
    return {"output": str(out), "hd_check": asdict(chk)}


class IndianVoiceRequest(BaseModel):
    beats: list[str]
    voice_key: str = "rv_audio"
    style: str = "hrithik_baritone"
    out_dir: str = "output/indian_voice_api"
    music_bed: Optional[str] = None


@app.post("/api/v1/voice/indian")
def synthesize_indian_voice_api(req: IndianVoiceRequest):
    """Synthesizes Indian neural narration with acronym normalization, WordBoundary ASS, and -14 LUFS mastering."""
    from short_video_pipeline.voice.indian_voice_engine import build_indian_voice_track

    music_p = Path(req.music_bed) if req.music_bed else None
    return build_indian_voice_track(
        req.beats,
        Path(req.out_dir),
        voice_key=req.voice_key,
        style=req.style,
        music_bed=music_p,
    )







