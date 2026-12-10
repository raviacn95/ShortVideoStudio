"""Take selection for the Golu character voices (no model needed)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runs" / "kids_golu"))

from voices import plan_shards, score, too_long, trim  # noqa: E402


def _jobs(n):
    return [{"ref": f"r{i % 3}", "text": "एक दो " * (i % 4 + 1), "dest": f"{i}.wav"} for i in range(n)]


def test_one_shard_when_memory_is_tight():
    assert [len(s) for s in plan_shards(_jobs(9), free_gb=6.0)] == [9]
    assert [len(s) for s in plan_shards(_jobs(9), free_gb=1.0)] == [9]


def test_more_shards_only_when_each_model_fits():
    shards = plan_shards(_jobs(9), free_gb=12.0)

    assert len(shards) == 2
    assert sorted(j["dest"] for s in shards for j in s) == sorted(j["dest"] for j in _jobs(9))
    assert len(plan_shards(_jobs(9), free_gb=40.0)) == 3
    assert len(plan_shards(_jobs(1), free_gb=40.0)) == 1


def test_spelling_variants_do_not_count_as_errors():
    assert score("बाँटो, ख़ुशी बाँटो!", "बांटो खुशी बांटो") == 1.0


def test_wrong_words_score_low():
    assert score("गोलू, मुझे भूख लगी है!", "आज मौसम बहुत सुहाना था") < 0.5


def test_trim_drops_silence_and_returns_empty_for_silence():
    rate = 24000
    data = np.concatenate([np.zeros(rate), 0.5 * np.ones(rate), np.zeros(rate)]).astype("float32")

    assert len(trim(data, rate)) < 1.3 * rate
    assert trim(np.zeros(rate, "float32"), rate).size == 0


def test_babbling_after_a_short_line_is_flagged():
    assert too_long(np.zeros(24000 * 8), 24000, "और मैं?")
    assert not too_long(np.zeros(24000 * 2), 24000, "और मैं?")
