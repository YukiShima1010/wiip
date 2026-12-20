"""動きのデモ用の終点計算（純粋ロジック）。resolve() を仮想の 1 画面で呼び、各アクションが窓をどこへ動かすかを出す。"""
from __future__ import annotations

from .actions import Action, Kind
from .geometry import MonitorInfo, Rect
from .resolve import Context, resolve

SCREEN = Rect(0, 0, 1600, 1000)
DRAWABLE = {Kind.GRID, Kind.MAXIMIZE, Kind.ALMOST_MAXIMIZE, Kind.CENTER, Kind.CUSTOM, Kind.CYCLE,
            Kind.MOVE, Kind.RESIZE, Kind.EDGE}


def default_start(screen: Rect = SCREEN) -> Rect:
    """始点: 画面中央の 40%。"""
    w, h = round(screen.w * 0.4), round(screen.h * 0.4)
    return Rect(screen.x + (screen.w - w) // 2, screen.y + (screen.h - h) // 2, w, h)


def is_drawable(action: Action | None) -> bool:
    return action is not None and action.kind in DRAWABLE


def demo_frames(action_id: str, registry, cycle_items: dict[str, list[str]] | None = None, *,
                outer_padding: int = 0, inner_padding: int = 0, almost_ratio: float = 0.9,
                move_step: int = 40, resize_step: int = 40,
                screen: Rect = SCREEN, start: Rect | None = None) -> list[Rect] | None:
    """終点の矩形のリスト（サイクルは項目ごとに 1 つ、他は 1 つ）。描けない種類は None。"""
    action = registry.get(action_id)
    if not is_drawable(action):
        return None
    start = start or default_start(screen)
    mon = MonitorInfo(0, screen, screen, 1.0, True)
    items = dict(cycle_items if cycle_items is not None else getattr(registry, "cycles", {}))

    def ctx(idx: int | None = None) -> Context:
        return Context(hwnd=0, frame=start, monitor=mon, monitors=(mon,), outer_padding=outer_padding,
                       inner_padding=inner_padding, almost_ratio=almost_ratio, move_step=move_step,
                       resize_step=resize_step, cycle_items=items, cycle_index=idx)

    if action.kind is Kind.CYCLE:
        n = len(items.get(action.params["cycle"], []))
        plans = [resolve(action, ctx(i), registry.get) for i in range(n)]
    else:
        plans = [resolve(action, ctx(), registry.get)]
    out = [p.rect or screen for p in plans if p.op in ("place", "maximize")]
    return out or None


HOLD_START, MOVE_MS, HOLD_MID, HOLD_END = 500, 350, 700, 1200


def timeline(n: int) -> list[tuple[int, int, int]]:
    """（ms の長さ, 始点の番号, 終点の番号）の並び。番号 -1 = 始点の位置、0.. = 終点 n 個。
    始点で止まる → 各終点へ順に移動して止まる → 始点へ戻る。"""
    segs = [(HOLD_START, -1, -1)]
    for i in range(n):
        segs.append((MOVE_MS, i - 1, i))
        segs.append((HOLD_END if i == n - 1 else HOLD_MID, i, i))
    segs.append((MOVE_MS, n - 1, -1))
    return segs


def total_ms(n: int) -> int:
    return sum(s[0] for s in timeline(n))


def at(n: int, t_ms: float) -> tuple[int, int, float]:
    """時刻 t（周期で巻き戻す）の（始点の番号, 終点の番号, 進み 0..1）。"""
    t = t_ms % total_ms(n)
    for dur, a, b in timeline(n):
        if t < dur:
            return a, b, (t / dur if a != b else 0.0)
        t -= dur
    return -1, -1, 0.0
