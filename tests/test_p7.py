"""P7（2026-12-19 実機フィードバック）の回帰テスト。設計は architecture.md §20。"""
from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QEvent, QObject, QtMsgType
from PySide6.QtWidgets import QApplication, QWidget

from wiip import logs


class _ShowSpy(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.shown: list[str] = []

    def eventFilter(self, obj, ev):          # noqa: N802
        if ev.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
            self.shown.append(type(obj).__name__)
        return False


def test_settings_build_shows_no_stray_top_level_windows():
    """設定画面の構築中に、親の無い部品が一瞬トップレベル窓として表示されない（大量の窓が開く不具合）。"""
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    errors = []
    sys.excepthook = lambda t, v, tb: errors.append(v)
    spy = _ShowSpy()
    qa.installEventFilter(spy)
    try:
        a.show_settings()
        for _ in range(5):
            qa.processEvents()
    finally:
        qa.removeEventFilter(spy)
        a.shutdown()
    assert spy.shown == ["SettingsWindow"], spy.shown
    assert not errors, errors


def test_qt_precise_timer_warning_is_dropped(caplog):
    with caplog.at_level(logging.DEBUG, logger="wiip.qt"):
        logs.qt_message(QtMsgType.QtWarningMsg, None,
                        "QEventDispatcherWin32Private::registerTimer: Failed to create a precise timer with interval 20 ms")
        logs.qt_message(QtMsgType.QtWarningMsg, None, "something else")
    msgs = [r.getMessage() for r in caplog.records if r.name == "wiip.qt"]
    assert msgs == ["something else"]


def test_blur_hint_follows_blur_toggle():
    """S7 v2: ぼかし ON のときだけ「透過度があまり効かない」案内を出す（architecture §20.2）。"""
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    try:
        a.config.set("window.blur", True)
        a.show_settings()
        qa.processEvents()
        page = next(p for p in a.settings.pages if hasattr(p, "window_blur_hint"))
        assert not page.window_blur_hint.isHidden()
        a.config.set("window.blur", False)
        qa.processEvents()
        assert page.window_blur_hint.isHidden()
    finally:
        a.shutdown()


def test_blur_default_is_off():
    from wiip.config.defaults import CONFIG_SCHEMA
    from wiip.config.schema import defaults
    assert defaults(CONFIG_SCHEMA)["window"]["blur"] is False


def test_trigger_wording_ja():
    import json
    import re
    from pathlib import Path
    import wiip
    d = Path(wiip.__file__).parent / "resources" / "locales" / "ja.json"
    s = d.read_text(encoding="utf-8")
    assert not re.search(r"トリガー(?!キー)", s)
    assert json.loads(s)["menu"]["features"] == "機能"


def test_migrate_v1_to_v2():
    from wiip.config.migrate import migrate
    old = {"schema_version": 1, "features": {"preview": {"enabled": False}, "cli": {"enabled": True}},
           "window": {"blur": True}, "general": {"icon_variant": "classic"}}
    new, ver = migrate(old)
    assert ver == 1 and new["schema_version"] == 3
    assert new["features"]["preview"]["enabled"] is True and new["features"]["cli"]["enabled"] is False
    assert new["window"]["blur"] is False and new["general"]["icon_variant"] == "sky"
    keep, _ = migrate({"schema_version": 1, "features": {"cli": {"enabled": True, "url_scheme": True}}})
    assert keep["features"]["cli"]["enabled"] is True


def test_icon_variants_have_no_old_names():
    from wiip.ui.settings.pages.general import icon_variants
    v = icon_variants()
    assert "classic" not in v and "sky" in v and len(v) == 12


def test_feature_names_and_help_badges():
    from wiip.app import WiipApp
    from wiip.ui.settings.widgets.help_badge import HelpBadge
    qa = QApplication.instance() or QApplication([])
    a = WiipApp(qa, no_hello=True)
    try:
        a.show_settings()
        qa.processEvents()
        page = next(p for p in a.settings.pages if hasattr(p, "_tiles"))
        assert page._tiles["radial_menu"].title.text() == "円形メニュー"
        assert page._tiles["radial_menu"].help is not None and page._tiles["radial_menu"].help.text
        assert page._tiles["preview"].help is None
        badge = HelpBadge("x < y")
        assert badge.toolTip() == "x < y" and badge.accessibleName() == "x < y"
        assert badge.focusPolicy() != 0
    finally:
        a.shutdown()


def test_logo_and_settings_after_first_run_hello():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    try:
        a.show_settings()
        assert a.settings.logo.pixmap() is not None and not a.settings.logo.pixmap().isNull()
        a.settings.hide()
        a.show_hello(first_run=True)
        qa.processEvents()
        a.hello.finish(skipped=False)
        for _ in range(5):
            qa.processEvents()
        assert a.settings.isVisible()
        a.settings.hide()
        a.show_hello()              # 情報ページなどから開いたときは開かない
        a.hello.finish(skipped=False)
        for _ in range(5):
            qa.processEvents()
        assert not a.settings.isVisible()
    finally:
        a.shutdown()


def test_motion_demo_and_keycaps():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    from wiip.core.geometry import Rect
    from wiip.ui.settings.widgets.keycap import KeyCaps
    from wiip.ui.settings.widgets.motion_demo import MotionDemo
    a = WiipApp(qa, no_hello=True)
    try:
        d = MotionDemo(a, 120)
        d.set_action("left_half")
        assert d.frames == [Rect(0, 0, 800, 1000)]
        d.animated = False
        assert d.current_rect() == Rect(0, 0, 800, 1000)
        d.animated = True
        d._t = 700
        assert d.current_rect() != Rect(0, 0, 800, 1000)         # 移動の途中
        assert not d._timer.isActive()                            # 親が無く非表示 → 動かさない
        d.set_action("close")
        assert d.frames is None and d.glyph == "×"
        d.grab()
        caps = KeyCaps(a.i18n, ["Ctrl", "Left"], prefix="T")
        assert len(caps.caps) == 3
        caps.grab()
    finally:
        a.shutdown()


def test_shortcut_list_rows_have_demo_keycaps_and_try():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    from wiip.ui.settings.widgets.motion_demo import MotionDemo
    a = WiipApp(qa, no_hello=True)
    try:
        a.show_shortcut_list()
        qa.processEvents()
        dlg = a.shortcut_list
        assert dlg.width() >= 720 and dlg.row_widgets
        assert all(len(w.findChildren(MotionDemo)) == 1 for w in dlg.row_widgets.values())
        key = next(iter(dlg.row_widgets))
        dlg.practice = type("P", (), {"isVisible": lambda s: True})()      # 練習窓が開いている体
        dlg._on_executed(key[0], 0)
        assert dlg.row_widgets[key].mark.text() == "✓"
        dlg.practice = None
        dlg.hide()
    finally:
        a.shutdown()


def test_hello_try_step_shows_keys_with_demo():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    from wiip.ui.settings.widgets.motion_demo import MotionDemo
    a = WiipApp(qa, no_hello=True)
    try:
        a.show_hello()
        a.hello.hide()
        a.hello.index = 3
        a.hello._build()
        step = a.hello.step if hasattr(a.hello, "step") else None
        steps = [w for w in a.hello.findChildren(QWidget) if type(w).__name__ == "TryStep"]
        assert steps, "TryStep not built"
        cells = steps[0].key_cells
        assert 1 <= len(cells) <= 6
        assert all(len(c.findChildren(MotionDemo)) == 1 for c in cells.values())
        a.hello.close_practice()
        del step
    finally:
        a.shutdown()


def test_machine_translated_note():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    try:
        langs = {m["code"]: m for m in a.i18n.available()}
        assert langs["de"]["machine_translated"] and not langs["ja"]["machine_translated"] and not langs["en"]["machine_translated"]
        a.show_settings()
        page = next(p for p in a.settings.pages if hasattr(p, "radios"))
        texts = [c.desc.text() for c in page.findChildren(__import__("wiip.ui.settings.widgets.card", fromlist=["Card"]).Card)]
        assert sum(a.i18n.t("language.mt_note") in x for x in texts) == 6
    finally:
        a.shutdown()


def test_exe_version_resource_has_8_languages():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaging"))
    import version_info as vi
    r = vi.version_resource("wiip.exe")
    sfi = r.kids[0]
    assert len(sfi.kids) == 8
    for tbl in sfi.kids:
        d = {s.name: s.val for s in tbl.kids}
        assert d["FileVersion"] == "1.0.0" and d["FileDescription"]
    assert sfi.kids[0].name == "040904B0"
    assert len(r.kids[1].kids[0].kids) == 16
    assert r.ffi.fileVersionMS == (1 << 16) and r.ffi.fileVersionLS == 0


# ---- セルフレビュー 4 回目の指摘 ----
def test_no_ctypes_outside_platform():
    """ctypes は platform/ だけで使う（CLAUDE.md の方針）。"""
    from pathlib import Path
    import wiip
    root = Path(wiip.__file__).parent
    bad = [str(p.relative_to(root)) for p in root.rglob("*.py")
           if "platform" not in p.relative_to(root).parts and "import ctypes" in p.read_text(encoding="utf-8")]
    assert bad == []


def test_motion_demo_follows_reduce_motion_change():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    from wiip.ui.settings.widgets.motion_demo import MotionDemo
    a = WiipApp(qa, no_hello=True)
    old = a.config.get("animation.overlay")
    try:
        a.config.set("animation.overlay", True)
        d = MotionDemo(a, 120)
        d.set_action("left_half")
        a.config.set("animation.overlay", False)
        assert d.animated is False                       # 作った後の変更にも追従する
    finally:
        a.config.set("animation.overlay", old)
        a.shutdown()


def test_conflict_keycaps_and_flash_does_not_cascade():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    from wiip.ui.settings.widgets.keycap import KeyCaps
    a = WiipApp(qa, no_hello=True)
    try:
        caps = KeyCaps(a.i18n, ["Ctrl", "Left"], warn=True)
        assert all(c.warn for c in caps.caps)
        a.show_shortcut_list()
        qa.processEvents()
        dlg = a.shortcut_list
        key = next(iter(dlg.row_widgets))
        dlg.practice = type("P", (), {"isVisible": lambda s: True, "hide": lambda s: None,
                                      "retranslate": lambda s: None})()
        dlg._on_executed(key[0], 0)
        assert "#shortcut_row" in dlg.row_widgets[key].styleSheet()     # 子のラベルに枠が付かない
        dlg._refresh()                                                    # 言語の切り替えで練習窓も訳し直す
        dlg.practice = None
        dlg.hide()
    finally:
        a.shutdown()
