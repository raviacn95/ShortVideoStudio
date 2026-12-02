"""
ultimate_studio.py — Unified Master CLI & Service Runner for ShortVideoStudio
Combines:
- OpenMontage documentary timeline & visual sourcing
- DramaClaw FastAPI automation server
- Universal AI Film Director & Narrative Film Direction (180° rule, eyelines, camera angles)
- AI Cinematic Pipeline (character & scene consistency)
- Viral DNA Engine (6 pillars of virality)
- Thumbnail Intelligence Agent (20 candidates, CTR ranking, top 5 covers)
- Retention Analyzer Agent (pacing & pattern interrupts)
- Sports Story Agent (Vaibhav Suryavanshi & prodigies)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure workspace root and short_video_pipeline are on sys.path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from short_video_pipeline.ultimate_orchestrator import ultimate_orchestrator
from short_video_pipeline.viral_dna_engine import viral_dna
from short_video_pipeline.thumbnail_intelligence import thumbnail_agent
from short_video_pipeline.sports_story_agent import sports_story_agent
from short_video_pipeline.instagram_publisher import instagram_publisher
from short_video_pipeline.trend_discovery_agent import trend_agent
from short_video_pipeline.competitor_intel import competitor_agent
from short_video_pipeline.content_planner import content_planner
from short_video_pipeline.clips_studio import clips_studio
from short_video_pipeline.performance_learning import learning_engine, PostMetrics
from short_video_pipeline.hook_ab_tester import hook_tester
from short_video_pipeline.omni_channel_distributor import omni_distributor


def main():
    parser = argparse.ArgumentParser(
        description="Ultimate ShortVideoStudio CLI — 10-Agent High-Retention Production Pipeline",
    )
    parser.add_argument("--topic", default="Vaibhav Suryavanshi 13-Year-Old Cricket Prodigy", help="Video topic")
    parser.add_argument("--sports", action="store_true", default=False, help="Enable Sports & Hero Prodigy Story Arc")
    parser.add_argument("--lang", default="hi", choices=["hi", "en", "hinglish"], help="Narration language")
    parser.add_argument("--server", action="store_true", help="Launch DramaClaw FastAPI Automation Server")
    parser.add_argument("--port", type=int, default=8000, help="Server port (default: 8000)")
    parser.add_argument("--thumbnails", action="store_true", help="Generate 20 thumbnails and export top 5 covers only")
    parser.add_argument("--score", action="store_true", help="Run pre-render Viral DNA scoring on topic")
    parser.add_argument("--publish-instagram", action="store_true", help="Stage or publish video to Instagram Reels")
    parser.add_argument("--video", type=str, default="", help="Path to video MP4 to publish")
    parser.add_argument("--cover", type=str, default="", help="Path to cover JPG image")
    parser.add_argument("--live", action="store_true", default=False, help="Attempt live upload using Meta Graph API")
    parser.add_argument("--trends", action="store_true", help="Scan and rank viral trending topics (Google Trends, YouTube, Reddit, News)")
    parser.add_argument("--competitor", type=str, default="", help="Analyze competitor angle and decode winning hook (e.g. moneyandwhy, magnatesmedia)")
    parser.add_argument("--calendar", action="store_true", help="Generate weekly 4-pillar release calendar")
    parser.add_argument("--clip-video", type=str, default="", help="Convert long-form landscape video to 9:16 vertical shorts (Clips Studio)")
    parser.add_argument("--learn", type=str, default="", help="Ingest post metrics JSON file to update AutoViralAI learning weights")
    parser.add_argument("--hook-battle", action="store_true", help="Run 3-variant Multi-Hook A/B testing with simulated retention curves")
    parser.add_argument("--omni", action="store_true", help="Generate Omni-Channel Syndication packages (Reels, Shorts, TikTok, LinkedIn)")

    args = parser.parse_args()

    # 1. Server Mode
    if args.server:
        import uvicorn
        print(f"\n🚀 Launching DramaClaw FastAPI Server on http://127.0.0.1:{args.port} ...")
        print(f"📖 Interactive Swagger Docs: http://127.0.0.1:{args.port}/docs\n")
        uvicorn.run("short_video_pipeline.fastapi_engine:app", host="127.0.0.1", port=args.port, reload=False)
        return

    # 2. Thumbnail Intelligence Mode
    if args.thumbnails:
        print(f"\n🎨 [Thumbnail Intelligence] Generating 20 candidates for: {args.topic}")
        concepts = thumbnail_agent.generate_20_candidate_concepts(args.topic, is_sports=args.sports)
        scored = thumbnail_agent.score_concepts(concepts)
        exported = thumbnail_agent.render_and_export_top_5(scored, output_prefix="thumb_winner")
        print(f"\n🏆 Top Winner: {scored[0].concept.title_headline} - {scored[0].concept.sub_hook} ({scored[0].predicted_ctr_score:.1f}% CTR)")
        print(f"📁 Exported 5 covers to: {thumbnail_agent.export_dir}\n")
        return

    # 3. Viral DNA Score Mode
    if args.score:
        print(f"\n⚡ [Viral DNA Engine] Scoring script for: {args.topic}")
        if args.sports or "vaibhav" in args.topic.lower():
            reel = sports_story_agent.build_vaibhav_suryavanshi_reel()
            beats = reel.to_script_beats(args.lang)
        else:
            beats = [
                {"beat_id": "b1", "text": f"Why {args.topic} is an unsolved mystery!", "duration": 4.0},
                {"beat_id": "b2", "text": "Here is what happens behind the scenes.", "duration": 6.0},
                {"beat_id": "b3", "text": "The danger suddenly reached extreme levels.", "duration": 8.0},
                {"beat_id": "b4", "text": "The hidden engineering mechanism was revealed.", "duration": 9.0},
                {"beat_id": "b5", "text": "And that is why this saves lives every day...", "duration": 7.0},
            ]
        card = viral_dna.evaluate_script(beats, topic=args.topic)
        print(card.summary_markdown())
        return

    # 4. Instagram Publisher Mode
    if args.publish_instagram:
        video_p = Path(args.video) if args.video else Path("Why_Roman_Concrete_Gets_Stronger_With_Age_Master.mp4")
        cover_p = Path(args.cover) if args.cover else Path("Why_Roman_Concrete_Gets_Stronger_With_Age_Cover.jpg")
        print(f"\n🚀 [Instagram Publisher] Staging Reel for: {args.topic}")
        print(f"   Video: {video_p} | Cover: {cover_p}")
        
        preflight = instagram_publisher.preflight_check(video_p, cover_p)
        print(f"   Preflight Status: {'PASS' if preflight.is_valid else 'FAIL'} ({preflight.width}x{preflight.height}, {preflight.duration_s:.1f}s, {preflight.video_codec}/{preflight.audio_codec})")
        if not preflight.is_valid:
            print(f"   ❌ Errors: {preflight.errors}")
            return

        ig_pkg = instagram_publisher.stage_or_publish_reel(
            video_path=video_p,
            cover_path=cover_p,
            topic=args.topic,
            key_facts=[
                "Lime clasts from hot-mixing quicklime at >200°C act as reactive healing reservoirs.",
                "Rainwater dissolves lime into Ca2+ ions, recrystallizing as calcite to seal fissures.",
                "Volcanic pozzolana reacts with seawater to grow interlocking Al-tobermorite crystals.",
                "Zero rusting steel rebar means Roman structures outlast modern concrete by millennia.",
            ],
            force_live=args.live,
        )
        print(f"\n✅ Package Status: {ig_pkg.status}")
        print(f"📄 Caption Preview:\n-------------------------------------\n{ig_pkg.caption}\n-------------------------------------")
        print(f"💬 Pinned First Comment:\n{ig_pkg.first_comment}")
        print(f"\n📦 Saved bundle: {video_p.parent / 'instagram_publish_bundle.json'}\n")
        return

    # 5. Trend Discovery Mode (Easel / Trend2Video-Pro)
    if args.trends:
        print(f"\n📈 [Trend Discovery Agent] Scanning Google Trends, Reddit, YouTube Trending & Global News...")
        batch = trend_agent.evaluate_and_rank_trends(limit=10)
        print(f"\n🔥 Discovered {batch.total_candidates} trending topics across {len(batch.scanned_sources)} platforms.")
        print("-" * 75)
        for idx, t in enumerate(batch.top_recommended[:5], 1):
            print(f"#{idx} [{t.category.upper()}] {t.title}")
            print(f"   Viral Score: {t.composite_viral_score:.1f}/100 | Source: {t.source_platform}")
            print(f"   Hook: \"{t.suggested_hook}\"")
            print(f"   Why Trending: {t.why_trending}\n")
        print(f"💾 Full batch cached to output/trends/{batch.batch_id}.json\n")
        return

    # 6. Competitor Intelligence Mode (Content Ideas / Veritasium / MagnatesMedia)
    if args.competitor or ("--competitor" in sys.argv):
        channel = args.competitor if args.competitor else "moneyandwhy"
        print(f"\n👀 [Competitor Intel Agent] Analyzing competitor channel '@{channel}' on topic: '{args.topic}'")
        angle = competitor_agent.generate_superior_angle(args.topic, preferred_channel=channel)
        print(f"\n⚔️ Target Channel: @{angle.competitor_channel}")
        print(f"📉 Competitor Flaw: {angle.competitor_format_flaw}")
        print(f"🏆 Superior Explainer Angle: {angle.superior_angle}")
        print(f"⚡ Winning Hook: \"{angle.winning_hook_blueprint}\"")
        print(f"🛡️ Rule 18 Proof Strategy: {angle.visual_proof_strategy}")
        print(f"💡 Psychological Trigger: {angle.psychological_trigger}\n")
        return

    # 7. Content Planner Calendar Mode (Easel content_planner)
    if args.calendar:
        print(f"\n📅 [Content Planner Agent] Generating 7-Day 4-Pillar Release Calendar...")
        plan = content_planner.generate_weekly_plan()
        print(f"\n📆 Week: {plan.week_label} | Total Slots: {plan.total_slots} | Est. Weekly Reach: {plan.projected_weekly_reach:,} views")
        print("-" * 75)
        for slot in plan.scheduled_slots:
            print(f"[{slot.scheduled_date} | {slot.slot_window} ({slot.target_release_time})] {slot.topic}")
            print(f"   Pillar: {slot.category} | Hook: \"{slot.hook_blueprint}\"")
        print(f"\n💾 Saved to output/content_calendar.json\n")
        return

    # 8. Clips Studio Mode (Long-form Podcast / Interview to Shorts)
    if args.clip_video:
        source_vid = Path(args.clip_video)
        print(f"\n🎬 [Clips Studio] Converting long-form video to 9:16 vertical shorts: {source_vid}")
        if not source_vid.exists():
            print(f"❌ Error: Source video does not exist: {source_vid}")
            return
        report = clips_studio.process_longform_video(source_vid, topic_title=args.topic, target_clips_count=3)
        print(f"\n✅ Extracted {report.total_clips} viral shorts in {report.processing_time_s}s:")
        for c in report.clips_extracted:
            print(f"   - [{c.clip_id}] {c.duration_s}s ({c.virality_score}/100 virality) -> {c.output_mp4_path}")
        return

    # 9. Performance Learning Mode (AutoViralAI Closed Loop)
    if args.learn:
        metrics_file = Path(args.learn)
        print(f"\n🧠 [AutoViralAI Performance Learning] Ingesting metrics from: {metrics_file}")
        if not metrics_file.exists():
            print(f"❌ Error: Metrics file not found: {metrics_file}")
            return
        import json
        with open(metrics_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        p_metrics = PostMetrics(**data)
        res = learning_engine.ingest_metrics(p_metrics)
        insights = learning_engine.generate_learning_insights()
        print(f"✅ Ingestion Result: {res}")
        print("\n📊 Updated System Insights:")
        for ins in insights.insights_summary:
            print(f"   • {ins}")
        return

    # 10. Multi-Hook A/B Retention Battle Mode
    if args.hook_battle:
        print(f"\n⚔️ [Hook A/B Testing Engine] Simulating 3-Hook Battle for: '{args.topic}'")
        report = hook_tester.run_hook_battle(topic=args.topic)
        print(f"\n🏆 Statistical Winner: {report.winning_variant_id} (Confidence: {report.statistical_confidence}%)")
        print(f"📝 Executive Summary: {report.executive_summary}\n")
        print("-" * 75)
        for v in report.variants:
            tag = " [WINNER]" if v.variant_id == report.winning_variant_id else ""
            print(f"• {v.variant_id} ({v.archetype}){tag}:")
            print(f"   Headline: \"{v.headline}\"")
            print(f"   Hook: \"{v.spoken_hook_english}\"")
            print(f"   3s Hold: {v.predicted_3s_retention}% | 30s Dip: {v.predicted_30s_retention}% | Virality Score: {v.virality_score}/100\n")
        return

    # 11. Omni-Channel Syndication Mode
    if args.omni:
        video_p = Path(args.video) if args.video else Path("Why_Skyscrapers_Are_Designed_To_Sway_Master.mp4")
        cover_p = Path(args.cover) if args.cover else Path("Why_Skyscrapers_Are_Designed_To_Sway_Cover.jpg")
        print(f"\n🌐 [Omni-Channel Syndication Engine] Formatting packages for: '{args.topic}'")
        print(f"   Source Master: {video_p} | Cover: {cover_p}")
        bundle = omni_distributor.generate_omni_packages(
            topic=args.topic,
            video_path=video_p,
            cover_path=cover_p,
            language=args.lang,
        )
        print(f"\n✅ Generated Omni-Channel Bundle ({bundle.job_id}):")
        for plat_key, p in bundle.platforms.items():
            print(f"   • {p.platform_name}: \"{p.title}\" -> {p.target_format}")
            print(f"     Optimization: {p.algorithm_optimization_tip}")
            print(f"     Best Window: {p.best_posting_window}\n")
        print(f"📁 Exported ready drop-files to: {omni_distributor.export_dir}\n")
        return

    # 12. Default: Run Full Unified Stack Orchestrator
    is_sports_mode = args.sports or ("vaibhav" in args.topic.lower())
    pkg = ultimate_orchestrator.run(
        topic=args.topic,
        language=args.lang,
        is_sports=is_sports_mode,
    )
    print(f"\n🎉 Pipeline Finished! Package generated for job: {pkg.job_id}")


if __name__ == "__main__":
    main()
