"""P5（追加要望）: ショートカットの判定・一覧・機能カードのチップ・アイコン適用・透過・アニメーションプレビュー・ハロー・テーマ編集。"""
import json
import sys
import time

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox


@pytest.fixture
def app(monkeypatch):
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa, no_hello=True)
    a.errors = []
    sys.excepthook = lambda t, v, tb: a.errors.append(v)       # Qt スロット内の例外を拾う
    a.show_settings()
    pump(qa)
    yield a
    a.shutdown()
    assert not a.errors, a.errors


def pump(qa=None, n=6):
    qa = qa or QApplication.instance()
    for _ in range(n):
        qa.processEvents()
    QTimer.singleShot(0, lambda: None)
    qa.processEvents()


def yes(monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)


# ---------------------------------------------------------------- core/shortcuts
def _cfg():
    from wiip.config.defaults import CONFIG_SCHEMA
    from wiip.config.schema import defaults
    return defaults(CONFIG_SCHEMA)


def _reg(cfg):
    from wiip.core.actions import ActionRegistry
    return ActionRegistry(cfg["custom_actions"], cfg["features"]["cycle"]["cycles"])


def test_shortcut_rows_default_and_space():
    from wiip.core.shortcuts import active_rows, shortcut_rows
    cfg = _cfg()
    rows = shortcut_rows(cfg, _reg(cfg))
    n = len(cfg["features"]["keybinds"]["bindings"])
    assert len(rows) == n + 1 and all(r.active for r in rows)
    sp = [r for r in rows if r.source == "space"]
    assert len(sp) == 1 and sp[0].keys == ("Space",) and sp[0].action_id == "maximize" and sp[0].with_trigger
    assert len(active_rows(cfg, _reg(cfg))) == n + 1


def test_shortcut_rows_reasons_and_conflicts():
    from wiip.core.shortcuts import shortcut_rows
    cfg = _cfg()
    b = cfg["features"]["keybinds"]["bindings"]
    b.append({"action": "no_such_action", "keys": ["F9"], "with_trigger": True})
    b.append({"action": "left_half", "keys": ["Bogus"], "with_trigger": True})
    b.append({"action": "right_half", "keys": ["Up"], "with_trigger": True})       # top_half と競合
    rows = shortcut_rows(cfg, _reg(cfg))
    by = {(r.action_id, r.keys): r for r in rows if r.source == "binding"}
    assert by[("no_such_action", ("F9",))].reason == "unknown_action"
    assert by[("left_half", ("Bogus",))].reason == "invalid_keys"
    assert by[("right_half", ("Up",))].conflict and by[("top_half", ("Up",))].conflict
    assert not by[("cycle:left", ("Left",))].conflict
    # 機能 OFF: window_ops のアクション（larger）が feature_off になる
    cfg["features"]["window_ops"]["enabled"] = False
    r = {(x.action_id, x.keys): x for x in shortcut_rows(cfg, _reg(cfg)) if x.source == "binding"}[("larger", ("Equals",))]
    assert not r.active and r.reason == "feature_off"
    # keybinds OFF: 割り当て行は全部無効。Space の配置アクションは残る
    cfg["features"]["keybinds"]["enabled"] = False
    rows = shortcut_rows(cfg, _reg(cfg))
    assert {x.reason for x in rows if x.source == "binding"} >= {"keybinds_off"}
    assert all(not x.active for x in rows if x.source == "binding")
    assert [x for x in rows if x.source == "space"][0].active


def test_space_row_hidden_by_existing_space_binding():
    from wiip.core.shortcuts import shortcut_rows
    cfg = _cfg()
    cfg["features"]["keybinds"]["bindings"].append({"action": "center", "keys": ["Space"], "with_trigger": True})
    rows = shortcut_rows(cfg, _reg(cfg))
    assert not [r for r in rows if r.source == "space"]
    assert [r for r in rows if r.action_id == "center" and r.keys == ("Space",)]


def test_build_table_matches_active_rows():
    from wiip.core.shortcuts import active_rows
    from wiip.input.router_core import build_table
    cfg = _cfg()
    reg = _reg(cfg)
    t = build_table(cfg, reg, True)
    n_trig = len([r for r in active_rows(cfg, reg) if r.with_trigger])
    assert sum(len(v) for v in t.trigger_bindings.values()) == n_trig
    off = build_table(cfg, reg, False)
    assert sum(len(v) for v in off.trigger_bindings.values()) == 1          # Space の配置アクションだけ


def test_common_rows_practice_row_and_valid_trigger():
    from wiip.core.shortcuts import active_rows, common_rows, practice_row, valid_trigger
    cfg = _cfg()
    rows = active_rows(cfg, _reg(cfg))
    common = common_rows(rows)
    ids = [r.action_id for r in common]
    assert ids == ["cycle:left", "cycle:right", "top_half", "bottom_half", "maximize", "maximize", "undo", "stash"]
    assert common[4].keys == ("Enter",) and common[5].keys == ("Space",)
    assert practice_row(rows).action_id == "cycle:right"
    cfg["features"]["keybinds"]["bindings"] = [b for b in cfg["features"]["keybinds"]["bindings"] if b["action"] != "cycle:right"]
    assert practice_row(active_rows(cfg, _reg(cfg))).action_id == "top_half"
    cfg["features"]["keybinds"]["enabled"] = False
    assert practice_row(active_rows(cfg, _reg(cfg))) is None
    assert valid_trigger(["Win", "Alt", "LCtrl"]) and not valid_trigger(["Win"]) and not valid_trigger(["A", "B"])


def test_window_alpha_curve():
    from wiip.ui.style import window_alpha
    assert window_alpha(0.55, 0.0) == pytest.approx(1.0)
    assert window_alpha(0.55, 0.5) == pytest.approx(0.55)
    assert window_alpha(0.55, 0.95) == pytest.approx(0.03)
    assert window_alpha(0.55, 0.25) == pytest.approx(0.775)
    assert window_alpha(0.55, 2.0) == pytest.approx(0.03)         # 範囲外はクランプ


# ---------------------------------------------------------------- timeline / 仮想オーバーレイ
def test_timeline_states():
    from wiip.core.direction import Direction
    from wiip.ui.theme_preview import timeline as TL
    s = TL.state(0.0)
    assert not s.radial_visible and s.window_a == TL.WINDOW_A and s.cursor == TL.CENTER
    assert TL.state(0.5).radial_visible and TL.state(0.5).active is None
    for t, d in ((0.9, Direction.RIGHT), (1.7, Direction.TOP_RIGHT), (2.5, Direction.TOP), (3.3, Direction.LEFT)):
        s = TL.state(t)
        assert s.active == d and s.preview == TL.target_rect(d)
    assert TL.target_rect(Direction.LEFT)[0] == TL.WORK[0] and TL.target_rect(Direction.RIGHT)[0] > TL.SCENE_W / 2
    s = TL.state(4.001)
    assert not s.radial_visible and s.preview is None
    assert TL.state(4.6).window_a == TL.target_rect(Direction.LEFT)         # 動き終わり
    assert TL.state(4.4).toast and not TL.state(5.6).toast
    assert TL.state(5.4).window_a == TL.target_rect(Direction.LEFT) and TL.state(6.2).window_a == TL.WINDOW_A
    assert TL.state(0.9 + TL.PERIOD).active == Direction.RIGHT               # 周期で繰り返す
    # アニメーション OFF（0ms）は一瞬で動く
    assert TL.state(4.001, motion_ms=0).window_a == TL.target_rect(Direction.LEFT)
    # 途中の補間: 動き始めは元の位置と配置先の間
    mid = TL.state(4.05, motion_ms=200).window_a
    assert TL.WINDOW_A[0] > mid[0] > TL.target_rect(Direction.LEFT)[0]


def test_timeline_easing_and_manual():
    from wiip.core.direction import Direction
    from wiip.ui.theme_preview import timeline as TL
    for name in ("linear", "out-cubic", "out-quint", "out-back"):
        assert TL.ease(name, 0) == pytest.approx(0) and TL.ease(name, 1) == pytest.approx(1)
    assert TL.ease("out-back", 0.7) > 1.0
    assert TL.ease("out-cubic", 0.5) > 0.5
    m = TL.manual_state(60, 0)
    assert m.radial_visible and m.active == Direction.RIGHT and m.preview == TL.target_rect(Direction.RIGHT)
    assert TL.manual_state(2, 2).active is None
    assert TL.toggle_at(0.0) == 0.0 and TL.toggle_at(2.0) == pytest.approx(1.0) and TL.toggle_at(5.5) == pytest.approx(0.0)


def test_virtual_overlay_never_becomes_visible(app):
    from PySide6.QtCore import QPoint
    from wiip.ui.overlay.radial import RadialOverlay
    r = RadialOverlay()
    r.virtual = True
    r.set_theme(app.themes.current)
    r.show_at(QPoint(200, 200))
    assert r.is_shown() and not r.isVisible()
    r.hide()
    assert not r.is_shown() and not r.isVisible()
    real = RadialOverlay()
    assert real.virtual is False


def test_animated_preview_runs_one_full_loop(app):
    from wiip.ui.theme_preview import timeline as TL
    from wiip.ui.theme_preview.scene import AnimatedThemePreview
    w = AnimatedThemePreview(app.i18n)
    w.resize(520, 600)
    w.set_theme(app.themes.get("crystal"))
    w.show()
    pump()
    seen = set()
    for i in range(int(TL.PERIOD / 0.1) + 5):
        s = w.advance(0.1)
        w.repaint()
        seen.add((s.radial_visible, s.preview is not None, s.toast))
        assert not any(o.isVisible() for o in w.overlays)             # 仮想オーバーレイは実ウィンドウにならない
        assert w.radial.is_shown() == s.radial_visible
        assert w.toast.is_shown() == s.toast
        assert w.preview.is_shown() == (s.preview is not None)
    assert {(False, False, False), (True, True, False), (False, False, True)} <= seen
    # テーマを変えても周回はリセットされず、全テーマで描ける
    t_before = w._t
    for th in app.themes.all():
        w.set_theme(th); w.advance(0.05); w.repaint()
    assert w._t != 0 and abs(w._t - t_before) < TL.PERIOD
    # 一時停止・ホバー（手動操作）
    w.set_paused(True)
    t0 = w._t; w.advance(1.0)
    assert w._t == t0
    w.set_paused(False)
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    k, scene, _m = w._layout()
    pos = QPointF(scene.center().x() + 70 * k, scene.center().y())
    ev = QMouseEvent(QEvent.MouseMove, pos, w.mapToGlobal(pos), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
    w.mouseMoveEvent(ev)
    assert w._hover and w._state.radial_visible and w._state.active.name == "RIGHT"
    t1 = w._t; w.advance(1.0)
    assert w._t == t1
    w.leaveEvent(QEvent(QEvent.Leave))
    assert not w._hover
    ms = []
    for _ in range(20):
        t0 = time.perf_counter(); w.advance(0.033); w.repaint(); ms.append((time.perf_counter() - t0) * 1000)
    print(f"preview frame: median {sorted(ms)[10]:.1f} ms")            # 12ms 以下が目標（失敗にはしない）
    w.hide()


def test_animated_preview_respects_animation_off_note(app):
    from wiip.ui.theme_preview.scene import AnimatedThemePreview
    w = AnimatedThemePreview(app.i18n, show_settings=False)
    w.set_theme(app.themes.current)
    w.set_motion(False, 1.0, app.i18n.t("theme_preview.animation_off"))
    assert w.note
    w.resize(400, 260); w.show(); pump(); w.advance(0.1); w.repaint()


# ---------------------------------------------------------------- ショートカット一覧・機能カード・アイコン
def test_shortcut_list_entries_search_and_text(app):
    from wiip.ui.settings.dialogs.shortcut_list import ShortcutListDialog
    d = ShortcutListDialog(app)
    n_rows = len(d.entries())
    assert n_rows == len(app.config.get("features.keybinds.bindings")) + 1
    d.search.setText("cycle:left")
    assert [e[1].action_id for e in d.entries()] == ["cycle:left"]
    d.search.setText("")
    txt = d.text()
    assert txt.splitlines()[0].startswith(app.i18n.t("shortcut_list.trigger"))
    assert len(txt.splitlines()) == n_rows + 1 and "\t" in txt
    app.config.set("features.keybinds.enabled", False)
    pump()
    assert len(d.entries()) == 1                           # Space の配置アクションだけ
    app.config.set("features.keybinds.enabled", True)
    app.show_shortcut_list()
    assert app.shortcut_list.isVisible()
    first = app.shortcut_list
    app.show_shortcut_list()
    assert app.shortcut_list is first                      # 1 つだけ


def test_features_chips_and_goto(app):
    from wiip.ui.settings.pages.features import LinkChip
    page = app.settings.pages[1]
    chips = page.findChildren(LinkChip)
    assert chips
    texts = [c.text() for c in chips]
    assert any("Space" in t or "スペース" in t for t in texts)
    chips[0]._on_click()                                   # ショートカットページへ移る
    pump()
    assert app.settings.stack.currentIndex() == 2
    sp = app.settings.pages[2]
    assert "cycle:left" in sp._rows
    app.settings.goto("features")
    app.settings.goto("shortcuts", action="top_half")
    assert app.settings.stack.currentIndex() == 2
    app.settings.goto("shortcuts", section="trigger")
    app.settings.goto("no_such_page")                      # 無視される
    assert app.settings.stack.currentIndex() == 2


def test_icon_apply_changes_config_only_on_apply(app):
    page = app.settings.pages[4]
    cfg = app.config
    cur = cfg.get("general.icon_variant")
    other = next(v for v in (page.icon_combo.itemData(i) for i in range(page.icon_combo.count())) if v != cur)
    assert not page.icon_apply.isEnabled()
    page.icon_combo.setCurrentIndex(page.icon_combo.findData(other))
    assert cfg.get("general.icon_variant") == cur and page.icon_apply.isEnabled()      # 選んだだけでは変わらない
    page.icon_apply.click()
    assert cfg.get("general.icon_variant") == other and not page.icon_apply.isEnabled()
    pump()
    assert not app.settings.windowIcon().isNull()
    # 外から変わった（初期化など）ときは選択が追従する
    cfg.set("general.icon_variant", cur)
    pump()
    page = app.settings.pages[4]
    assert page.icon_combo.currentData() == cur


def test_window_prefs_card_and_repaint(app, monkeypatch):
    page = app.settings.pages[4]
    cfg = app.config
    page.window_slider.slider.setValue(page.window_slider.slider.maximum())      # 95%
    assert cfg.get("window.transparency") == pytest.approx(0.95)
    calls = []
    monkeypatch.setattr(type(app.settings), "update", lambda self, *a: calls.append(1))
    cfg.set("window.transparency", 0.2)
    assert calls                                                              # 全窓へ配られて再描画が走る
    pump()
    assert app.settings.pages[4].window_slider.value() == 20
    from wiip.platform import dwm
    assert dwm.BLUR_OFF_VERIFIED is True and dwm.backdrop_kind(False) == dwm.DWMSBT_NONE
    assert dwm.BLUR_MODE in dwm.BLUR_MODES                                                   # S7
    monkeypatch.setattr(dwm, "BLUR_MODE", "system")
    assert dwm.backdrop_kind(True) == dwm.DWMSBT_TRANSIENTWINDOW
    monkeypatch.setattr(dwm, "BLUR_MODE", "accent")
    assert dwm.backdrop_kind(True) == dwm.KIND_ACCENT_BLUR
    monkeypatch.setattr(dwm, "BLUR_MODE", "acrylic")
    assert dwm.backdrop_kind(True) == dwm.KIND_ACCENT_ACRYLIC
    monkeypatch.setattr(dwm, "BLUR_OFF_VERIFIED", False)
    assert dwm.backdrop_kind(False) == dwm.KIND_ACCENT_ACRYLIC                                 # 未検証なら常にぼかす


# ---------------------------------------------------------------- ハロー
def _hello(app):
    app.show_hello()
    pump()
    return app.hello


def test_hello_walks_all_steps_and_finishes(app):
    h = _hello(app)
    assert h.isVisible() and h.index == 0 and not app.config.get("general.hello_done")
    assert not h.back_btn.isVisible()
    seen = []
    for _ in range(4):
        seen.append(h.index)
        h.next_btn.click(); pump()
    assert h.index == 4 and seen == [0, 1, 2, 3]
    assert h.next_btn.text() == app.i18n.t("hello.finish") and not h.skip_btn.isVisible()
    assert h.practice is not None and not h.practice.isVisible()      # 体験ステップを離れたら閉じる
    h.back_btn.click(); pump()
    assert h.index == 3 and h.practice.isVisible()
    h.next_btn.click(); h.next_btn.click(); pump()                    # 完了
    assert not h.isVisible() and app.config.get("general.hello_done") is True
    app.config.set("general.hello_done", False)
    app.show_hello()
    pump()
    assert h.isVisible() and h.index == 0                             # もう一度は最初から


def test_hello_skip_and_close_mark_done_and_notify(app):
    h = _hello(app)
    h.skip_btn.click(); pump()
    assert not h.isVisible() and app.config.get("general.hello_done") is True
    app.config.set("general.hello_done", False)
    app.show_hello(); pump()
    h.close(); pump()                                                 # × も同じ
    assert not h.isVisible() and app.config.get("general.hello_done") is True


def test_hello_language_switch_keeps_step_and_theme_pick(app):
    h = _hello(app)
    h.go(2); pump()
    app.config.set("general.language", "en"); pump()
    assert h.index == 2 and h.stack.currentIndex() == 2 and h.windowTitle() == "Welcome to wiip"
    app.config.set("general.language", "ja"); pump()
    assert h.index == 2 and h.windowTitle() == "wiip へようこそ"
    h.go(1); pump()
    step = h.steps[1]
    assert len(step.tiles) == 6
    target = next(th for th in app.themes.all() if th.builtin and th.id != app.themes.current.id)
    step._pick(target); pump()
    assert app.config.get("theme.id") == target.id and app.config.get("theme.mode") == "fixed"
    assert h.index == 1                                               # テーマを変えても今のステップのまま
    assert h.steps[1].tiles                                           # 作り直された
    step = h.steps[1]
    step.follow.setChecked(True)
    assert app.config.get("theme.mode") == "system"
    h.go(0); pump()
    h.steps[0].lang.setCurrentIndex(h.steps[0].lang.findData("en")); pump()
    assert app.i18n.code == "en" and h.index == 0


def test_hello_trigger_change_and_validation(app):
    h = _hello(app)
    h.go(2); pump()
    st = h.steps[2]
    st._set_trigger(["Win"])
    assert app.config.get("trigger.keys") == ["Win", "Alt", "LCtrl"] 
    st._set_trigger(["Ctrl", "Shift", "F"])
    assert app.config.get("trigger.keys") == ["Ctrl", "Shift", "F"]
    pump()
    assert h.index == 2
    assert len(h.steps[2].common) == 8


def test_hello_practice_window_allowlist_and_tasks(app):
    from wiip.platform import windows
    h = _hello(app)
    h.go(3); pump()
    pw = h.practice
    assert pw is not None and pw.isVisible() and pw.hwnd() in windows._allowed_own
    hwnd = pw.hwnd()
    c = h.coord
    assert [t.id for t in c.tasks] == ["menu", "place", "keys"] and not c.all_done()
    # 別の窓のメニューでは達成しない
    app.trigger.menu_shown.emit(hwnd + 12345); assert not c.tasks[0].done
    app.trigger.menu_shown.emit(hwnd); assert c.tasks[0].done
    # 練習窓でのラジアル配置（トリガー外）
    app.trigger.consumed = False
    app.engine.executed.emit("top_half", hwnd + 1); assert not c.tasks[1].done
    app.engine.executed.emit("left_half", hwnd); assert c.tasks[1].done and not c.tasks[2].done
    # ショートカットでの配置: 割り当てと同じアクションだけ達成
    app.trigger.consumed = True
    app.engine.executed.emit("top_half", hwnd); assert not c.tasks[2].done
    app.engine.executed.emit(c.key_row.action_id, hwnd); assert c.tasks[2].done and c.all_done()
    app.trigger.consumed = False
    h.go(4); pump()
    assert pw.hwnd() == 0 and hwnd not in windows._allowed_own      # 閉じたら許可を外す
    # スキップした後に残らない
    h.go(3); pump()
    assert pw.hwnd() in windows._allowed_own
    h.skip_btn.click() if h.skip_btn.isVisible() else h.finish(skipped=True)
    pump()
    assert not windows._allowed_own


def test_hello_tasks_adapt_to_settings(app):
    from wiip.ui.hello.practice import PracticeCoordinator
    app.config.set("features.radial_menu.enabled", False)
    app.config.set("features.keybinds.enabled", False)
    c = PracticeCoordinator(app)
    ids = {t.id: t for t in c.tasks}
    assert ids["menu"].done and ids["menu"].auto and "keys" not in ids     # ラジアル OFF は自動達成、割り当てが無ければ課題 3 なし
    c.deleteLater()


def test_hello_hint_when_hello_window_is_foreground(app, monkeypatch):
    from wiip.platform import windows
    h = _hello(app)
    h.go(3); pump()
    flashed = []
    monkeypatch.setattr(h.practice, "flash_hint", lambda text: flashed.append(text))
    monkeypatch.setattr(windows, "foreground_window", lambda own_pid=None: 424242)
    h.coord._on_trigger_down()
    assert flashed == [app.i18n.t("hello.try.hint_click")]
    monkeypatch.setattr(windows, "foreground_window", lambda own_pid=None: h.practice.hwnd())
    h.coord._on_trigger_down()
    assert len(flashed) == 1


def test_hello_ipc_command_cli_and_startup_flag(app):
    from wiip import cli
    from wiip.ipc import protocol
    from wiip.ipc.handler import CommandHandler
    assert "show_hello" in protocol.COMMANDS
    assert cli.build_parser().parse_args(["hello"]).cmd == "hello"
    res = json.loads(CommandHandler(app)("show_hello", {}))
    assert res["ok"] is True
    pump()
    assert app.hello is not None and app.hello.isVisible()
    assert app.no_hello is True                         # テストは --no-hello 相当


def test_startup_shows_hello_once(monkeypatch):
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    shown = []
    for no_hello, done in ((False, False), (False, True), (True, False)):
        a = WiipApp(qa, no_hello=no_hello)
        a.config.set("general.hello_done", done)
        monkeypatch.setattr(a, "show_hello", lambda first_run=False: shown.append(1))
        monkeypatch.setattr(a.router, "start", lambda: True)
        monkeypatch.setattr(a.features, "start_all", lambda: None)
        monkeypatch.setattr("wiip.app.console.install", lambda cb: None)
        a.start()
        QTest.qWait(600)
        a.shutdown()
    assert shown == [1]


# ---------------------------------------------------------------- テーマ編集ウィンドウ
def test_theme_editor_copy_autosave_revert_and_delete(app, monkeypatch):
    yes(monkeypatch)
    from wiip import paths
    page = app.settings.pages[0]
    page.edit(app.themes.get("crystal"))                      # 内蔵 → 複製して開く
    pump()
    ed = app.theme_editor
    assert ed.isVisible() and ed.theme_id == "crystal-copy" and app.themes.get("crystal").builtin
    assert [t.id for t in app.themes.all() if not t.builtin] == ["crystal-copy"]
    assert ed.status.text() == app.i18n.t("theme_editor.copied")
    form = ed.form
    ed._set("glass", "blur_radius", 9)
    assert ed.dirty and app.themes.get("crystal-copy").data["glass"]["blur_radius"] != 9    # まだ保存されない
    QTest.qWait(700)
    assert not ed.dirty and app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 9
    assert "保存しました" in ed.status.text()
    assert (paths.sub("themes") / "crystal-copy.json").exists()
    # 連続して変えても 1 回にまとまり、閉じるときに保留分が保存される
    ed._set("glass", "blur_radius", 12)
    ed._set("glass", "blur_radius", 14)
    ed.close()
    assert not ed.isVisible() and app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 14
    # 値域外は保存時にクランプ
    app.show_theme_editor("crystal-copy")
    ed._set("glass", "blur_radius", 9999)
    assert ed.flush() and app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 64
    # 名前の編集（言語別）
    ed._set_name("私のテーマ")
    ed.flush()
    assert app.themes.get("crystal-copy").data["name"]["ja"] == "私のテーマ" or app.themes.get("crystal-copy").data["name"]["en"]
    # 元に戻す: 開いた時点（14）の値へ（即保存）。フォームは作り直される
    ed.revert()
    assert app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 14
    assert ed.form is not form
    # 対象の切り替え: 保留分を先に保存する
    ed._set("glass", "blur_radius", 20)
    app.show_theme_editor("graphite")                         # 内蔵なので複製される
    assert app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 20
    assert ed.theme_id == "graphite-copy"
    # 削除したら保存せずに閉じる
    ed._set("glass", "blur_radius", 33)
    assert app.themes.delete("graphite-copy")
    pump()
    assert not ed.isVisible() and ed.theme_id is None and not ed.dirty
    assert not (paths.sub("themes") / "graphite-copy.json").exists()


def test_theme_editor_does_not_rebuild_form_when_active_theme_is_saved(app):
    page = app.settings.pages[0]
    page.edit(app.themes.get("graphite"))
    pump()
    ed = app.theme_editor
    app.config.set("theme.id", ed.theme_id)                    # 編集中のテーマを使用中にする
    pump()
    form = ed.form
    ed._set("ui", "accent", "#FF0000")
    ed.flush(); pump()
    assert app.themes.current.id == ed.theme_id and app.themes.current["ui"]["accent"] == "#FF0000"
    assert ed.form is form and not ed.dirty                    # 自分の部品は作り直さない
    from wiip.ui import style
    assert style.colors()["accent"] == "#FF0000"
    ed._set("ui", "accent", "#00FF00")
    ed.apply_to_app(); pump()
    assert app.config.get("theme.mode") == "fixed" and app.themes.current["ui"]["accent"] == "#00FF00"


def test_theme_editor_shutdown_flushes_and_theme_page_buttons(app):
    app.show_theme_editor("frost-light")
    ed = app.theme_editor
    ed._set("radial", "radius", 150)
    assert ed.dirty
    app.shutdown()
    assert not ed.dirty
    assert app.themes.get(ed.theme_id).data["radial"]["radius"] == 150
    assert not hasattr(app.settings.pages[0], "editor")        # 編集パネルはテーマページから無くなった
