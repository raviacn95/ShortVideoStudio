from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.ai import uses_llm
from studio.analytics.learned import applied_patterns
from studio.pipeline import FatalStageError
from studio.story.generate import generate
from studio.story.lyric_board import export_board, prompt_for_lyrics
from adapters.awesome import catalog
from adapters.last30days import PIN, brief, research_topic
from studio.clip.select import clip_candidates

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class StoryLocal:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        series = ctx.cfg.series_cfg(job.series)
        patterns = applied_patterns(ctx.cfg.configs_dir)
        clip_source = job.params.get("clip")
        if clip_source:
            manifest = clip_candidates(Path(str(clip_source)), job.dir / "clips" / "source_manifest.json")
        else:
            manifest = None
        lyrics_text = None
        lyrics_path = job.params.get("lyrics_file")
        if lyrics_path:
            lyrics_text = Path(str(lyrics_path)).read_text(encoding="utf-8")
        data = generate(
            job.topic,
            series,
            mode=job.mode,
            series_id=job.series,
            learned=patterns or None,
            lyrics_text=lyrics_text,
            use_ollama=uses_llm(ctx.ai_mode, ctx.dry_run),
            judge_cache=job.dir / "hook_judge.json",
        )
        if ctx.ai_mode == "on" and not ctx.dry_run and job.mode != "lyrics" and not data.get("writer"):
            raise FatalStageError("ai mode on: Ollama did not return script lines (is it running?). Use --ai auto or --ai off to write without AI.")
        data["ai_mode"] = ctx.ai_mode
        research_path = job.dir / "research.json"
        if ctx.dry_run:
            research = {"skipped": True, "reason": "dry-run", "pin": PIN}
            research_path.write_text(json.dumps(research, indent=2), encoding="utf-8")
        else:
            research = research_topic(job.topic, research_path, use_llm=ctx.ai_mode != "off")
        data["research"] = brief(research)
        if manifest is not None:
            data["clip"] = {
                "pin": manifest.get("pin") or (manifest.get("profile") or {}).get("pin"),
                "skipped": bool(manifest.get("skipped")),
                "selected": len(manifest.get("selected") or []),
            }
        script_path = job.dir / "script.json"
        script_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        (job.dir / "awesome.json").write_text(json.dumps(catalog(), indent=2), encoding="utf-8")
        artifacts = {"script": "script.json", "research": "research.json", "awesome": "awesome.json"}
        if job.mode == "lyrics":
            lyrics_path = job.dir / "lyrics.json"
            lyrics_path.write_text(json.dumps(data["lyrics"], indent=2), encoding="utf-8")
            artifacts["lyrics"] = "lyrics.json"
            if data.get("format") == "motion_comic_lyric":
                board = export_board(data["beats"], title=str(series.get("title") or job.topic), workflow="free_lyric")
                (job.dir / "lyric_storyboard.json").write_text(json.dumps(board, indent=2), encoding="utf-8")
                artifacts["lyric_storyboard"] = "lyric_storyboard.json"
                raw = lyrics_text or "\n".join(
                    ln["text"] for sec in data["lyrics"].get("sections", []) for ln in sec.get("lines", [])
                )
                (job.dir / "claude_lyric_prompt.md").write_text(prompt_for_lyrics(raw), encoding="utf-8")
                artifacts["claude_lyric_prompt"] = "claude_lyric_prompt.md"
        ctx.log.info("story_written", extra={"job_id": job.id, "beats": len(data["beats"])})
        return artifacts
