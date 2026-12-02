from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class Provider(Protocol):
    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]: ...


def load_provider(spec: dict[str, Any], options: dict[str, Any]) -> Provider:
    module_name, _, attr = str(spec["class"]).partition(":")
    cls = getattr(importlib.import_module(module_name), attr)
    return cls(**{**(spec.get("options") or {}), **options})
