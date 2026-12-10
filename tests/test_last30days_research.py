from pathlib import Path

from adapters.last30days import PUBLIC_SOURCES, research_command


def test_script_research_stays_on_public_sources(tmp_path: Path) -> None:
    cmd = research_command("sensex 1992", tmp_path / "research.json")
    joined = " ".join(cmd)
    assert "--no-browser-cookies" in cmd
    assert "--search" in cmd
    assert PUBLIC_SOURCES in cmd
    for blocked in ("x", "instagram", "tiktok", "linkedin"):
        assert blocked not in PUBLIC_SOURCES.split(",")
    assert "AUTH_TOKEN" not in joined
