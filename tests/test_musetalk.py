from types import SimpleNamespace

import pytest

from adapters.musetalk import PIN, MuseTalk, weights_ready
from studio.config import load_config
from studio.pipeline import FatalStageError


def test_louder_frames_score_higher() -> None:
    import numpy as np
    from studio.avatar.cpu_talk import frame_gains

    samples = np.zeros(16000, np.float32)
    samples[8000:8800] = 0.8
    gains = frame_gains(samples, 16000, 25, 25)
    assert gains[12] > gains[0]
    assert gains[12] == 1.0


def test_no_weights_means_not_ready(tmp_path) -> None:
    assert weights_ready(None) is False
    assert weights_ready(tmp_path) is False


def test_refuses_a_face_without_a_consent_profile(tmp_path) -> None:
    job = SimpleNamespace(params={}, dir=tmp_path)
    ctx = SimpleNamespace(cfg=load_config(), dry_run=True)
    with pytest.raises(FatalStageError, match="profile"):
        MuseTalk().run(job, None, ctx)
    assert PIN.startswith("c7513c27")
