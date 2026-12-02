from __future__ import annotations

from typing import Any

from studio.pipeline import FatalStageError


class _Blocked:
    reason = "blocked"

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: object, stage: object, ctx: object) -> dict[str, str]:
        raise FatalStageError(self.reason)


class Wav2LipStub(_Blocked):
    reason = (
        "Wav2Lip refused: README at bac9a81e63ecc153202353372e5724b83d9e6322 restricts use to "
        "personal/research/non-commercial (LRS2 weights). Not enabled."
    )


class SadTalkerStub(_Blocked):
    reason = (
        "SadTalker refused: code is Apache-2.0 at cd4c0465ae0b54a6f85af57f5c65fec9fe23e7f8, "
        "but the LICENSE names unspecified third-party components and no weights license is stated. Not enabled."
    )


class DuixStub(_Blocked):
    reason = (
        "Duix-Avatar refused: community license at 1328feb5871448c8fa3d0e45b3bbc87e7c1d458a "
        "(MAU limits, not Apache). Not enabled."
    )
