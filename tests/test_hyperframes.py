from adapters.hyperframes import CLI, render_command, render_env


def test_render_stays_local_and_pinned() -> None:
    cmd = render_command(__import__("pathlib").Path("out.mp4"), quality="final")
    assert CLI in cmd
    assert "--output" in cmd
    assert cmd[cmd.index("render") + 1] != "--yes"
    assert "cloud" not in cmd
    assert "lambda" not in cmd
    assert render_env()["HYPERFRAMES_NO_TELEMETRY"] == "1"
