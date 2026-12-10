"""sindresorhus/awesome is an index of lists, not a render stage.

Pin: sindresorhus/awesome @ bc98e517ddca672f55f9857d714fc3ea3c3540b2 (CC0-1.0).
The list is not cloned and nothing in it is executed.
"""
from __future__ import annotations

from typing import Any

PIN = "bc98e517ddca672f55f9857d714fc3ea3c3540b2"


def catalog() -> dict[str, Any]:
    return {
        "repo": "sindresorhus/awesome",
        "pin": PIN,
        "license": "CC0-1.0",
        "cloned": False,
        "role": "index of lists",
    }


class AwesomeIndex:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        return {"awesome": PIN}
