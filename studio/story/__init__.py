from __future__ import annotations

from pathlib import Path

from studio.jobs import Job
from studio.pipeline import Stage as BaseStage
from studio.story.schema import ScriptError, validate_script


class Stage(BaseStage):
    name = "story"
    quality_sensitive = False

    def outputs(self, job: Job) -> list[Path]:
        paths = [job.dir / "script.json"]
        if job.mode == "lyrics":
            paths.append(job.dir / "lyrics.json")
        return paths

    def run(self, job: Job, ctx):
        artifacts = super().run(job, ctx)
        series = ctx.cfg.series_cfg(job.series)
        st = series["structure"]
        import json

        data = json.loads((job.dir / "script.json").read_text(encoding="utf-8"))
        try:
            validate_script(data, st["min_s"], st["max_s"], st["scene_min_s"], st["scene_max_s"], st["hook_max_words"])
        except ScriptError as exc:
            from studio.pipeline import FatalStageError

            raise FatalStageError(str(exc)) from exc
        errors = [str(item) for item in (data.get("gate_errors") or [])]
        if errors:
            from studio.pipeline import FatalStageError

            raise FatalStageError("retention gate: " + "; ".join(errors))
        from studio.story.generate import enforce_word_floor

        enforce_word_floor(data, st, mode=job.mode)
        return artifacts
