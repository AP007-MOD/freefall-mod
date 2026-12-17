"""The client's OS, from `platform` in session.create.

This fork ships a Windows client and planner only. The other two names stay
because the safety gate's shared rules, and the tests that hold them, are
written per platform (safety/gate.py).
"""

from __future__ import annotations


PLATFORMS = ("macos", "windows", "linux")
PLATFORM_NAMES = {"macos": "macOS", "windows": "Windows", "linux": "Linux"}


def local_platform() -> str:
    """The brain's own OS."""
    return "windows"


def resolve_platform(platform: str | None) -> str:
    if platform is None:
        return local_platform()
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform {platform!r}")
    return platform
