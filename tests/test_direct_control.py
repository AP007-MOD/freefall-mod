"""What an AI app gets over MCP when it works in a Windows app: closing by
mouse asks, shortcuts Background cannot send are refused without a question,
"sent" is not "done", and the next picture is later than the action."""

import asyncio

import pytest

from brain_host import as_brain_host
from freefall.brain.loop import needs_drive_on_windows
from freefall.commands import parse_line
from freefall.decide.local import LocalDecider
from freefall.mcp import told
from freefall.safety.gate import SafetyGate
from freefall.server.session import ACT_SETTLE_S
from test_server import ack, client, frame, until


@pytest.fixture(autouse=True)
def windows_brain(monkeypatch):
    as_brain_host(monkeypatch, "windows")


def verdict(line, element):
    gate = SafetyGate(LocalDecider(), live=True, platform="windows")
    return asyncio.run(gate.assess(parse_line(line), targets=[element] if element else []))


@pytest.mark.parametrize(
    "element",
    [
        {"role": "button", "title": "Close"},
        {"role": "button", "title": "Close Tab"},
        {"role": "button", "label": "Close window"},
        {"role": "menuitem", "title": "Exit"},
        {"role": "menuitem", "title": "Close all tabs"},
    ],
)
@pytest.mark.parametrize("line", ["click 10 10", "double 10 10", "press enter"])
def test_closing_with_the_mouse_asks(element, line):
    v = verdict(line, element)
    assert v.action == "confirm", v
    assert "target is" in v.reason


@pytest.mark.parametrize(
    "element",
    [
        {"role": "button", "title": "Save"},
        {"role": "button", "title": "Enclose"},
        {"role": "tab", "title": "Close friends"},
        {"role": "link", "title": "Closed issues"},
        {"role": "button", "title": "Close", "dialog": "About Notepad"},
    ],
)
def test_other_clicks_do_not_ask(element):
    assert verdict("click 10 10", element).action == "allow"


def test_which_lines_background_cannot_send_on_windows():
    for line in ["press ctrl+w", "press ctrl+s", "press alt+f4", "press shift+tab", "hold ctrl"]:
        assert needs_drive_on_windows(parse_line(line)), line
    for line in ["press enter", "press tab", "press f5", "release ctrl", "hold mouse", 'type "Hello"']:
        assert not needs_drive_on_windows(parse_line(line)), line


def test_sent_is_not_ok():
    assert told(["click 1 2 (ok)"]) == ["click 1 2 (sent; look at the next picture)"]
    assert told(['type "a (ok) b" (ok)']) == ['type "a (ok) b" (sent; look at the next picture)']
    kept = [
        'press #3 (button "Save") (ok)',
        "click 1 2 (denied: not confirmed)",
        'note "x" (ok)',
        "click 1 2 (ok, simulated)",
    ]
    assert told(kept) == kept


def test_a_shortcut_background_cannot_send_is_refused_without_asking():
    async def run():
        async with client("background", client="freefall-windows/0.3", platform="windows") as (ws, s):
            done = await s.call("act", lines=["press ctrl+w"])
            assert done == ["press ctrl+w (refused: shortcuts with Ctrl, Alt, Shift or Win need Drive mode)"]

    asyncio.run(run())


def test_the_next_picture_is_later_than_the_action():
    async def run():
        async with client("background") as (ws, s):
            work = asyncio.create_task(s.call("act", lines=["click 5 5"]))
            c = (await until(ws, "computer.commands"))["cmds"][0]
            await ack(ws, c)
            assert await work == ["click 5 5 (ok)"]
            look = asyncio.create_task(s.call("observe"))
            await ws.send(frame(18))  # taken before the app could react
            await asyncio.sleep(0.1)
            assert not look.done()
            # Still inside the settle time: Notepad had not drawn the step
            # 0.3 s after it (0.3.1 test), so a picture this early is refused.
            await asyncio.sleep(ACT_SETTLE_S / 2)
            await ws.send(frame(19))
            await asyncio.sleep(0.1)
            assert not look.done()
            await asyncio.sleep(ACT_SETTLE_S / 2 + 0.2)
            await ws.send(frame(20))
            async with asyncio.timeout(3):
                assert (await look)["seq"] == 20

    asyncio.run(run())
