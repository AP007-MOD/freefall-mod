"""Drive in Private mode (one shared app): system shortcuts are refused before
they reach the client, with the rest of that turn. Posted to the system they
would type into Start or the app switcher."""

import asyncio

import pytest
from brain_host import as_brain_host
from test_brain import make
from test_server import client

from freefall.brain.loop import global_shortcut
from freefall.commands import parse_line


def press(keys):
    return parse_line(f"press {keys}", width=100, height=100)


@pytest.mark.parametrize("keys", ["win", "win+s", "win+r", "win+tab", "alt+tab", "alt+shift+tab", "ctrl+esc"])
def test_system_shortcuts_are_recognised(keys):
    assert global_shortcut(press(keys)), keys


@pytest.mark.parametrize("keys", ["ctrl+l", "alt+f4", "ctrl+space", "ctrl+v", "return"])
def test_ordinary_shortcuts_still_run(keys):
    assert not global_shortcut(press(keys)), keys
    assert not global_shortcut(parse_line('type "win+r"', width=100, height=100))


def test_a_system_shortcut_is_refused_with_the_rest_of_its_turn(monkeypatch):
    as_brain_host(monkeypatch, "windows")
    brain, provider, backend, _ = make(
        ['press win+r\ntype "cmd"\npress return\ndone "ran"\n', 'done "ok"\n'],
        private_drive=True,
        platform="windows",
        app_client=True,
        app_response_timeout_s=0.05,
        early_done_threshold=None,
    )
    brain.cfg.dry_run = False
    result = asyncio.run(brain.run("open the run box"))
    assert backend.posted == [] and result.turns == 2
    ctx2 = provider.calls[1]["messages"][1].content
    assert "refused: in Private mode system shortcuts and screenshots are not sent" in ctx2
    assert "(skipped: an earlier line was refused)" in ctx2


def test_the_session_sets_private_drive_only_for_drive_with_a_shared_app():
    async def run():
        async with client("drive", drive_consent=True, target_app="FixtureApp", capture="app") as (_, s):
            assert s.brain().cfg.private_drive
        async with client("drive", drive_consent=True, capture="screen") as (_, s):
            assert not s.brain().cfg.private_drive
        async with client("background", target_app="FixtureApp", capture="app") as (_, s):
            assert not s.brain().cfg.private_drive

    asyncio.run(run())
