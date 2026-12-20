"""アクション定義と内蔵アクション表。"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction as F
from typing import Any, Mapping


class Kind(Enum):
    GRID = "grid"
    MAXIMIZE = "maximize"
    ALMOST_MAXIMIZE = "almost_maximize"
    CENTER = "center"
    INITIAL_FRAME = "initial_frame"
    UNDO = "undo"
    MINIMIZE = "minimize"
    CLOSE = "close"
    MINIMIZE_OTHERS = "minimize_others"
    SCREEN_NEXT = "screen_next"
    SCREEN_PREV = "screen_prev"
    SCREEN_DIR = "screen_dir"
    RESIZE = "resize"          # params: dx/dy 符号（全辺: grow=+1/-1）
    EDGE = "edge"              # params: edge, sign
    MOVE = "move"              # params: dir
    FOCUS_DIR = "focus_dir"
    STASH = "stash"
    UNSTASH = "unstash"
    UNSTASH_ALL = "unstash_all"
    CUSTOM = "custom"
    CYCLE = "cycle"


@dataclass(frozen=True)
class Action:
    id: str
    kind: Kind
    group: str
    params: Mapping[str, Any] = field(default_factory=dict)
    feature: str | None = None
    repeatable: bool = False
    url_allowed: bool = True

    @property
    def label_key(self) -> str:
        return "action." + self.id.replace(":", ".")


def _grid(id_: str, group: str, x, y, w, h) -> Action:
    return Action(id_, Kind.GRID, group, {"rect": (F(x), F(y), F(w), F(h))})


def _build() -> dict[str, Action]:
    a: list[Action] = [
        Action("maximize", Kind.MAXIMIZE, "general"),
        Action("almost_maximize", Kind.ALMOST_MAXIMIZE, "general"),
        _grid("fill", "general", 0, 0, 1, 1),
        Action("center", Kind.CENTER, "general"),
        Action("initial_frame", Kind.INITIAL_FRAME, "general"),
        Action("undo", Kind.UNDO, "general"),
        Action("minimize", Kind.MINIMIZE, "general"),
        Action("close", Kind.CLOSE, "general", url_allowed=False),
        Action("minimize_others", Kind.MINIMIZE_OTHERS, "general", url_allowed=False),
        _grid("left_half", "halves", 0, 0, F(1, 2), 1),
        _grid("right_half", "halves", F(1, 2), 0, F(1, 2), 1),
        _grid("top_half", "halves", 0, 0, 1, F(1, 2)),
        _grid("bottom_half", "halves", 0, F(1, 2), 1, F(1, 2)),
        _grid("center_half", "halves", F(1, 4), 0, F(1, 2), 1),
        _grid("top_left_quarter", "quarters", 0, 0, F(1, 2), F(1, 2)),
        _grid("top_right_quarter", "quarters", F(1, 2), 0, F(1, 2), F(1, 2)),
        _grid("bottom_left_quarter", "quarters", 0, F(1, 2), F(1, 2), F(1, 2)),
        _grid("bottom_right_quarter", "quarters", F(1, 2), F(1, 2), F(1, 2), F(1, 2)),
        _grid("left_third", "thirds", 0, 0, F(1, 3), 1),
        _grid("center_third", "thirds", F(1, 3), 0, F(1, 3), 1),
        _grid("right_third", "thirds", F(2, 3), 0, F(1, 3), 1),
        _grid("left_two_thirds", "thirds", 0, 0, F(2, 3), 1),
        _grid("right_two_thirds", "thirds", F(1, 3), 0, F(2, 3), 1),
        _grid("top_third", "thirds", 0, 0, 1, F(1, 3)),
        _grid("middle_third", "thirds", 0, F(1, 3), 1, F(1, 3)),
        _grid("bottom_third", "thirds", 0, F(2, 3), 1, F(1, 3)),
        _grid("top_two_thirds", "thirds", 0, 0, 1, F(2, 3)),
        _grid("bottom_two_thirds", "thirds", 0, F(1, 3), 1, F(2, 3)),
        _grid("first_fourth", "fourths", 0, 0, F(1, 4), 1),
        _grid("second_fourth", "fourths", F(1, 4), 0, F(1, 4), 1),
        _grid("third_fourth", "fourths", F(2, 4), 0, F(1, 4), 1),
        _grid("fourth_fourth", "fourths", F(3, 4), 0, F(1, 4), 1),
        _grid("left_three_fourths", "fourths", 0, 0, F(3, 4), 1),
        _grid("right_three_fourths", "fourths", F(1, 4), 0, F(3, 4), 1),
        Action("next_screen", Kind.SCREEN_NEXT, "screens"),
        Action("prev_screen", Kind.SCREEN_PREV, "screens"),
    ]
    for d in ("left", "right", "up", "down"):
        a.append(Action(f"screen_{d}", Kind.SCREEN_DIR, "screens", {"dir": d}))
        a.append(Action(f"move_{d}", Kind.MOVE, "window_ops", {"dir": d}, "window_ops", True))
        a.append(Action(f"focus_{d}", Kind.FOCUS_DIR, "focus", {"dir": d}, "window_ops"))
    a.append(Action("larger", Kind.RESIZE, "window_ops", {"sign": 1}, "window_ops", True))
    a.append(Action("smaller", Kind.RESIZE, "window_ops", {"sign": -1}, "window_ops", True))
    for e in ("left", "right", "top", "bottom"):
        a.append(Action(f"grow_{e}", Kind.EDGE, "window_ops", {"edge": e, "sign": 1}, "window_ops", True))
        a.append(Action(f"shrink_{e}", Kind.EDGE, "window_ops", {"edge": e, "sign": -1}, "window_ops", True))
    a += [
        Action("stash", Kind.STASH, "stash", {"edge": None}, "stash"),
        Action("stash_left", Kind.STASH, "stash", {"edge": "left"}, "stash"),
        Action("stash_right", Kind.STASH, "stash", {"edge": "right"}, "stash"),
        Action("unstash", Kind.UNSTASH, "stash", {}, "stash"),
        Action("unstash_all", Kind.UNSTASH_ALL, "stash", {}, "stash"),
    ]
    return {x.id: x for x in a}


BUILTIN: dict[str, Action] = _build()

# アクション ID が内蔵に無い場合の扱いは ActionRegistry が決める。


class ActionRegistry:
    """内蔵 + カスタム + サイクルのアクション表。設定変更のたびに作り直す。"""

    def __init__(self, custom: list[dict] | None = None, cycles: list[dict] | None = None) -> None:
        self._map: dict[str, Action] = dict(BUILTIN)
        self.cycles: dict[str, list[str]] = {}
        for c in custom or []:
            try:
                u = c["unit"]
                rect = tuple(float(v) for v in c["rect"])
                self._map[f"custom:{c['id']}"] = Action(
                    f"custom:{c['id']}", Kind.CUSTOM, "custom",
                    {"unit": u, "rect": rect, "anchor": c.get("anchor", "top_left")})
            except (KeyError, ValueError, TypeError):
                continue
        for c in cycles or []:
            items = [i for i in c.get("items", []) if i in self._map and not i.startswith("cycle:")]
            if items:
                self.cycles[c["id"]] = items
                self._map[f"cycle:{c['id']}"] = Action(f"cycle:{c['id']}", Kind.CYCLE, "cycle",
                                                       {"cycle": c["id"]}, "cycle")

    def get(self, action_id: str | None) -> Action | None:
        return self._map.get(action_id) if action_id else None

    def all(self) -> list[Action]:
        return list(self._map.values())
