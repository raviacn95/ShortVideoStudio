"""
social_caption_engine.py — S-Tier Automated Caption & Social Publishing Engine
==============================================================================
Automatically generates ready-to-post Instagram Reels captions, short summaries,
high-retention hooks, algorithmic hashtags, and pinned discussion comments
every time ANY video is produced in ShortVideoStudio.

Features:
1. Multi-Tier Instagram Formats:
   - High-Retention Long-Form Carousel/Reel Caption (Story Hook + Key Facts + CTA + Hashtags)
   - Punchy Micro-Caption (for fast TikTok/Shorts/Reels viral scrolling)
   - 2-Sentence Ultra-Short Video Summary (for quick executive/viewer skimming)
2. Interactive First Comment (Discussion Seeder for algorithmic comment boosting)
3. Auto-Saves to:
   - `{video_stem}_instagram_post.txt` (Instant copy-paste file alongside master video)
   - `{video_stem}_social_bundle.json` (Structured JSON for auto-publishers / APIs)
4. Terminal Visual Card Printer (Instantly displays formatted ready-to-post content in terminal logs)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional


@dataclass
class SocialPostPackage:
    topic: str
    headline_hook: str
    short_summary_2_lines: str
    instagram_full_caption: str
    instagram_micro_caption: str
    key_takeaways: List[str]
    pinned_first_comment: str
    viral_hashtags: List[str]
    call_to_action: str
    audio_credit: str = "Original Audio • Mastered at -14.0 LUFS"
    best_posting_times: str = "18:00 - 21:00 (Peak Evening Engagement)"
    estimated_reading_time_s: int = 20
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SocialCaptionEngine:
    """
    World-class Instagram & Social Caption Generator.
    Produces high-converting, curiosity-driven captions and summaries tailored to documentary reels.
    """

    def generate_post_package(
        self,
        topic: str,
        key_facts: List[str],
        big_numbers: Optional[List[str]] = None,
        emotional_hook: Optional[str] = None,
        category: str = "Science & Technology",
    ) -> SocialPostPackage:
        clean_topic = topic.strip()
        facts = key_facts if key_facts else [
            "Defies conventional wisdom with verified physical evidence.",
            "Engineered under extreme conditions where failure was not an option.",
            "Paves the way for the next breakthrough in human capability.",
        ]

        # 1. Headline Hook
        if emotional_hook:
            headline = f"⚡ {emotional_hook.strip('\"')}"
        else:
            headline = f"⚡ WHAT REALLY HAPPENED WITH {clean_topic.upper()}?"

        # 2. 2-Line Ultra-Short Summary (Humanized, zero AI slop)
        from short_video_pipeline.anti_slop_critic import anti_slop_critic
        if len(facts) >= 2:
            short_summary = anti_slop_critic.humanize(f"{facts[0]} {facts[1]}")
        else:
            short_summary = anti_slop_critic.humanize(f"The verified story behind {clean_topic}.")

        # 3. Pinned Discussion First Comment (Triggers Instagram algorithm engagement score)
        t_low = clean_topic.lower()
        if "moon" in t_low or "space" in t_low or "supercomputer" in t_low:
            pinned_comment = (
                f"💬 QUESTION: With AI now making decisions 384,000 km away on the Moon, "
                f"would you trust an autonomous AI to govern the first off-world human colony? "
                f"Drop your honest answer below! 👇"
            )
        elif "miner" in t_low or "chile" in t_low or "rescue" in t_low:
            pinned_comment = (
                f"💬 QUESTION: 69 days trapped 700 meters underground with only 2 spoons of tuna every 48 hours. "
                f"Could modern engineering pull this off again today? Comment below! 👇"
            )
        else:
            pinned_comment = (
                f"💬 QUESTION: Which fact about {clean_topic} surprised you the most? "
                f"Let's discuss in the comments below! 👇"
            )

        # 4. Tailored Algorithmic Hashtags
        base_tags = [
            "#reels", "#explorepage", "#viralreels", "#reelsinstagram",
            "#learnoninstagram", "#edutok", "#documentary", "#mindblowing"
        ]

        topic_tags = []
        if "moon" in t_low or "astrolab" in t_low or "supercomputer" in t_low or "nasa" in t_low:
            topic_tags = [
                "#MoonMission", "#Artemis", "#SpaceXStarship", "#ArtificialIntelligence",
                "#Supercomputer", "#NASA", "#LunarBase", "#SpaceExploration",
                "#FutureTechnology", "#EngineeringMarvels", "#AstronomyLovers"
            ]
        elif "chile" in t_low or "miner" in t_low:
            topic_tags = [
                "#Los33", "#ChileanMiners", "#SanJoseMine", "#SurvivalStory",
                "#MiracleUnderground", "#HumanCourage", "#EngineeringHero",
                "#InspirationalStory", "#HistoricRescue"
            ]
        else:
            import re
            words = [re.sub(r"[^A-Za-z0-9]", "", w).capitalize() for w in clean_topic.split()]
            words = [w for w in words if len(w) > 3]
            topic_tags = [f"#{w}" for w in words] + ["#Engineering", "#ScienceFacts", "#DidYouKnow"]

        combined_tags = list(dict.fromkeys(topic_tags + base_tags))[:8]

        # 5. Full High-Retention Instagram Caption
        bullets_text = "\n".join([f"🔹 {fact}" for fact in facts[:4]])
        big_nums_text = ""
        if big_numbers:
            big_nums_text = "\n" + "\n".join([f"📊 {bn}" for bn in big_numbers[:3]]) + "\n"

        cta = "👉 Save this Reel for later & share with someone fascinated by real breakthroughs!"

        full_caption_lines = [
            headline,
            "",
            f"Most people only know the surface headline of {clean_topic}. But when you look at the raw data and verified engineering reality, the real story is far more astonishing:",
            "",
            bullets_text,
            big_nums_text.rstrip(),
            "",
            "Why this matters:",
            f"It proves that when extreme conditions push human engineering to the absolute limit, impossible barriers break.",
            "",
            cta,
            "",
            " ".join(combined_tags)
        ]
        full_caption = anti_slop_critic.humanize("\n".join([line for line in full_caption_lines if line is not None]))
        lint_rep = anti_slop_critic.lint_caption(full_caption, combined_tags)
        if not lint_rep.passed:
            full_caption = f"{full_caption}\n\nWhat would you have done?"

        # 6. Micro-Caption (for fast scrolling)
        micro_caption = (
            f"{headline}\n\n"
            f"{facts[0]}\n\n"
            f"Would you have believed this was possible? Watch full breakdown 👆\n\n"
            f"{' '.join(combined_tags[:7])}"
        )

        return SocialPostPackage(
            topic=clean_topic,
            headline_hook=headline,
            short_summary_2_lines=short_summary,
            instagram_full_caption=full_caption,
            instagram_micro_caption=micro_caption,
            key_takeaways=facts,
            pinned_first_comment=pinned_comment,
            viral_hashtags=combined_tags,
            call_to_action=cta,
        )

    def auto_export_and_display(
        self,
        package: SocialPostPackage,
        output_prefix: Path,
        print_to_terminal: bool = True,
    ) -> tuple[Path, Path]:
        """
        Saves ready-to-post text file and structured JSON bundle,
        and optionally renders an executive ready-to-post card in the terminal.
        """
        txt_path = output_prefix.parent / f"{output_prefix.stem}_instagram_post.txt"
        json_path = output_prefix.parent / f"{output_prefix.stem}_social_bundle.json"

        # 1. Write clean text file for 1-click clipboard copy
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("=" * 70 + "\n")
            f.write(f"📲 INSTAGRAM REELS READY-TO-POST PACKAGE: {package.topic.upper()}\n")
            f.write("=" * 70 + "\n\n")
            f.write("📌 2-LINE SHORT SUMMARY (FOR PREVIEWS / BIO / EMAIL):\n")
            f.write(package.short_summary_2_lines + "\n\n")
            f.write("-" * 70 + "\n")
            f.write("📝 FULL HIGH-RETENTION INSTAGRAM CAPTION (COPY & PASTE):\n")
            f.write("-" * 70 + "\n")
            f.write(package.instagram_full_caption + "\n\n")
            f.write("-" * 70 + "\n")
            f.write("💬 PINNED FIRST COMMENT (POST WITHIN 60 SECONDS FOR ALGORITHM BOOST):\n")
            f.write("-" * 70 + "\n")
            f.write(package.pinned_first_comment + "\n\n")
            f.write("-" * 70 + "\n")
            f.write("⚡ FAST-SCROLL MICRO-CAPTION (ALTERNATIVE FOR TIKTOK/SHORTS):\n")
            f.write("-" * 70 + "\n")
            f.write(package.instagram_micro_caption + "\n\n")
            f.write("=" * 70 + "\n")
            f.write(f"⏰ BEST POSTING TIME: {package.best_posting_times}\n")
            f.write(f"🎵 AUDIO MASTERY: {package.audio_credit}\n")
            f.write("=" * 70 + "\n")

        # 2. Write structured JSON
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(asdict(package), f, indent=2, ensure_ascii=False)

        # 3. Print terminal display card if requested
        if print_to_terminal:
            self._print_terminal_card(package, txt_path)

        return txt_path, json_path

    def _print_terminal_card(self, pkg: SocialPostPackage, txt_path: Path):
        print("\n" + "╔" + "═" * 73 + "╗")
        print(f"║ 📲 READY-TO-POST INSTAGRAM PACKAGE GENERATED AUTO-DISPLAY             ║")
        print("╠" + "═" * 73 + "╣")
        print(f"║ 🏷️ TOPIC: {pkg.topic[:60]:<60}║")
        print(f"║ 📁 SAVED TO: {str(txt_path.name):<58}║")
        print("╟" + "─" * 73 + "╢")
        print("║ 📌 SHORT SUMMARY:                                                       ║")
        sum_lines = [pkg.short_summary_2_lines[i:i+68] for i in range(0, len(pkg.short_summary_2_lines), 68)]
        for sl in sum_lines:
            print(f"║   {sl:<69} ║")
        print("╟" + "─" * 73 + "╢")
        print("║ 💬 PINNED FIRST COMMENT:                                                ║")
        comm_lines = [pkg.pinned_first_comment[i:i+68] for i in range(0, len(pkg.pinned_first_comment), 68)]
        for cl in comm_lines:
            print(f"║   {cl:<69} ║")
        print("╟" + "─" * 73 + "╢")
        print(f"║ ⏰ BEST POSTING TIME: {pkg.best_posting_times:<49}║")
        print("╚" + "═" * 73 + "╝\n")


# Global Singleton Instance
social_caption_engine = SocialCaptionEngine()
