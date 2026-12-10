"""Drive a local web app with Playwright, using Anthropic's webapp-testing skill (Apache-2.0).

Pin: vendor/anthropic-skills @ c82f95bc9d46711013adb11f692bcd915f559ce0 (skills/webapp-testing only)
Repo: https://github.com/anthropics/skills  (its LICENSE.txt is Apache-2.0; the repo has no top-level licence)

The skill's `scripts/with_server.py` starts one or more dev servers, waits for their ports, runs a command and
cleans up. Here it checks the project's own browser pieces (fx3d scenes, HyperFrames previews, anything under
`http://localhost`). It is for testing our own app only: `localhost_only()` rejects a URL that is not
a loopback address; use it on any URL a caller hands to a test script. Servers are started from the job's own
`webapp_server` command, never fetched from a page.
The skill is installed verbatim as `.agents/skills/webapp-testing`; examples stay in `examples/`.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".agents" / "skills" / "webapp-testing"
VENDOR = ROOT / "vendor" / "anthropic-skills" / "skills" / "webapp-testing"
WITH_SERVER = SKILL_DIR / "scripts" / "with_server.py"
PIN = "c82f95bc9d46711013adb11f692bcd915f559ce0"
CREDIT = "Web app testing: webapp-testing from anthropics/skills (Apache-2.0)"
LOOPBACK = ("localhost", "127.0.0.1", "::1")
TIMEOUT_S = 600


def localhost_only(url: str) -> str:
    """Return the URL when it points at this machine; raise otherwise."""
    host = urlparse(url).hostname or ""
    if host not in LOOPBACK and not host.endswith(".localhost"):
        raise ValueError(f"webapp-testing only drives local apps; {url!r} is not a loopback address")
    return url


def with_server_command(servers: list[tuple[str, int]], script: Path, args: list[str] | None = None,
                        python: str | None = None) -> list[str]:
    """`with_server.py --server CMD --port N ... -- python script.py args`."""
    if not servers:
        raise ValueError("at least one (command, port) server is needed")
    cmd = [python or sys.executable, str(WITH_SERVER)]
    for command, port in servers:
        if not command.strip() or not 0 < int(port) < 65536:
            raise ValueError(f"bad server entry ({command!r}, {port!r})")
        cmd += ["--server", command, "--port", str(int(port))]
    return cmd + ["--", python or sys.executable, str(script), *(args or [])]


def ready() -> list[str]:
    """What is missing before a test can run. Empty means ready."""
    problems: list[str] = []
    if not WITH_SERVER.is_file():
        problems.append(f"webapp-testing not installed at {SKILL_DIR} (pin {PIN})")
    if importlib.util.find_spec("playwright") is None:
        problems.append("pip install playwright, then: python -m playwright install chromium")
    return problems


def run_test(servers: list[tuple[str, int]], script: Path, args: list[str] | None = None, cwd: Path | None = None) -> str:
    problems = ready()
    if problems:
        raise FileNotFoundError("; ".join(problems))
    done = subprocess.run(with_server_command(servers, script, args), cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=TIMEOUT_S, check=False)
    if done.returncode != 0:
        raise RuntimeError(f"webapp test failed ({done.returncode}): {(done.stderr or done.stdout).strip()[-400:]}")
    return done.stdout


class WebappTesting:
    """Pipeline provider. Dry-run records the pin; a real run needs `webapp_script` and `webapp_server` on the job."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        script, server = job.params.get("webapp_script"), job.params.get("webapp_server")
        if ctx.dry_run or not script or not server:
            return {"webapp_testing": PIN}
        output = run_test([(str(server), int(job.params.get("webapp_port", 5173)))], Path(str(script)),
                          cwd=Path(job.params["webapp_cwd"]) if job.params.get("webapp_cwd") else None)
        report = job.dir / "webapp-test.txt"
        report.write_text(output, encoding="utf-8")
        return {"webapp_testing": report.name}
