"""方向フォーカス: 隣接ウィンドウの選択。"""
from __future__ import annotations

from .geometry import Rect


def pick(current: Rect, candidates: list[tuple[int, Rect]], d: str) -> int | None:
    cx, cy = current.center
    best, best_score = None, None
    for hwnd, r in candidates:
        mx, my = r.center
        dx, dy = mx - cx, my - cy
        main, cross = {"left": (-dx, abs(dy)), "right": (dx, abs(dy)),
                       "up": (-dy, abs(dx)), "down": (dy, abs(dx))}[d]
        if main <= 0:
            continue
        score = main + 2 * cross
        if best_score is None or score < best_score:
            best, best_score = hwnd, score
    return best
