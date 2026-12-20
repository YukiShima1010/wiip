from fractions import Fraction as F

import pytest

from wiip.core.actions import ActionRegistry, BUILTIN
from wiip.core.cycle import CycleTracker
from wiip.core.direction import Direction, classify
from wiip.core.focus import pick
from wiip.core.geometry import MonitorInfo, Rect
from wiip.core.history import WindowHistory
from wiip.core.keymap import find_conflicts, os_reserved_warning, parse_chord, split_binding
from wiip.core.padding import grid_rect
from wiip.core.resolve import Context, resolve
from wiip.core.snap_zones import zone_at
from wiip.core.stash_model import hidden_rect, pick_edge

WORK = Rect(0, 0, 1920, 1152)
MON = MonitorInfo(0, Rect(0, 0, 1920, 1200), WORK)
REG = ActionRegistry(cycles=[{"id": "left", "items": ["left_half", "left_two_thirds", "left_third"]}])


def ctx(**kw):
    base = dict(hwnd=1, frame=Rect(100, 100, 800, 600), monitor=MON, monitors=(MON,))
    base.update(kw)
    return Context(**base)


def test_direction_four_and_eight():
    assert classify(100, -100, 20) == Direction.TOP_RIGHT
    assert classify(100, -40, 20, directions=4) == Direction.RIGHT
    assert classify(5, 5, 20) is None


@pytest.mark.parametrize("aid,expected", [
    ("left_half", Rect(0, 0, 960, 1152)),
    ("bottom_right_quarter", Rect(960, 576, 960, 576)),
    ("right_third", Rect(1280, 0, 640, 1152)),
    ("center_third", Rect(640, 0, 640, 1152)),
])
def test_grid(aid, expected):
    assert resolve(BUILTIN[aid], ctx()).rect == expected


def test_odd_remainder_goes_right_and_no_gap():
    w = Rect(0, 0, 1001, 11)
    l = grid_rect(w, (0, 0, F(1, 2), 1)); r = grid_rect(w, (F(1, 2), 0, F(1, 2), 1))
    assert l.right == r.x and r.right == 1001


def test_padding():
    r = grid_rect(WORK, (0, 0, F(1, 2), 1), outer=10, inner=8)
    assert r == Rect(10, 10, 960 - 10 - 4, 1152 - 20)


def test_maximize_and_noops():
    assert resolve(BUILTIN["maximize"], ctx()).op == "maximize"
    assert resolve(BUILTIN["undo"], ctx()).op == "noop"
    assert resolve(BUILTIN["next_screen"], ctx()).op == "noop"


def test_center_and_move_clamp():
    assert resolve(BUILTIN["center"], ctx()).rect == Rect(560, 276, 800, 600)
    p = resolve(BUILTIN["move_left"], ctx(frame=Rect(10, 0, 100, 100)))
    assert p.rect.x == 0


def test_resize_limits():
    p = resolve(BUILTIN["smaller"], ctx(frame=Rect(0, 0, 210, 130)))
    assert p.rect.w >= 200 and p.rect.h >= 120


def test_screen_move_maps_relative():
    m2 = MonitorInfo(1, Rect(1920, 0, 1000, 1000), Rect(1920, 0, 1000, 1000))
    c = ctx(frame=Rect(0, 0, 960, 1152), monitors=(MON, m2))
    p = resolve(BUILTIN["next_screen"], c)
    assert p.monitor_id == 1 and p.rect.x == 1920 and p.rect.w == 500


def test_cycle_rules():
    t = CycleTracker(1500)
    rects = [Rect(0, 0, 960, 1152), Rect(0, 0, 1280, 1152), Rect(0, 0, 640, 1152)]
    assert t.next_index("c", 1, Rect(5, 5, 1, 1), rects, 0.0) == 0
    assert t.next_index("c", 1, None, rects, 0.5) == 1
    assert t.next_index("c", 1, None, rects, 5.0) == 0      # タイムアウト
    t2 = CycleTracker()
    assert t2.next_index("c", 1, Rect(0, 0, 960, 1152), rects, 0.0) == 1   # 現在枠が項目に一致


def test_cycle_resolve():
    a = REG.get("cycle:left")
    c = ctx(cycle_items=REG.cycles, cycle_index=1)
    assert resolve(a, c, REG.get).rect == Rect(0, 0, 1280, 1152)


def test_history():
    h = WindowHistory()
    h.record(1, Rect(1, 1, 1, 1)); h.record(1, Rect(2, 2, 2, 2))
    assert h.initial(1) == Rect(1, 1, 1, 1) and h.pop_previous(1) == Rect(2, 2, 2, 2)
    for i in range(30):
        h.record(2, Rect(i, 0, 1, 1))
    assert len(h._stack[2]) == 20


def test_focus_pick():
    cur = Rect(500, 500, 100, 100)
    cands = [(1, Rect(800, 500, 100, 100)), (2, Rect(800, 900, 100, 100)), (3, Rect(0, 500, 100, 100))]
    assert pick(cur, cands, "right") == 1 and pick(cur, cands, "left") == 3 and pick(cur, cands, "up") is None


def test_keymap():
    assert parse_chord(["Win", "Alt", "LCtrl"]) == parse_chord(["LCtrl", "Alt", "Win"])
    mods, vk = split_binding(["Ctrl", "Alt", "Enter"])
    assert vk == 0x0D and len(mods) == 2
    assert split_binding(["A", "B"]) is None
    c = find_conflicts([{"action": "a", "keys": ["Left"]}, {"action": "b", "keys": ["Left"]}])
    assert c == [("a", "b")]
    assert os_reserved_warning(["Win", "L"]) and not os_reserved_warning(["Win", "Left"])


def test_snap_zone():
    from wiip.core.geometry import Point
    assert zone_at(Point(0, 500), MON, (MON,), 4, 48) == "left"
    assert zone_at(Point(0, 10), MON, (MON,), 4, 48) == "top_left"
    assert zone_at(Point(960, 0), MON, (MON,), 4, 48) == "top"
    assert zone_at(Point(500, 500), MON, (MON,), 4, 48) is None
    m2 = MonitorInfo(1, Rect(1920, 0, 1000, 1000), Rect(1920, 0, 1000, 1000))
    assert zone_at(Point(1919, 500), MON, (MON, m2), 4, 48) is None


def test_stash_model():
    f = Rect(100, 100, 800, 600)
    assert pick_edge(f, MON, (MON,), None) == "left"
    assert hidden_rect(f, WORK, "left", 12).x == -788
    assert hidden_rect(f, WORK, "right", 12).x == 1908
    m2 = MonitorInfo(1, Rect(-1000, 0, 1000, 1000), Rect(-1000, 0, 1000, 1000))
    assert pick_edge(f, MON, (MON, m2), None) == "right"
