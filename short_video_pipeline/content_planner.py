"""
content_planner.py — Automated Editorial Calendar & Content Pillar Strategy Engine
Incorporates architecture from:
- Easel (content_planner.py)
- Trend2Video-Pro (Automated scheduling & multi-stage planning)

Manages: Multi-Pillar Distribution, Optimal Release Window Scheduling,
and Production Lifecycle Tracking (IDEATED -> SCRIPTED -> RENDERED -> PUBLISHED).
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from short_video_pipeline.trend_discovery_agent import trend_agent, TrendingTopicCandidate

log = logging.getLogger("content_planner")


@dataclass
class EditorialSlot:
    slot_id: str
    target_date: str # YYYY-MM-DD
    target_time: str # e.g. "18:30"
    target_pillar: str # science_paradox, engineering_megastructure, sports_hero, untold_history
    topic: str
    target_audience: str
    pipeline_state: str # "IDEATED", "RESEARCHED", "SCRIPTED", "RENDERED", "STAGED", "PUBLISHED"
    predicted_engagement_tier: str # "VIRAL_TIER_1" (500K+), "TIER_2" (100K-500K), "TIER_3"
    job_id: Optional[str] = None
    media_path: Optional[str] = None
    bundle_path: Optional[str] = None
    # Compatibility aliases
    scheduled_date: str = ""
    target_release_time: str = ""
    slot_window: str = "Evening Prime Viral"
    category: str = ""
    hook_blueprint: str = ""
    status: str = ""

    def __post_init__(self):
        if not self.scheduled_date:
            self.scheduled_date = self.target_date
        if not self.target_release_time:
            self.target_release_time = self.target_time
        if not self.category:
            self.category = self.target_pillar
        if not self.status:
            self.status = "PLANNED" if self.pipeline_state == "IDEATED" else self.pipeline_state
        if not self.hook_blueprint:
            self.hook_blueprint = f"The hidden engineering paradox behind {self.topic}"


@dataclass
class WeeklyEditorialPlan:
    week_id: str
    start_date: str
    end_date: str
    slots: list[EditorialSlot]
    pillar_distribution: dict[str, int]
    total_slots: int
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    # Compatibility aliases
    week_label: str = ""
    scheduled_slots: list[EditorialSlot] = field(default_factory=list)
    pillars_represented: list[str] = field(default_factory=list)
    projected_weekly_reach: int = 1500000

    def __post_init__(self):
        if not self.week_label:
            self.week_label = self.week_id
        if not self.scheduled_slots:
            self.scheduled_slots = self.slots
        if not self.pillars_represented:
            self.pillars_represented = list(self.pillar_distribution.keys())


class ContentPlannerAgent:
    """
    Automated Editorial Planning and Content Pillar Strategy Engine.
    Schedules high-performing content across optimal daily peak attention windows.
    """

    OPTIMAL_RELEASE_WINDOWS = [
        {"name": "Morning Commute", "time": "08:30", "focus": "Fast curiosity & inspiration"},
        {"name": "Lunch Break", "time": "12:30", "focus": "Engaging science paradoxes"},
        {"name": "Evening Prime Viral", "time": "18:30", "focus": "Deep megastructures & hero journeys"},
    ]

    PILLARS = {
        "science_paradox": {
            "name": "Science & Nature Paradox",
            "description": "Counterintuitive physical phenomena, chemical reactions, and biology mysteries.",
            "target_ratio": 0.30,
        },
        "engineering_megastructure": {
            "name": "Engineering & Megastructures",
            "description": "Aviation, colossal bridges, skyscraper physics, and aerospace triumphs.",
            "target_ratio": 0.35,
        },
        "sports_hero": {
            "name": "Sports Prodigy & Hero Arc",
            "description": "Young record breakers, underdog sacrifices, and iconic sporting triumphs.",
            "target_ratio": 0.20,
        },
        "untold_history": {
            "name": "Untold History & Disasters",
            "description": "Historical lessons, structural failures, and forgotten engineering blueprints.",
            "target_ratio": 0.15,
        },
    }

    def __init__(self, plan_dir: Optional[Path | str] = None):
        self.plan_dir = Path(plan_dir or "output/editorial_calendar")
        self.plan_dir.mkdir(parents=True, exist_ok=True)

    def generate_weekly_plan(
        self,
        start_date_str: Optional[str] = None,
        posts_per_day: int = 1,
        auto_fill_trends: bool = True,
    ) -> WeeklyEditorialPlan:
        """
        Builds a 7-day editorial calendar, automatically mapping trending topics
        to balanced thematic pillars and optimal release time windows.
        """
        now = datetime.now()
        start = datetime.strptime(start_date_str, "%Y-%m-%d") if start_date_str else now
        
        # Pull latest trending candidates
        trending_pool = []
        if auto_fill_trends:
            batch = trend_agent.evaluate_and_rank_trends(limit=12)
            trending_pool = list(batch.top_recommended)

        slots: list[EditorialSlot] = []
        pillar_keys = list(self.PILLARS.keys())
        pillar_counts = {p: 0 for p in pillar_keys}

        # Daily mapping across 7 days
        for day_offset in range(7):
            curr_date = start + timedelta(days=day_offset)
            date_str = curr_date.strftime("%Y-%m-%d")

            for post_idx in range(posts_per_day):
                # Round-robin or balanced pillar selection
                pillar = pillar_keys[(day_offset + post_idx) % len(pillar_keys)]
                pillar_counts[pillar] += 1

                # Select best matching trending topic
                selected_topic = None
                matched_idx = -1
                for idx, t in enumerate(trending_pool):
                    if (pillar == "sports_hero" and t.category == "sports") or \
                       (pillar == "engineering_megastructure" and t.category in {"engineering", "technology"}) or \
                       (pillar == "science_paradox" and t.category in {"science", "aviation"}) or \
                       (pillar == "untold_history" and t.category in {"history", "engineering"}):
                        selected_topic = t.title
                        matched_idx = idx
                        break

                if matched_idx >= 0:
                    trending_pool.pop(matched_idx)
                else:
                    # Fallback curated evergreen pillar topic
                    if pillar == "science_paradox":
                        selected_topic = "Why Roman Concrete Gets Stronger With Age"
                    elif pillar == "engineering_megastructure":
                        selected_topic = "Why Skyscrapers Are Designed To Sway"
                    elif pillar == "sports_hero":
                        selected_topic = "Vaibhav Suryavanshi 13-Year-Old Cricket Prodigy"
                    else:
                        selected_topic = "Why Airplane Windows Have Square Corners (1954 Comet Lesson)"

                # Assign optimal posting window (evening prime default for single daily post)
                release_time = "18:30" if posts_per_day == 1 else self.OPTIMAL_RELEASE_WINDOWS[post_idx % 3]["time"]
                
                slot = EditorialSlot(
                    slot_id=f"slot_{date_str.replace('-', '')}_{post_idx+1:02d}",
                    target_date=date_str,
                    target_time=release_time,
                    target_pillar=pillar,
                    topic=selected_topic,
                    target_audience="General Curiosity, Engineering & High-Retention Reels Viewers",
                    pipeline_state="IDEATED",
                    predicted_engagement_tier="VIRAL_TIER_1" if pillar in {"sports_hero", "engineering_megastructure"} else "TIER_2",
                )
                slots.append(slot)

        week_id = f"week_{start.strftime('%Y_W%W')}"
        plan = WeeklyEditorialPlan(
            week_id=week_id,
            start_date=start.strftime("%Y-%m-%d"),
            end_date=(start + timedelta(days=6)).strftime("%Y-%m-%d"),
            slots=slots,
            pillar_distribution=pillar_counts,
            total_slots=len(slots),
        )

        # Save to disk
        out_file = self.plan_dir / f"{week_id}_editorial_plan.json"
        out_file.write_text(json.dumps(asdict(plan), indent=2), encoding="utf-8")
        (self.plan_dir / "latest_editorial_plan.json").write_text(json.dumps(asdict(plan), indent=2), encoding="utf-8")

        return plan

    def schedule_single_topic(
        self,
        topic: str,
        category: str = "science_paradox",
        target_date: Optional[str] = None,
        release_window: str = "Evening Prime Viral",
    ) -> EditorialSlot:
        """Schedules an ad-hoc topic into the prime retention release window."""
        today_str = target_date or datetime.now().strftime("%Y-%m-%d")
        window_time = "18:30"
        for w in self.OPTIMAL_RELEASE_WINDOWS:
            if w["name"].lower() == release_window.lower():
                window_time = w["time"]
                break

        slot = EditorialSlot(
            slot_id=f"slot_{today_str.replace('-', '')}_{abs(hash(topic)) % 1000:03d}",
            target_date=today_str,
            target_time=window_time,
            target_pillar=category,
            topic=topic,
            target_audience="High-Retention Reels Viewers",
            pipeline_state="IDEATED",
            predicted_engagement_tier="VIRAL_TIER_1",
            scheduled_date=today_str,
            target_release_time=window_time,
            slot_window=release_window,
            category=category,
            status="PLANNED",
        )
        return slot

    def update_slot_status(
        self,
        slot_id: str,
        new_state: str,
        job_id: Optional[str] = None,
        media_path: Optional[str] = None,
        bundle_path: Optional[str] = None,
    ) -> bool:
        """Updates pipeline lifecycle of a planned editorial slot."""
        latest_file = self.plan_dir / "latest_editorial_plan.json"
        if not latest_file.exists():
            return False

        data = json.loads(latest_file.read_text(encoding="utf-8"))
        updated = False
        for s in data.get("slots", []):
            if s.get("slot_id") == slot_id:
                s["pipeline_state"] = new_state
                if job_id:
                    s["job_id"] = job_id
                if media_path:
                    s["media_path"] = media_path
                if bundle_path:
                    s["bundle_path"] = bundle_path
                updated = True
                break

        if updated:
            latest_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return updated


# Global Singleton Instance
content_planner = ContentPlannerAgent()
