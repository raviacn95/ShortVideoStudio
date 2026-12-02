from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from short_video_pipeline.project_memory import ProjectMemory, scrub_secrets  # noqa: E402


def test_secret_scrubbing_and_mem0_fact_consolidation(tmp_path: Path):
    raw = "GEMINI_API_KEY=AIzaSyDummySecretValue1234567890 token sk-test1234567890abcdef"
    redacted = scrub_secrets(raw)
    assert "AIzaSy" not in redacted and "sk-test" not in redacted
    assert "[REDACTED]" in redacted

    mem = ProjectMemory(tmp_path)
    id1 = mem.upsert_fact("arch:qa", "QA Engine", "Initial score 93.0", files=["produce_apollo13_video.py"])
    id2 = mem.upsert_fact("arch:qa", "QA Engine", "Updated score 96.5", files=["produce_apollo13_video.py"])
    assert id1 == id2
    assert mem.stats()["tiers"]["semantic"] == 1
    got = mem.get_observations([id1])
    assert got[0].summary == "Updated score 96.5"


def test_progressive_disclosure_fts5_and_procedural_ranking(tmp_path: Path):
    mem = ProjectMemory(tmp_path)
    mem.add_memory(
        tier="episodic",
        kind="code_edit",
        title="Edited validate_mix comment",
        summary="Touched validate_mix spacing in editor",
        files=["produce_apollo13_video.py"],
    )
    lid = mem.record_lesson(
        "validate_mix minimum 1.00s cut rule",
        "Keep min_cut_s=1.00 to avoid bad duration failures in validate_mix",
        fix_hint="Update snap_cuts_zero_splits",
        files=["short_video_pipeline/cinematic_engine_v2.py"],
    )

    tl = mem.timeline(limit=5)
    assert len(tl) == 2

    hits = mem.search("validate_mix", limit=5, file_hint="cinematic_engine_v2.py")
    assert hits[0].id == lid
    assert hits[0].tier == "procedural"

    details = mem.get_observations([lid])
    assert details[0].details == "Update snap_cuts_zero_splits"


def test_antigravity_hooks_end_to_end_from_agents_cwd(tmp_path: Path):
    agents_dir = tmp_path / ".agents"
    scripts_dir = tmp_path / "scripts"
    agents_dir.mkdir(parents=True)
    scripts_dir.mkdir(parents=True)
    # Use the real workspace hook script against an isolated tmp workspace
    real_hook = ROOT / "scripts" / "memory_hook.py"

    t0 = time.perf_counter()
    edit_payload = json.dumps({
        "conversationId": "conv-test-1",
        "workspacePaths": [str(tmp_path)],
        "toolCall": {
            "name": "edit_file",
            "args": {
                "Path": str(tmp_path / "short_video_pipeline" / "fast_4k_renderer.py"),
                "Replacement": "rust_threads=3  # AIzaSyFakeKeyMustBeScrubbed123456",
            },
        },
        "stepIdx": 4,
    })
    res_post = subprocess.run(
        [sys.executable, str(real_hook), "post-tool"],
        input=edit_payload, text=True, capture_output=True, cwd=str(agents_dir), check=True,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert json.loads(res_post.stdout) == {}
    assert elapsed_ms < 2000.0

    # Simulate pytest command failure capture -> procedural lesson
    cmd_fail_payload = json.dumps({
        "conversationId": "conv-test-1",
        "workspacePaths": [str(tmp_path)],
        "toolCall": {"name": "run_command", "args": {"CommandLine": "python -m pytest tests/test_demo.py"}},
        "error": "exit status 1",
    })
    res_fail = subprocess.run(
        [sys.executable, str(real_hook), "post-tool"],
        input=cmd_fail_payload, text=True, capture_output=True, cwd=str(agents_dir), check=True,
    )
    assert json.loads(res_fail.stdout) == {}

    # Stop exports clean markdown ledger
    stop_payload = json.dumps({"conversationId": "conv-test-1", "workspacePaths": [str(tmp_path)], "lastUserInput": "Fix 4K render"})
    res_stop = subprocess.run(
        [sys.executable, str(real_hook), "stop"],
        input=stop_payload, text=True, capture_output=True, cwd=str(agents_dir), check=True,
    )
    assert json.loads(res_stop.stdout) == {}
    ledger = (tmp_path / ".agents" / "memory" / "MEMORY.md").read_text(encoding="utf-8")
    assert "AIzaSy" not in ledger
    assert "fast_4k_renderer.py" in ledger

    # Next SessionStart injects saved edits + procedural failures automatically
    start_payload = json.dumps({"conversationId": "conv-test-2", "workspacePaths": [str(tmp_path)], "lastUserInput": "pytest 4K"})
    res_start = subprocess.run(
        [sys.executable, str(real_hook), "session-start"],
        input=start_payload, text=True, capture_output=True, cwd=str(agents_dir), check=True,
    )
    parsed = json.loads(res_start.stdout)
    msg = parsed["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "ShortVideoStudio Persistent Project Memory" in msg
    assert "fast_4k_renderer.py" in msg


def test_real_workspace_hooks_json_and_mcp_tools():
    hooks_cfg = json.loads((ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8"))
    assert hooks_cfg["project-memory-lifecycle"]["enabled"] is True
    assert "SessionStart" in hooks_cfg["project-memory-lifecycle"]
    assert "PostToolUse" in hooks_cfg["project-memory-lifecycle"]
    assert "Stop" in hooks_cfg["project-memory-lifecycle"]

    import scripts.memory_mcp as mmcp  # noqa: WPS433

    hits = json.loads(mmcp.memory_search("RV_CINEMATIC_ENGINE_V2", limit=3))
    assert any("RV_CINEMATIC_ENGINE_V2" in h["title"] for h in hits)
    stats = json.loads(mmcp.memory_stats())
    assert stats["total_memories"] >= 8
