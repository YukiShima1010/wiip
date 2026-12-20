"""P6: 色の計算・テーマの視認性・機能の設定（3 列タイル + ポップアップ）。"""
import json
import sys

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from wiip import paths
from wiip.core import color
from wiip.ui import style


# ---- core/color.py ----
def test_contrast_ratio_extremes():
    assert color.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, rel=1e-3)
    assert color.contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


def test_ensure_contrast_keeps_good_and_fixes_bad():
    assert color.ensure_contrast("#FFFFFF", "#202020", 4.5) == "#FFFFFF"
    fixed = color.ensure_contrast("#FFFFFF", "#F5F5F7", 4.5)           # 明るい背景の白文字 → 暗くなる
    assert color.contrast_ratio(fixed, "#F5F5F7") >= 4.5
    assert color.luminance(fixed) < 0.3
    fixed = color.ensure_contrast("#555555", "#303030", 4.5)           # 暗い背景の濃い文字 → 明るくなる
    assert color.contrast_ratio(fixed, "#303030") >= 4.5


def test_blend():
    assert color.blend("#FFFFFF", "#000000", 0.5) == "#808080"
    assert color.blend("#123456", "#FFFFFF", 0.0) == "#FFFFFF"


@pytest.mark.parametrize("path", sorted((paths.resource_dir() / "themes").glob("*.json")), ids=lambda p: p.stem)
def test_builtin_themes_are_readable(path):
    th = json.loads(path.read_text(encoding="utf-8"))
    c = style.colors_for(th)
    bg = style.window_backdrop(th)
    assert color.contrast_ratio(c["text"], bg) >= 4.5
    assert color.contrast_ratio(c["text2"], bg) >= 3.5
    # テーマ JSON 自体も（補正なしで）十分に読めること。内蔵テーマは補正に頼らない
    u = th["ui"]
    assert color.contrast_ratio(u["text"], bg) >= 4.5, path.stem
    assert color.contrast_ratio(u["text_secondary"], bg) >= 3.5, path.stem


# ---- 機能の設定ページ ----
@pytest.fixture
def app():
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    a.errors = []
    sys.excepthook = lambda t, v, tb: a.errors.append(v)
    a.show_settings()
    a.features.start_all()
    a.settings.goto("features")
    pump()
    yield a
    a.shutdown()
    assert not a.errors, a.errors


def pump(n=6):
    qa = QApplication.instance()
    for _ in range(n):
        qa.processEvents()


KEYS = ["radial_menu", "preview", "keybinds", "window_ops", "cycle", "stash", "drag_snap", "cli"]


def page_of(app):
    return app.settings.pages[1]


def test_tiles_in_three_columns(app):
    p = page_of(app)
    assert list(p._tiles) == KEYS
    pos = {k: p.grid.getItemPosition(p.grid.indexOf(t))[:2] for k, t in p._tiles.items()}
    assert [pos[k] for k in KEYS] == [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (2, 0), (2, 1)]
    for k, t in p._tiles.items():
        assert t.title.text() and t.desc.text()


def test_click_opens_popup_and_toggle_click_does_not(app):
    p = page_of(app)
    app.settings.show(); pump()
    tile = p._tiles["stash"]
    tile.toggle.click(); pump()                                  # トグルは別動作
    assert not p._dialogs["stash"].isVisible()
    assert app.config.get("features.stash.enabled") is False
    tile.toggle.click(); pump()
    assert app.config.get("features.stash.enabled") is True
    QTest.mouseClick(tile, Qt.LeftButton, Qt.NoModifier, QPoint(40, 100)); pump()
    assert p._dialogs["stash"].isVisible()
    QTest.mouseClick(p._tiles["cycle"], Qt.LeftButton, Qt.NoModifier, QPoint(40, 100)); pump()
    assert p._dialogs["cycle"].isVisible() and not p._dialogs["stash"].isVisible()   # 開くのは 1 つだけ


def test_keyboard_opens_popup(app):
    p = page_of(app)
    app.settings.show(); pump()
    QTest.keyClick(p._tiles["cli"], Qt.Key_Return); pump()
    assert p._dialogs["cli"].isVisible()
    p._dialogs["cli"].close(); pump()
    assert not p._dialogs["cli"].isVisible()


def test_toggles_are_synced_and_dim_tile(app):
    p = page_of(app)
    tile, dlg = p._tiles["window_ops"], p._dialogs["window_ops"]
    dlg_toggle = dlg.findChildren(type(tile.toggle))[0]
    dlg_toggle.setChecked(False); pump()
    assert app.config.get("features.window_ops.enabled") is False
    assert tile.toggle.isChecked() is False
    assert tile.title.property("off") == "true" and not dlg.scroll.isEnabled()
    app.config.set("features.window_ops.enabled", True); pump()
    assert tile.toggle.isChecked() and dlg_toggle.isChecked()
    assert tile.title.property("off") == "false" and dlg.scroll.isEnabled()


def test_popup_changes_apply_immediately(app):
    p = page_of(app)
    dlg = p._dialogs["window_ops"]
    from wiip.ui.settings.widgets.basics import ValueSlider
    s = dlg.findChildren(ValueSlider)[0]
    s.slider.setValue(s.slider.value() + 5); pump()
    assert app.config.get("features.window_ops.move_step") != 0
    assert app.config.get("features.window_ops.move_step") == s.value()


def test_goto_from_chip_closes_popups(app):
    p = page_of(app)
    app.settings.show(); pump()
    p.open_feature("window_ops"); pump()
    assert p._dialogs["window_ops"].isVisible()
    p._goto(section="trigger"); pump()
    assert not p._dialogs["window_ops"].isVisible()


def test_rebuild_does_not_leak_top_level_widgets(app):
    app.settings.show(); pump()
    page_of(app).open_feature("stash"); pump()
    before = len(QApplication.topLevelWidgets())
    for i in range(6):
        app.config.set("general.language", "en" if i % 2 == 0 else "ja"); pump(10)
    after = len(QApplication.topLevelWidgets())
    assert after <= before + 1, (before, after)
