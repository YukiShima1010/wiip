"""ハローの各ステップ（ようこそ・テーマ・ショートカット・体験・完了）。作り直しに耐えるよう、状態は設定とコーディネータに置く。"""
from __future__ import annotations

import os

import shiboken6
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from ...core.shortcuts import active_rows, common_rows, valid_trigger
from ...i18n.labels import action_label
from .. import style
from ..settings.widgets.basics import Chip, PlainLabel, ToggleSwitch
from ..settings.widgets.binder import Binder
from ..settings.pages.shortcuts import DEFAULT_TRIGGER
from ..settings.widgets.keycap import KeyCaps
from ..settings.widgets.keys import KeyCapture, key_label, keys_text
from ..settings.widgets.motion_demo import MotionDemo
from ..settings.widgets.theme_preview import thumbnail
from ..theme_preview.scene import AnimatedThemePreview
from ..tray import app_icon


class Step(QWidget):
    """ステップ共通: 縦レイアウト + 見出し。on_enter/on_leave で表示・非表示の処理をする。"""

    def __init__(self, app, hello, heading: str) -> None:
        super().__init__()
        self.app, self.hello, self.t = app, hello, app.i18n.t
        self.binder = Binder(app.config, self)
        self.col = QVBoxLayout(self)
        self.col.setContentsMargins(0, 0, 0, 0)
        self.col.setSpacing(10)
        self.col.addWidget(PlainLabel(heading, "title"))

    def on_enter(self, rebuilt: bool = False) -> None:
        pass

    def on_leave(self) -> None:
        pass


# ---- 1. ようこそ ----
class WelcomeStep(Step):
    def __init__(self, app, hello) -> None:
        super().__init__(app, hello, app.i18n.t("hello.welcome.heading"))
        t = self.t
        icon = QLabel()
        icon.setPixmap(app_icon(app.config.get("general.icon_variant")).pixmap(56, 56))
        icon.setFixedSize(56, 56)
        title = self.col.takeAt(0).widget()          # 見出しをアイコンの右へ
        head = QWidget(); hh = QHBoxLayout(head); hh.setContentsMargins(0, 0, 0, 0); hh.setSpacing(14)
        hh.addWidget(icon); hh.addWidget(title, 1)
        self.col.insertWidget(0, head)
        self.col.addWidget(PlainLabel(t("hello.welcome.body"), "muted"))
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 6, 0, 0); h.setSpacing(12)
        h.addWidget(PlainLabel(t("hello.welcome.language")))
        choices = [("system", t("language.system"))] + [(x["code"], x["name"]) for x in app.i18n.available()]
        self.lang = self.binder.combo("general.language", choices)
        self.lang.setMinimumWidth(200)
        h.addWidget(self.lang); h.addStretch(1)
        self.col.addWidget(row)
        cfg = app.config
        self.preview = AnimatedThemePreview(app.i18n, show_settings=False)
        self.preview.setMinimumSize(280, 172)
        self.preview.set_theme(app.themes.current)
        self.preview.set_motion(bool(cfg.get("animation.overlay")), float(cfg.get("animation.speed")),
                                "" if cfg.get("animation.overlay") else t("theme_preview.animation_off"))
        self.col.addWidget(self.preview, 1)


# ---- 2. テーマ ----
class ThemeTile(QPushButton):
    def __init__(self, theme, lang: str, selected: bool, on_click) -> None:
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(112, 92)
        c = style.colors()
        border = f"2px solid {c['accent']}" if selected else f"1px solid {c['sep_strong']}"
        self.setStyleSheet(f"QPushButton#tile {{ background: {c['fill']}; border: {border}; border-radius: 10px; padding: 0; }}"
                           f" QPushButton#tile:hover {{ background: {c['fill_hover']}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 4); lay.setSpacing(3)
        pic = QLabel()
        pic.setPixmap(thumbnail(theme, 98, 54))
        pic.setAttribute(Qt.WA_TransparentForMouseEvents)
        name = PlainLabel(theme.display_name(lang))
        name.setAlignment(Qt.AlignCenter)
        name.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(pic, 0, Qt.AlignHCenter); lay.addWidget(name)
        self.clicked.connect(lambda: on_click(theme))


class ThemeStep(Step):
    def __init__(self, app, hello) -> None:
        super().__init__(app, hello, app.i18n.t("hello.theme.heading"))
        t, cfg = self.t, app.config
        self.col.addWidget(PlainLabel(t("hello.theme.body"), "muted"))
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 4, 0, 0); h.setSpacing(18)
        grid = QWidget(); g = QGridLayout(grid); g.setContentsMargins(0, 0, 0, 0); g.setSpacing(10)
        cur = app.themes.current.id
        self.tiles: list[ThemeTile] = []
        builtin = [th for th in app.themes.all() if th.builtin and th.id != "high-contrast"]
        for i, th in enumerate(builtin[:6]):
            tile = ThemeTile(th, app.i18n.code, th.id == cur, self._pick)
            self.tiles.append(tile)
            g.addWidget(tile, i // 3, i % 3)
        h.addWidget(grid, 0, Qt.AlignTop)
        self.preview = AnimatedThemePreview(app.i18n, show_settings=False)
        self.preview.setMinimumSize(250, 156)
        self.preview.set_theme(app.themes.current)
        self.preview.set_motion(bool(cfg.get("animation.overlay")), float(cfg.get("animation.speed")),
                                "" if cfg.get("animation.overlay") else t("theme_preview.animation_off"))
        h.addWidget(self.preview, 1)
        self.col.addWidget(row, 1)
        self.follow = QCheckBox(t("hello.theme.follow_os"))
        self.follow.setChecked(cfg.get("theme.mode") == "system")
        self.follow.toggled.connect(self._follow)
        self.col.addWidget(self.follow)

    def _pick(self, theme) -> None:
        cfg = self.app.config
        cfg.set("theme.mode", "fixed")
        cfg.set("theme.id", theme.id)

    def _follow(self, on: bool) -> None:
        self.app.config.set("theme.mode", "system" if on else "fixed")


# ---- 3. ショートカット ----
class HowToDiagram(QWidget):
    """「トリガーを押したまま → 方向を選ぶ → 離す」の 3 枚の絵。"""

    def __init__(self, texts: list[str], keys: list[str]) -> None:
        super().__init__()
        self.texts, self.keys = texts, keys
        self.setFixedHeight(122)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _e) -> None:      # noqa: N802
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        gap = 12
        w = (self.width() - gap * 2) / 3
        for i in range(3):
            r = QRectF(i * (w + gap), 0, w, 86)
            path = QPainterPath(); path.addRoundedRect(r, 10, 10)
            p.setPen(QPen(QColor(c["text2"]), 1)); p.setBrush(Qt.NoBrush)
            fill = QColor(c["accent"]); fill.setAlphaF(0.08)
            p.fillPath(path, fill); p.drawPath(path)
            [self._keys, self._menu, self._place][i](p, r)
            p.setPen(QColor(c["text"])); p.setFont(style.ui_font(12))
            p.drawText(QRectF(r.left(), r.bottom() + 6, r.width(), 30), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       self.texts[i])
        p.end()

    def _keys(self, p: QPainter, r: QRectF) -> None:
        c = style.colors()
        names = self.keys[:4]
        kw, kh, g = 44.0, 28.0, 6.0
        total = len(names) * kw + (len(names) - 1) * g
        x = r.center().x() - total / 2
        p.setFont(style.ui_font(12, QFont.DemiBold))
        for n in names:
            kr = QRectF(x, r.center().y() - kh / 2, kw, kh)
            path = QPainterPath(); path.addRoundedRect(kr, 6, 6)
            p.fillPath(path, QColor(c["accent"]))
            p.setPen(QColor(c["on_accent"])); p.drawText(kr, Qt.AlignCenter, n)
            x += kw + g

    def _menu(self, p: QPainter, r: QRectF) -> None:
        c = style.colors()
        ctr = r.center()
        R = 34.0
        p.setPen(QPen(QColor(c["text2"]), 1.2)); p.setBrush(Qt.NoBrush)
        p.drawEllipse(ctr, R, R); p.drawEllipse(ctr, 11, 11)
        hl = QColor(c["accent"]); hl.setAlphaF(0.9)
        path = QPainterPath()
        path.moveTo(ctr)
        path.arcTo(QRectF(ctr.x() - R, ctr.y() - R, 2 * R, 2 * R), -22.5, 45)
        path.closeSubpath()
        p.fillPath(path, hl)
        p.setPen(QPen(QColor(c["text"]), 1.6)); p.setBrush(QColor("#FFFFFF"))
        tip = QPointF(ctr.x() + R * 0.5, ctr.y() + 2)
        p.drawPolygon([tip, QPointF(tip.x(), tip.y() + 14), QPointF(tip.x() + 4, tip.y() + 10.5),
                       QPointF(tip.x() + 7, tip.y() + 17), QPointF(tip.x() + 9, tip.y() + 16), QPointF(tip.x() + 6, tip.y() + 9.5),
                       QPointF(tip.x() + 11, tip.y() + 9.5)])

    def _place(self, p: QPainter, r: QRectF) -> None:
        c = style.colors()
        screen = r.adjusted(26, 12, -26, -12)
        p.setPen(QPen(QColor(c["text2"]), 1.2)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(screen, 4, 4)
        half = QRectF(screen.center().x() + 2, screen.top() + 3, screen.width() / 2 - 5, screen.height() - 6)
        fill = QColor(c["accent"]); fill.setAlphaF(0.85)
        path = QPainterPath(); path.addRoundedRect(half, 3, 3)
        p.fillPath(path, fill)


class ShortcutsStep(Step):
    def __init__(self, app, hello) -> None:
        super().__init__(app, hello, app.i18n.t("hello.shortcuts.heading"))
        t, cfg, i18n = self.t, app.config, app.i18n
        # トリガー
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(10)
        h.addWidget(PlainLabel(t("hello.shortcuts.trigger"), "card_title"))
        self.capture = KeyCapture(app.router, i18n, "trigger", keys_text(i18n, cfg.get("trigger.keys")))
        self.capture.setMinimumWidth(230)
        self.capture.committed.connect(self._set_trigger)
        reset = QPushButton(t("common.default"))
        reset.clicked.connect(lambda: cfg.set("trigger.keys", list(DEFAULT_TRIGGER)))
        h.addWidget(self.capture); h.addWidget(reset); h.addStretch(1)
        self.col.addWidget(row)
        self.msg = PlainLabel("", "warn")
        self.msg.setVisible(False)
        self.col.addWidget(self.msg)
        self.col.addWidget(PlainLabel(t("hello.shortcuts.trigger_hint"), "muted"))
        self.binder.on_change("trigger.keys", self._refresh_trigger)
        # 使い方の図
        self.col.addSpacing(4)
        keys = [key_label(i18n, k.replace("LCtrl", "Ctrl")) for k in cfg.get("trigger.keys")]
        self.col.addWidget(HowToDiagram([t("hello.shortcuts.how1"), t("hello.shortcuts.how2"), t("hello.shortcuts.how3")], keys))
        # よく使う割り当て
        head = QWidget(); hh = QHBoxLayout(head); hh.setContentsMargins(0, 0, 0, 0)
        hh.addWidget(PlainLabel(t("hello.shortcuts.common"), "card_title")); hh.addStretch(1)
        self.see_all = QPushButton(t("hello.shortcuts.see_all"))
        self.see_all.clicked.connect(app.show_shortcut_list)
        hh.addWidget(self.see_all)
        self.col.addWidget(head)
        rows = common_rows(active_rows(cfg.data, app.engine.registry))
        self.common = rows
        grid = QWidget(); g = QGridLayout(grid); g.setContentsMargins(0, 0, 0, 0); g.setHorizontalSpacing(16); g.setVerticalSpacing(5)
        if not rows:
            g.addWidget(PlainLabel(t("hello.shortcuts.none"), "muted"), 0, 0)
        for i, r in enumerate(rows):
            cell = QWidget(); ch = QHBoxLayout(cell); ch.setContentsMargins(0, 0, 0, 0); ch.setSpacing(8)
            text = keys_text(i18n, list(r.keys))
            if r.with_trigger:
                text = t("shortcut_list.trigger_prefix") + text
            ch.addWidget(Chip(text)); ch.addWidget(PlainLabel(action_label(i18n, cfg, r.action_id), "muted"), 1)
            g.addWidget(cell, i // 2, i % 2)
        g.setColumnStretch(0, 1); g.setColumnStretch(1, 1)
        self.col.addWidget(grid)
        self.col.addStretch(1)

    def _set_trigger(self, names: list[str]) -> None:
        if not valid_trigger(names):
            self.msg.setText(self.t("shortcuts.trigger_too_short")); self.msg.setVisible(True)
            return
        self.msg.setVisible(False)
        self.app.config.set("trigger.keys", names)

    def _refresh_trigger(self) -> None:
        self.capture.set_idle_text(keys_text(self.app.i18n, self.app.config.get("trigger.keys")))

    def on_leave(self) -> None:
        self.capture.cancel()


# ---- 4. 体験 ----
class TryStep(Step):
    def __init__(self, app, hello) -> None:
        super().__init__(app, hello, app.i18n.t("hello.try.heading"))
        t, i18n = self.t, app.i18n
        self.coord = hello.coord
        self.col.addWidget(PlainLabel(t("hello.try.body"), "muted"))
        btn_row = QWidget(); bh = QHBoxLayout(btn_row); bh.setContentsMargins(0, 2, 0, 2)
        self.open_btn = QPushButton(t("hello.try.open")); self.open_btn.clicked.connect(hello.open_practice)
        bh.addWidget(self.open_btn); bh.addStretch(1)
        self.col.addWidget(btn_row)
        self.rows: dict[str, tuple[QLabel, QLabel]] = {}
        for task in self.coord.tasks:
            mark = QLabel("○"); mark.setFixedWidth(24)
            mark.setStyleSheet("font-size: 18px;")
            if task.id == "menu":
                text = t("hello.try.task1")
            elif task.id == "place":
                text = t("hello.try.task2")
            else:
                text = t("hello.try.task3", keys=keys_text(i18n, list(self.coord.key_row.keys)))
            label = PlainLabel(text)
            label.setStyleSheet("font-size: 15px;")
            r = QWidget(); h = QHBoxLayout(r); h.setContentsMargins(4, 2, 0, 2); h.setSpacing(8)
            h.addWidget(mark); h.addWidget(label, 1)
            self.col.addWidget(r)
            self.rows[task.id] = (mark, label)
        self.note = PlainLabel("", "muted")
        self.col.addWidget(self.note)
        self._build_keys()
        self.col.addSpacing(6)
        self.col.addStretch(1)
        self.col.addWidget(PlainLabel(t("hello.try.snap"), "muted"))
        self.col.addWidget(PlainLabel(t("hello.try.stash"), "muted"))
        snap = QPushButton(t("hello.try.open_snap"))
        snap.clicked.connect(lambda: os.startfile("ms-settings:multitasking"))
        sr = QWidget(); sh = QHBoxLayout(sr); sh.setContentsMargins(0, 0, 0, 0)
        sh.addWidget(snap); sh.addStretch(1)
        self.col.addWidget(sr)
        self.coord.changed.connect(self.refresh)
        self.refresh()

    def _build_keys(self) -> None:
        """「使えるキー」欄: よく使う割り当てを、動きのデモ＋名前＋キーキャップで 2 列に。押して実行できたら光って ✓。"""
        t, app = self.t, self.app
        rows = common_rows(active_rows(app.config.data, app.engine.registry))[:6]
        self.key_cells: dict[str, QWidget] = {}
        if not rows:
            return
        self.col.addSpacing(4)
        self.col.addWidget(PlainLabel(t("hello.try.keys_heading"), "card_title"))
        grid = QGridLayout(); grid.setHorizontalSpacing(14); grid.setVerticalSpacing(6)
        for i, r in enumerate(rows):
            cell = QWidget(); cell.setObjectName("key_cell")
            h = QHBoxLayout(cell); h.setContentsMargins(2, 2, 2, 2); h.setSpacing(8)
            demo = MotionDemo(app, 96); demo.set_action(r.action_id)
            h.addWidget(demo)
            mark = PlainLabel(""); mark.setFixedWidth(14)
            h.addWidget(mark)
            col = QVBoxLayout(); col.setSpacing(3)
            col.addWidget(PlainLabel(action_label(app.i18n, app.config, r.action_id)))
            col.addWidget(KeyCaps(app.i18n, list(r.keys), prefix=t("shortcut_list.trigger") if r.with_trigger else "",
                                  accent=not r.with_trigger, warn=r.conflict))
            h.addLayout(col, 1)
            cell.mark = mark
            self.key_cells.setdefault(r.action_id, cell)
            grid.addWidget(cell, i // 2, i % 2)
        self.col.addLayout(grid)
        more = QPushButton(t("hello.try.show_all"))
        more.clicked.connect(app.show_shortcut_list)
        mr = QWidget(); mh = QHBoxLayout(mr); mh.setContentsMargins(0, 2, 0, 0)
        mh.addWidget(more); mh.addStretch(1)
        self.col.addWidget(mr)
        app.engine.executed.connect(self._on_executed)

    def _on_executed(self, action_id: str, _hwnd: int) -> None:
        if not shiboken6.isValid(self):
            return
        cell = self.key_cells.get(action_id)
        p = self.hello.practice
        if cell is None or p is None or not p.isVisible():
            return
        cell.mark.setText("✓")
        cell.setStyleSheet(f"QWidget#key_cell {{ border: 1px solid {style.colors()['accent']}; border-radius: 8px; }}")
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1200, lambda: shiboken6.isValid(cell) and cell.setStyleSheet(""))

    def refresh(self, *_a) -> None:
        if not shiboken6.isValid(self):
            return
        c = style.colors()
        for task in self.coord.tasks:
            mark, label = self.rows.get(task.id, (None, None))
            if mark is None:
                continue
            mark.setText("✓" if task.done else "○")
            mark.setStyleSheet(f"font-size: 18px; color: {c['accent'] if task.done else c['text2']};")
            if task.auto:
                label.setText(self.t("hello.try.radial_off"))
        done = self.coord.all_done()
        self.note.setText(self.t("hello.try.all_done") if done else "")
        self.note.setStyleSheet(f"color: {c['accent']}; font-size: 14px; font-weight: 600;")
        self.hello.highlight_next(done)

    def on_enter(self, rebuilt: bool = False) -> None:
        p = self.hello.practice
        if not (rebuilt and p is not None and p.isVisible()):      # 言語・テーマ切替の作り直しでは窓を動かさない
            self.hello.open_practice()
        self.refresh()

    def on_leave(self) -> None:
        self.hello.close_practice()
        self.hello.highlight_next(False)


# ---- 5. 完了 ----
class DoneStep(Step):
    def __init__(self, app, hello) -> None:
        super().__init__(app, hello, app.i18n.t("hello.done.heading"))
        t = self.t
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 8, 0, 0); h.setSpacing(12)
        col = QVBoxLayout(); col.setSpacing(2)
        col.addWidget(PlainLabel(t("hello.done.autostart"), "card_title"))
        col.addWidget(PlainLabel(t("hello.done.autostart_desc"), "muted"))
        h.addLayout(col, 1)
        self.autostart: ToggleSwitch = self.binder.toggle("general.autostart")
        h.addWidget(self.autostart)
        self.col.addWidget(row)
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 8, 0, 0); h.setSpacing(12)
        col = QVBoxLayout(); col.setSpacing(2)
        col.addWidget(PlainLabel(t("hello.done.update"), "card_title"))
        col.addWidget(PlainLabel(t("hello.done.update_desc"), "muted"))
        h.addLayout(col, 1)
        self.update_check: ToggleSwitch = self.binder.toggle("update.check")
        h.addWidget(self.update_check)
        self.col.addWidget(row)
        self.col.addSpacing(10)
        tray = PlainLabel(t("hello.done.tray"), "muted")
        tray.setStyleSheet("font-size: 14px;")
        self.col.addWidget(tray)
        self.col.addSpacing(6)
        sr = QWidget(); sh = QHBoxLayout(sr); sh.setContentsMargins(0, 0, 0, 0)
        self.settings_btn = QPushButton(t("hello.done.settings"))
        self.settings_btn.clicked.connect(app.show_settings)
        sh.addWidget(self.settings_btn); sh.addStretch(1)
        self.col.addWidget(sr)
        self.col.addStretch(1)
        self.col.addWidget(PlainLabel(t("hello.done.again"), "muted"))


STEP_CLASSES = (WelcomeStep, ThemeStep, ShortcutsStep, TryStep, DoneStep)
STEP_KEYS = ("welcome", "theme", "shortcuts", "try", "done")
