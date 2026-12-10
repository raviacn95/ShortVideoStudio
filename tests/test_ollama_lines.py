from __future__ import annotations

import io
import json
import urllib.error

import pytest

from studio.story import ollama_lines as ol


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    ol._dead.clear()
    monkeypatch.delenv("STUDIO_OLLAMA_MODELS", raising=False)
    yield
    ol._dead.clear()


def _reply(content: dict) -> io.BytesIO:
    return io.BytesIO(json.dumps({"message": {"content": json.dumps(content)}}).encode())


def test_unpaid_cloud_model_is_skipped_after_first_402(monkeypatch) -> None:
    calls: list[str] = []
    good = {"hooks": ["Why tall towers sway in wind"] * 3, "lines": ["Tall towers bend a little in strong wind."] * 4}

    def fake_urlopen(req, timeout):
        model = json.loads(req.data)["model"]
        calls.append(model)
        if "cloud" in model:
            raise urllib.error.HTTPError(req.full_url, 402, "Payment Required", {}, None)
        return _reply(good)

    monkeypatch.setattr(ol.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("STUDIO_OLLAMA_MODELS", "kimi-k2.6:cloud,qwen3:latest")
    assert ol.ollama_lines("why towers sway", 4)["model"] == "qwen3:latest"
    assert ol.ollama_lines("why towers sway", 4)["model"] == "qwen3:latest"
    assert calls == ["kimi-k2.6:cloud", "qwen3:latest", "qwen3:latest"]


def test_request_is_capped_and_schema_constrained(monkeypatch) -> None:
    seen = {}

    def fake_urlopen(req, timeout):
        seen.update(json.loads(req.data))
        return _reply({"hooks": ["a b c d e"] * 3, "lines": ["one two three four"] * 2})

    monkeypatch.setattr(ol.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("STUDIO_OLLAMA_MODELS", "qwen3:latest")
    ol.ollama_lines("bees", 2, {"niche": "science explainers", "tone": "calm"})
    assert seen["options"]["num_predict"] == ol.max_tokens(2)
    assert ol.max_tokens(11) > ol.max_tokens(7)
    assert seen["format"]["properties"]["lines"]["minItems"] == 2 == seen["format"]["properties"]["lines"]["maxItems"]
    assert seen["format"]["required"] == ["hooks", "lines"]
    assert "science explainers" in seen["messages"][0]["content"]


def test_long_lines_end_at_a_clause_not_mid_phrase() -> None:
    line = "Worker bees collect nectar from flowers using their long tongues, then fly home quickly"
    assert ol._clip(line) == "Worker bees collect nectar from flowers using their long tongues."
    assert ol._clip("Short line here.") == "Short line here."


def test_writer_file_supplies_lines_and_short_stock_searches(tmp_path, monkeypatch) -> None:
    path = tmp_path / "w.json"
    path.write_text(json.dumps({"model": "claude", "hooks": ["one two three four"] * 3,
                                "lines": ["jet engines roar on takeoff", "but round windows survive the pressure"], "visuals": ["jet engine", "round porthole window"]}))
    monkeypatch.setenv("STUDIO_WRITER_FILE", str(path))
    out = ol.ollama_lines("t", 2)
    assert out["model"] == "claude" and out["visuals"] == ["jet engine", "round porthole window"]


def test_writer_ai_images_are_sparse_and_bounded():
    import json as _json
    from studio.story.ollama_lines import _parse
    raw = _json.dumps({"hooks": ["a b c", "d e f", "g h i"], "lines": ["one two three"] * 3,
                       "ai_images": {"1": "octopus heart  diagram", "9": "out of range", "x": "bad", "2": ""}})
    out = _parse(raw, 3)
    assert out["ai_images"] == {1: "octopus heart diagram"}
