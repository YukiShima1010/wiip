"""core/demo.py（動きのデモの終点）。"""
from wiip.config.defaults import CONFIG_SCHEMA  # noqa: F401
from wiip.core.actions import ActionRegistry
from wiip.core.demo import SCREEN, default_start, demo_frames, is_drawable
from wiip.core.geometry import Rect


def _reg():
    from wiip.config.defaults import DEFAULT_CYCLES
    return ActionRegistry([], DEFAULT_CYCLES)


def test_basic_endpoints():
    r = _reg()
    assert demo_frames("left_half", r) == [Rect(0, 0, 800, 1000)]
    assert demo_frames("maximize", r) == [SCREEN]
    tr = demo_frames("top_right_quarter", r)
    assert tr == [Rect(800, 0, 800, 500)]
    c = demo_frames("center", r)[0]
    assert c == default_start()


def test_not_drawable():
    r = _reg()
    for a in ("minimize", "close", "stash_left", "undo", "focus_left"):
        if r.get(a):
            assert demo_frames(a, r) is None and not is_drawable(r.get(a))


def test_cycle_has_one_frame_per_item():
    r = _reg()
    cyc = r.get("cycle:left")
    assert cyc is not None
    items = r.cycles[cyc.params["cycle"]]
    assert len(demo_frames("cycle:left", r)) == len(items) >= 2


def test_timeline():
    from wiip.core.demo import at, total_ms
    assert total_ms(1) == 500 + 350 + 1200 + 350
    assert at(1, 0) == (-1, -1, 0.0)
    a, b, p = at(1, 500 + 175)
    assert (a, b) == (-1, 0) and abs(p - 0.5) < 1e-6
    assert at(1, 500 + 350 + 10)[:2] == (0, 0)
    assert at(3, total_ms(3) + 1)[:2] == (-1, -1)          # 周期で巻き戻る
