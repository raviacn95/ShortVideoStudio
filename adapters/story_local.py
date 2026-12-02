from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.analytics.learned import applied_patterns
from studio.story.generate import generate
from studio.story.lyric_board import export_board, prompt_for_lyrics

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class StoryLocal:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        series = ctx.cfg.series_cfg(job.series)
        patterns = applied_patterns(ctx.cfg.configs_dir)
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
            use_ollama=not ctx.dry_run,
            judge_cache=job.dir / "hook_judge.json",
        )
        script_path = job.dir / "script.json"
        script_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        artifacts = {"script": "script.json"}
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
