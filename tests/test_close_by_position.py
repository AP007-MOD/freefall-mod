"""A pixel click where a Close button usually sits asks, even when the app
does not list that button.

Found in the 0.3.1 test on Windows (18 Dec 2026, One-app Drive, Notepad):
`click 940 40` on the X of a tab ran without the Allow/Deny box. Notepad
(WinUI) lists neither a tab's X nor the window's Minimize, Maximize and
Close buttons to UI Automation, not even in the raw view, so the smallest
element under the click was the tab itself, and closes_by_click skips tabs.
"""

import asyncio

import pytest

from freefall.commands import parse_line
from freefall.decide.fake import FakeDecider
from freefall.safety.gate import SafetyGate, closes_by_position
from freefall.types import Frame

from brain_host import as_brain_host

LEVELS = 5
LOW = 0.05 * (LEVELS - 1)  # the decider calls it harmless

SIZE = (1600, 849)  # the Notepad frame from the test
FRAME = Frame(jpeg=b"", width=SIZE[0], height=SIZE[1], t=0.0)

# Notepad's third tab as the table gives it: x 668..966, y 22..60.
TAB = dict(n=7, role="tab", title="freefall-0.3.1-test", x=668, y=22, w=298, h=38)
SETTINGS = dict(n=9, role="button", title="Settings", x=1545, y=62, w=38, h=40)
MINIMIZE = dict(n=10, role="button", title="Minimize", x=1420, y=8, w=46, h=38)
WINDOW = dict(n=1, role="window", title="freefall-0.3.1-test - Notepad", x=0, y=0, w=1600, h=849)


@pytest.fixture(autouse=True)
def _mp(monkeypatch):
    global MP
    MP = monkeypatch


def gate_for(platform, risk=LOW):
    as_brain_host(MP, platform)
    return SafetyGate(FakeDecider({"risk": risk}), platform=platform)


def assess(line, targets=(), platform="windows", frame=FRAME):
    gate = gate_for(platform)
    return asyncio.run(gate.assess(parse_line(line), frame, targets=targets))


def test_the_x_on_a_tab_asks():
    v = assess("click 940 40", [TAB])
    assert v.action == "confirm"
    assert v.reason.startswith('the right end of tab "freefall-0.3.1-test"')


def test_a_click_on_the_tab_title_does_not_ask():
    assert assess("click 740 40", [TAB]).action == "allow"


def test_a_narrow_tab_keeps_a_small_zone():
    narrow = dict(TAB, x=100, w=60)
    assert assess("click 155 40", [narrow]).action == "confirm"  # last 20 px
    assert assess("click 120 40", [narrow]).action == "allow"


@pytest.mark.parametrize("line", ["click 1560 27", "double 1500 20", "drag 100 400 1560 27"])
def test_the_window_corner_asks_on_windows(line):
    v = assess(line, [WINDOW])
    assert v.action == "confirm"
    assert v.reason.startswith("the window's top-right corner")


def test_the_window_corner_asks_with_nothing_listed():
    assert assess("click 1560 27", []).action == "confirm"


def test_a_named_button_in_the_corner_decides_by_its_name():
    assert assess("click 1440 27", [MINIMIZE, WINDOW]).action == "allow"
    close = dict(MINIMIZE, title="Close", x=1546)
    assert assess("click 1560 27", [close, WINDOW]).action == "confirm"  # closes_by_click


def test_below_the_corner_does_not_ask():
    assert assess("click 1563 80", [SETTINGS, WINDOW]).action == "allow"
    assert assess("click 800 400", [WINDOW]).action == "allow"


def test_the_corner_is_windows_only():
    assert assess("click 1560 27", [WINDOW], platform="macos").action == "allow"


def test_no_frame_no_corner_check():
    assert assess("click 1560 27", [WINDOW], frame=None).action == "allow"


def test_keys_and_typing_are_not_clicks():
    assert closes_by_position(parse_line("press ctrl+a"), [TAB], SIZE, "windows") == ""
    assert closes_by_position(parse_line('type "x"'), [TAB], SIZE, "windows") == ""
    assert closes_by_position(parse_line("move 1560 27"), [WINDOW], SIZE, "windows") == ""


def test_it_only_ever_adds_a_question():
    # A high score still asks, with or without the position.
    gate = gate_for("windows", 0.9 * (LEVELS - 1))
    for line, targets in (("click 740 40", [TAB]), ("click 940 40", [TAB])):
        assert asyncio.run(gate.assess(parse_line(line), FRAME, targets=targets)).action == "confirm"


def test_a_small_window_keeps_a_small_corner():
    small = Frame(jpeg=b"", width=100, height=100, t=0.0)
    assert assess("click 95 5", [], frame=small).action == "confirm"  # last 12.5 x 10
    assert assess("click 80 5", [], frame=small).action == "allow"
    assert assess("click 95 20", [], frame=small).action == "allow"
