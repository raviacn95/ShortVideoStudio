"""Read a setting from the process environment, else from the Windows user environment.

A value saved with `setx NAME value` (or SetEnvironmentVariable(..., 'User')) lands in the
registry and is invisible to already-running shells; reading it here makes it work at once.
"""
from __future__ import annotations

import os


def get(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if value or os.name != "nt":
        return value
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as reg:
            return str(winreg.QueryValueEx(reg, name)[0]).strip()
    except OSError:
        return ""
