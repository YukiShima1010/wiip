"""画面スナップショット → numpy ぼかし → 彩度。磨りガラスの背景を作る。"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPixmap

DOWNSCALE = 4


def _box(a: np.ndarray, r: int, axis: int) -> np.ndarray:
    if r < 1:
        return a
    first = np.take(a, [0], axis=axis)
    last = np.take(a, [a.shape[axis] - 1], axis=axis)
    p = np.concatenate([np.repeat(first, r + 1, axis=axis), a, np.repeat(last, r, axis=axis)], axis=axis)
    c = np.cumsum(p, axis=axis, dtype=np.float32)
    n = a.shape[axis]
    sl_hi = [slice(None)] * a.ndim
    sl_lo = [slice(None)] * a.ndim
    sl_hi[axis] = slice(2 * r + 1, 2 * r + 1 + n)
    sl_lo[axis] = slice(0, n)
    return ((c[tuple(sl_hi)] - c[tuple(sl_lo)]) / (2 * r + 1)).astype(np.float32)


def blur_array(a: np.ndarray, radius: float, passes: int = 3) -> np.ndarray:
    """箱型ぼかしを複数回重ねてガウスに近似。a は (H, W[, C])。"""
    r = int(round(radius))
    a = a.astype(np.float32)
    if r < 1:
        return a
    # 3 回の箱型ぼかしで標準偏差が目標値になるよう各回の半径を縮める
    rr = max(1, int(round(r / np.sqrt(passes) * 1.0)))
    for _ in range(passes):
        a = _box(a, rr, 0)
        a = _box(a, rr, 1)
    return a


def saturate(a: np.ndarray, s: float) -> np.ndarray:
    if abs(s - 1.0) < 1e-3:
        return a
    lum = (a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722)[..., None]
    return np.clip(lum + (a - lum) * s, 0, 255)


def image_to_array(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format_RGB32)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    buf = np.frombuffer(img.constBits(), dtype=np.uint8, count=bpl * h).reshape(h, bpl // 4, 4)
    return buf[:, :w, :3][..., ::-1].astype(np.float32)   # BGRA → RGB


def array_to_image(a: np.ndarray) -> QImage:
    h, w, _ = a.shape
    rgba = np.empty((h, w, 4), np.uint8)
    rgba[..., :3] = np.clip(a, 0, 255).astype(np.uint8)
    rgba[..., 3] = 255
    return QImage(rgba.data, w, h, w * 4, QImage.Format_RGBA8888).copy()


def make_blurred(source: QImage, blur_radius_px: float, saturation: float) -> QImage:
    """source（デバイス px）を縮小してぼかした画像。blur_radius_px はデバイス px。"""
    ds = 8 if blur_radius_px >= 14 else 4
    half = source.scaled(max(1, source.width() // 2), max(1, source.height() // 2),
                         Qt.IgnoreAspectRatio, Qt.FastTransformation)
    small = half.scaled(max(1, source.width() // ds), max(1, source.height() // ds),
                        Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    a = blur_array(image_to_array(small), blur_radius_px / ds)
    return array_to_image(saturate(a, saturation))


class GlassSnapshot:
    """ぼかし済み背景。logical は画面全体の論理座標矩形。"""

    def __init__(self) -> None:
        self.logical = QRect()
        self.pixmap: QPixmap | None = None
        self._source: QImage | None = None
        self._dpr = 1.0
        self._key = None

    def set_source(self, img: QImage, logical: QRect, dpr: float) -> None:
        self._source, self.logical, self._dpr, self._key, self.pixmap = img, logical, dpr, None, None

    def capture(self, qscreen) -> None:
        pm = qscreen.grabWindow(0)
        self.set_source(pm.toImage(), qscreen.geometry(), qscreen.devicePixelRatio())

    def update_blur(self, blur_radius: float, saturation: float) -> None:
        """ぼかし半径（論理 px）と彩度から背景を（必要なら）再計算。"""
        if self._source is None:
            return
        key = (round(blur_radius, 1), round(saturation, 2))
        if key == self._key:
            return
        self._key = key
        if blur_radius <= 0 and abs(saturation - 1) < 1e-3:
            self.pixmap = QPixmap.fromImage(self._source)
        else:
            self.pixmap = QPixmap.fromImage(make_blurred(self._source, blur_radius * self._dpr, saturation))

    def valid(self) -> bool:
        return self.pixmap is not None
