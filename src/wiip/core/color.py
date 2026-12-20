"""色の計算（純粋ロジック。Qt 不使用）: 相対輝度・コントラスト比・文字色の補正。"""
from __future__ import annotations


def parse_hex(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def to_hex(rgb: tuple[float, float, float]) -> str:
    r, g, b = (max(0, min(255, round(v))) for v in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def luminance(h: str) -> float:
    """WCAG の相対輝度（0〜1）。"""
    def lin(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in parse_hex(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def blend(fg: str, bg: str, alpha: float) -> str:
    """fg を alpha で bg に重ねた不透明色。"""
    a = max(0.0, min(1.0, alpha))
    f, b = parse_hex(fg), parse_hex(bg)
    return to_hex(tuple(f[i] * a + b[i] * (1 - a) for i in range(3)))


def ensure_contrast(fg: str, bg: str, minimum: float) -> str:
    """fg が bg に対して minimum 以上のコントラストになるよう、白/黒方向へ寄せた色を返す。
    すでに足りていれば fg そのまま。黒と白のどちらへ寄せても足りないなら、よい方の端を返す。"""
    if contrast_ratio(fg, bg) >= minimum:
        return fg.upper() if fg.startswith("#") else fg
    # 背景が明るければ黒へ、暗ければ白へ寄せる（元の色相をなるべく残す）
    target = "#000000" if luminance(bg) > 0.4 else "#FFFFFF"
    lo, hi = 0.0, 1.0
    best = blend(target, fg, 1.0)
    for _ in range(14):
        mid = (lo + hi) / 2
        cand = blend(target, fg, mid)
        if contrast_ratio(cand, bg) >= minimum:
            best, hi = cand, mid
        else:
            lo = mid
    return best if contrast_ratio(best, bg) >= minimum else blend(target, fg, 1.0)
