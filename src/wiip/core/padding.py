"""余白の適用と分数矩形の整数化。"""
from __future__ import annotations

from fractions import Fraction

from .geometry import Rect


def grid_rect(work: Rect, frac: tuple, outer: int = 0, inner: int = 0) -> Rect:
    """作業領域 work に分数矩形 (x,y,w,h) を当てはめる。端数は右/下で吸収し隙間を作らない。

    outer: 画面端に接する辺の余白(px)、inner: 隣接ウィンドウとの間隔(px、各辺はその半分)。
    """
    fx, fy, fw, fh = (Fraction(v).limit_denominator(100000) for v in frac)
    x0 = (fx * work.w).__floor__()
    x1 = ((fx + fw) * work.w).__floor__()
    y0 = (fy * work.h).__floor__()
    y1 = ((fy + fh) * work.h).__floor__()
    half = inner // 2
    l = outer if fx == 0 else half
    t = outer if fy == 0 else half
    r = outer if fx + fw == 1 else inner - half
    b = outer if fy + fh == 1 else inner - half
    return Rect(work.x + x0 + l, work.y + y0 + t, max(1, x1 - x0 - l - r), max(1, y1 - y0 - t - b))
