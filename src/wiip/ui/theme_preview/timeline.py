"""アニメーション付きテーマプレビューの時間割（純粋関数。Qt を使わない）。

1 周 6.5 秒: カーソルが出る → ラジアルが開く → 方向を 4 回変える → 離して窓が動く → トースト → 元に戻す。
座標は場面の論理 px（SCENE_W × SCENE_H）。矩形は (x, y, w, h)。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ...core.direction import Direction, classify

SCENE_W, SCENE_H = 640, 400
PERIOD = 6.5
T_CURSOR, T_RADIAL, T_RELEASE, T_TOAST, T_RESET = 0.0, 0.3, 4.0, 4.3, 5.5
T_CURSOR_HIDE = 5.9
STEPS = ((0.8, Direction.RIGHT), (1.6, Direction.TOP_RIGHT), (2.4, Direction.TOP), (3.2, Direction.LEFT))
CURSOR_REACH = 36.0         # 方向を選んだときのカーソルの移動量
CURSOR_LEAD = 0.25          # 選択の直前に動かす時間
FINAL_DIRECTION = Direction.LEFT     # 離したときに確定する方向（STEPS の最後）

Rect4 = tuple[float, float, float, float]
WORK: Rect4 = (8.0, 8.0, SCENE_W - 16.0, SCENE_H - 16.0)
WINDOW_A: Rect4 = (150.0, 90.0, 340.0, 220.0)       # 中心が場面の中心（ラジアルの中心）
CENTER = (SCENE_W / 2, SCENE_H / 2)

# 方向 → 配置アクション（ラジアルの既定の割り当てと同じ）
DIR_ACTION = {Direction.RIGHT: "right_half", Direction.TOP_RIGHT: "top_right_quarter", Direction.TOP: "top_half",
              Direction.LEFT: "left_half", Direction.TOP_LEFT: "top_left_quarter", Direction.BOTTOM: "bottom_half",
              Direction.BOTTOM_LEFT: "bottom_left_quarter", Direction.BOTTOM_RIGHT: "bottom_right_quarter"}


def target_rect(d: Direction | None) -> Rect4 | None:
    """方向に対応する配置先（作業領域の半分・4 分の 1）。None なら枠なし。"""
    if d is None:
        return None
    x, y, w, h = WORK
    gap = 8.0
    hw, hh = (w - gap) / 2, (h - gap) / 2
    rects = {
        Direction.LEFT: (x, y, hw, h), Direction.RIGHT: (x + hw + gap, y, hw, h),
        Direction.TOP: (x, y, w, hh), Direction.BOTTOM: (x, y + hh + gap, w, hh),
        Direction.TOP_LEFT: (x, y, hw, hh), Direction.TOP_RIGHT: (x + hw + gap, y, hw, hh),
        Direction.BOTTOM_LEFT: (x, y + hh + gap, hw, hh), Direction.BOTTOM_RIGHT: (x + hw + gap, y + hh + gap, hw, hh),
    }
    return rects[d]


def ease(name: str, x: float) -> float:
    """テーマの motion.easing と同じ名前のイージング（0..1 → 0..1。out-back は 1 を少し超える）。"""
    x = max(0.0, min(1.0, x))
    if name == "linear":
        return x
    if name == "out-quint":
        return 1 - (1 - x) ** 5
    if name == "out-back":
        c1 = 1.70158
        c3 = c1 + 1
        return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
    return 1 - (1 - x) ** 3          # out-cubic（既定）


def _lerp_rect(a: Rect4, b: Rect4, k: float) -> Rect4:
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(4))     # type: ignore[return-value]


def _offset(d: Direction | None) -> tuple[float, float]:
    if d is None:
        return 0.0, 0.0
    a = math.radians(d.value)
    return CURSOR_REACH * math.cos(a), -CURSOR_REACH * math.sin(a)


@dataclass(frozen=True)
class SceneState:
    t: float
    cursor: tuple[float, float]
    cursor_visible: bool
    radial_visible: bool
    active: Direction | None
    preview: Rect4 | None
    window_a: Rect4
    toast: bool
    toast_action: str | None = None


def active_at(t: float) -> Direction | None:
    """ラジアルが出ている間の選択方向（まだ選んでいなければ None）。"""
    cur = None
    for ts, d in STEPS:
        if t >= ts:
            cur = d
    return cur


def cursor_at(t: float) -> tuple[float, float]:
    """カーソル位置。方向を選ぶ直前に、その方向へ滑らかに動く。"""
    off, prev = (0.0, 0.0), None
    for ts, d in STEPS:
        if t < ts - CURSOR_LEAD:
            break
        k = min(1.0, (t - (ts - CURSOR_LEAD)) / CURSOR_LEAD)
        k = 1 - (1 - k) ** 2
        a, b = _offset(prev), _offset(d)
        off = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        prev = d
    return CENTER[0] + off[0], CENTER[1] + off[1]


def state(t: float, motion_ms: float = 180.0, easing: str = "out-cubic", speed: float = 1.0) -> SceneState:
    """時刻 t（秒。PERIOD で繰り返す）の場面の状態。窓 A の動きだけは、テーマの motion の長さ・イージングで補間する。"""
    t = t % PERIOD
    radial = T_RADIAL <= t < T_RELEASE
    active = active_at(t) if radial else None
    preview = target_rect(active) if radial else None
    final = target_rect(FINAL_DIRECTION)
    dur = max(0.0, motion_ms / 1000.0 / max(0.1, speed))
    if t < T_RELEASE:
        win = WINDOW_A
    elif t < T_RESET:
        k = 1.0 if dur <= 0 else ease(easing, (t - T_RELEASE) / dur)
        win = _lerp_rect(WINDOW_A, final, k)
    else:
        k = 1.0 if dur <= 0 else ease(easing, (t - T_RESET) / dur)
        win = _lerp_rect(final, WINDOW_A, k)
    toast = T_TOAST <= t < T_RESET
    return SceneState(t=t, cursor=cursor_at(t), cursor_visible=t < T_CURSOR_HIDE, radial_visible=radial, active=active,
                      preview=preview, window_a=win, toast=toast,
                      toast_action=DIR_ACTION[FINAL_DIRECTION] if toast else None)


def manual_state(dx: float, dy: float, dead_zone: float = 14.0) -> SceneState:
    """マウスが場面の上にあるとき: 中心からの移動量で方向を選ぶ（自動再生は止める）。"""
    d = classify(dx, dy, dead_zone, 8)
    return SceneState(t=-1.0, cursor=(CENTER[0] + dx, CENTER[1] + dy), cursor_visible=False, radial_visible=True,
                      active=d, preview=target_rect(d), window_a=WINDOW_A, toast=False)


def toggle_at(t: float) -> float:
    """設定画面の見本のトグル位置（0..1）。1 周に 1 回 ON、もう 1 回 OFF へ動く。"""
    t = t % PERIOD

    def smooth(x: float) -> float:
        x = max(0.0, min(1.0, x))
        return x * x * (3 - 2 * x)
    return smooth((t - 1.0) / 0.3) - smooth((t - 4.5) / 0.3)
