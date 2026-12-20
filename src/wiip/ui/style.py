"""テーマ → 設定画面の配色・QSS。部品は colors() を読んで自前描画する。"""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont

from ..core import color as colorlib

# 欧文は Segoe UI。漢字・かな・ハングルは言語ごとに正しい字形のフォントを先頭に置く
# （日本語フォントが先だと簡体字が日本の字形で出るため）。どれも Windows 11 に標準で入っている。
_LATIN = ["Segoe UI Variable Text", "Segoe UI"]
_CJK_BY_LANG = {"ja": ["Yu Gothic UI", "Meiryo UI"], "zh-CN": ["Microsoft YaHei UI"], "ko": ["Malgun Gothic"]}
_FALLBACK = ["Yu Gothic UI", "Meiryo UI", "Microsoft YaHei UI", "Malgun Gothic", "Nirmala UI", "Segoe UI Emoji",
             "Segoe UI Symbol"]
_lang = "en"


def set_language(code: str) -> None:
    global _lang
    _lang = code


def font_families(lang: str | None = None) -> list[str]:
    out: list[str] = []
    for f in _LATIN + _CJK_BY_LANG.get(lang or _lang, []) + _FALLBACK:
        if f not in out:
            out.append(f)
    return out


def font_stack(lang: str | None = None) -> str:
    return ", ".join(f'"{f}"' for f in font_families(lang)) + ", sans-serif"


def ui_font(px: int = 13, weight: QFont.Weight | None = None) -> QFont:
    """自前描画（QPainter）用のフォント。QSS と同じ並びにする。"""
    fams = font_families()
    f = QFont(fams[0])
    f.setFamilies(fams)
    f.setPixelSize(px)
    if weight is not None:
        f.setWeight(weight)
    return f


FONT_STACK = font_stack("ja")      # 互換用（旧コードの参照先）
ICON_FONT = "Segoe Fluent Icons"
ICON_FONT_FALLBACK = "Segoe MDL2 Assets"

_colors: dict[str, str] = {}
_dark = True


def rgba(hex_: str, alpha: float) -> str:
    c = QColor(hex_)
    return f"rgba({c.red()},{c.green()},{c.blue()},{max(0.0, min(1.0, alpha)):.3f})"


def parse_color(s: str) -> QColor:
    """"#RRGGBB" と "rgba(r,g,b,a)" のどちらも QColor にする（colors() の値は後者のことがある）。"""
    s = s.strip()
    if s.startswith("rgba("):
        r, g, b, a = (float(x) for x in s[5:-1].split(","))
        c = QColor(int(r), int(g), int(b))
        c.setAlphaF(max(0.0, min(1.0, a)))
        return c
    return QColor(s)


def qc(hex_: str, alpha: float | None = None) -> QColor:
    c = QColor(hex_)
    if alpha is not None:
        c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def mix(a: str, b: str, t: float) -> str:
    """a と b を t:(1-t) で混ぜた不透明色の #RRGGBB。"""
    ca, cb = QColor(a), QColor(b)
    f = lambda x, y: round(x * (1 - t) + y * t)  # noqa: E731
    return "#%02X%02X%02X" % (f(ca.red(), cb.red()), f(ca.green(), cb.green()), f(ca.blue(), cb.blue()))


def window_alpha(theme_alpha: float, t: float) -> float:
    """透過度 t（0 不透明〜0.95）から窓の色かぶせの不透明度を求める。0.5 でテーマ値そのまま。"""
    t = max(0.0, min(0.95, t))
    if t <= 0.5:
        return 1.0 + (theme_alpha - 1.0) * (t / 0.5)
    return theme_alpha + (0.03 - theme_alpha) * ((t - 0.5) / 0.45)


def colors() -> dict[str, str]:
    return _colors


def is_dark() -> bool:
    return _dark


def window_backdrop(theme) -> str:
    """窓の実効背景の見積り（不透明色）。Acrylic の下地は壁紙で変わるので、中庸な色にテーマの色かぶせを重ねる。"""
    u = theme["ui"]
    dark = theme["appearance"] == "dark"
    return colorlib.blend(u["window_tint"], "#2B2B30" if dark else "#E6E6EA", u["window_tint_alpha"])


def colors_for(theme) -> dict[str, str]:
    """テーマの ui セクションから派生色を作る（グローバル状態に触れない純粋関数。プレビューの描画にも使う）。"""
    u = theme["ui"]
    dark = theme["appearance"] == "dark"
    base = u["window_tint"]
    bg = window_backdrop(theme)
    text = colorlib.ensure_contrast(u["text"], bg, 4.5)
    text2 = colorlib.ensure_contrast(u["text_secondary"], bg, 3.5)
    return {
        "accent": u["accent"], "text": text, "text2": text2,
        "fill": rgba(u["control_fill"], u["control_fill_alpha"]),
        "fill_hover": rgba(u["control_fill"], min(1.0, u["control_fill_alpha"] * 1.9)),
        "fill_press": rgba(u["control_fill"], min(1.0, u["control_fill_alpha"] * 2.6)),
        "sep": rgba(u["separator"], u["separator_alpha"]),
        "sep_strong": rgba(u["separator"], min(1.0, u["separator_alpha"] * 2.2)),
        "tint": base, "tint_alpha": str(u["window_tint_alpha"]),
        # ポップアップ・ダイアログは不透明にする（半透明だと読めない）
        "popup": mix(base, "#FFFFFF" if dark else "#000000", 0.07 if dark else 0.02),
        "popup_sel": rgba(u["accent"], 0.35),
        "warn": "#FFB454" if dark else "#9A6200",
        "danger": "#FF7A7A" if dark else "#B3261E",
        "on_accent": "#FFFFFF" if QColor(u["accent"]).lightnessF() < 0.72 else "#101010",
    }


def set_theme(theme) -> None:
    """アプリの現在のテーマを設定する（QSS・部品の色はこれを読む）。"""
    global _dark
    _dark = theme["appearance"] == "dark"
    _colors.clear()
    _colors.update(colors_for(theme))


def build_qss() -> str:
    c = _colors
    return f"""
* {{ font-family: {font_stack()}; font-size: 13px; color: {c['text']}; }}
QWidget#settings_root, QWidget#page_body, QScrollArea, QStackedWidget {{ background: transparent; border: none; }}
QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-size: 22px; font-weight: 600; }}
QLabel[role="section"] {{ font-size: 13px; font-weight: 600; color: {c['text2']}; letter-spacing: 1px; }}
QLabel[role="card_title"] {{ font-size: 15px; font-weight: 600; }}
QLabel#nav_icon {{ font-family: "{ICON_FONT}", "{ICON_FONT_FALLBACK}"; font-size: 16px; }}
QLabel[role="muted"] {{ font-size: 13px; color: {c['text2']}; }}
QLabel[off="true"] {{ color: {c['text2']}; }}
QLabel[role="warn"] {{ font-size: 13px; color: {c['warn']}; }}
QFrame#card {{ background: {c['fill']}; border: 1px solid {c['sep']}; border-radius: 10px; }}
QFrame#tile {{ background: {c['fill']}; border: 1px solid {c['sep']}; border-radius: 14px; }}
QFrame#tile:hover {{ background: {c['fill_hover']}; border: 1px solid {c['sep_strong']}; }}
QFrame#tile:focus {{ border: 2px solid {c['accent']}; }}
QDialog#feature_dialog {{ background: {c['popup']}; }}
QFrame#card_sep {{ background: {c['sep']}; border: none; max-height: 1px; min-height: 1px; }}
QFrame#sidebar {{ background: {c['fill']}; border-right: 1px solid {c['sep']}; }}
QPushButton, QToolButton {{
    background: {c['fill']}; border: 1px solid {c['sep_strong']}; border-radius: 6px; padding: 5px 14px; }}
QPushButton:hover, QToolButton:hover {{ background: {c['fill_hover']}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {c['fill_press']}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {c['text2']}; background: transparent; }}
QPushButton[role="accent"] {{ background: {c['accent']}; border: 1px solid transparent; color: {c['on_accent']}; }}
QPushButton[role="accent"]:hover {{ background: {mix(c['accent'], '#FFFFFF', 0.15)}; }}
QPushButton[role="accent"]:disabled {{ background: {c['fill']}; color: {c['text2']}; }}
QPushButton[role="danger"] {{ color: {c['danger']}; }}
QPushButton[role="nav"] {{ background: transparent; border: none; text-align: left; padding: 8px 12px; border-radius: 8px; }}
QPushButton[role="nav"]:hover {{ background: {c['fill_hover']}; }}
QPushButton[role="nav"]:checked {{ background: {c['fill_press']}; font-weight: 600; }}
QToolButton[role="chevron"] {{ background: transparent; border: none; padding: 2px 6px; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
    background: {c['fill']}; border: 1px solid {c['sep_strong']}; border-radius: 6px; padding: 4px 8px;
    selection-background-color: {c['accent']}; selection-color: {c['on_accent']}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {c['accent']}; }}
QComboBox {{ background: {c['fill']}; border: 1px solid {c['sep_strong']}; border-radius: 6px; padding: 4px 28px 4px 10px;
    min-height: 20px; }}
QComboBox:hover {{ background: {c['fill_hover']}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ width: 0; height: 0; }}
QComboBox QAbstractItemView, QMenu, QListView {{
    background: {c['popup']}; border: 1px solid {c['sep_strong']}; border-radius: 6px; padding: 4px; outline: 0;
    selection-background-color: {c['popup_sel']}; selection-color: {c['text']}; }}
QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {c['popup_sel']}; }}
QMenu::separator {{ height: 1px; background: {c['sep']}; margin: 4px 6px; }}
QListWidget {{ background: {c['fill']}; border: 1px solid {c['sep']}; border-radius: 8px; padding: 4px; outline: 0; }}
QListWidget::item {{ padding: 5px 8px; border-radius: 4px; }}
QListWidget::item:selected {{ background: {c['popup_sel']}; color: {c['text']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['sep_strong']}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['text2']}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; height: 0; width: 0; }}
QScrollBar:horizontal {{ height: 0; }}
QSlider::groove:horizontal {{ height: 4px; background: {c['sep_strong']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #FFFFFF; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px;
    border: 1px solid rgba(0,0,0,0.25); }}
QSlider::handle:horizontal:disabled {{ background: {c['text2']}; }}
QToolTip {{ background: {c['popup']}; color: {c['text']}; border: 1px solid {c['sep_strong']}; padding: 4px 8px; }}
QDialog, QMessageBox, QColorDialog, QFileDialog {{ background: {c['popup']}; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border-radius: 9px; border: 1px solid {c['text2']}; background: transparent; }}
QRadioButton::indicator:checked {{ border: 5px solid {c['accent']}; background: #FFFFFF; width: 8px; height: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {c['text2']}; background: transparent; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border: 1px solid {c['accent']}; }}
"""
