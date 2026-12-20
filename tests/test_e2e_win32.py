"""実 Win32 を使う結合テスト（既定では実行しない: pytest -m win32）。メモ帳を起動し注入キーで配置を検証する。"""
import ctypes
import json
import os
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.win32
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_ssize_t)


def notepad_windows() -> set[int]:
    out: set[int] = set()

    def cb(h, _):
        buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(h, buf, 64)
        if buf.value == "Notepad":
            out.add(h)
        return True
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


def key(vk, up=False):
    user32.keybd_event(vk, 0, 2 if up else 0, 0)
    time.sleep(0.04)


def chord(*keys_, then=None):
    for v in keys_:
        key(v)
    if then:
        key(then); key(then, True)
    for v in reversed(keys_):
        key(v, True)


def test_left_half_and_maximize(tmp_path):
    from wiip.core.geometry import Rect
    from wiip.platform import monitors, windows

    env = dict(os.environ, WIIP_HOME=str(tmp_path / "h"), WIIP_NO_HELLO="1")
    before = notepad_windows()           # 既存のメモ帳には触れない
    app = subprocess.Popen([sys.executable, "-m", "wiip"], env=env)
    subprocess.Popen(["notepad.exe"])
    hwnd = 0
    try:
        for _ in range(50):
            new = notepad_windows() - before
            if new:
                hwnd = next(iter(new)); break
            time.sleep(0.2)
        assert hwnd
        time.sleep(2.5)       # アプリのフック起動待ち
        for _ in range(10):         # 前面化に失敗することがあるので確認しながらリトライ
            key(0x12); key(0x12, True)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.4)
            if user32.GetForegroundWindow() == hwnd:
                break
        assert user32.GetForegroundWindow() == hwnd
        work = monitors.ScreenMap.snapshot().from_hwnd(hwnd).work
        LWIN, LALT, LCTRL, LEFT, SPACE = 0x5B, 0xA4, 0xA2, 0x25, 0x20
        chord(LWIN, LALT, LCTRL, then=LEFT)
        time.sleep(1.0)
        assert windows.frame_rect(hwnd) == Rect(work.x, work.y, work.w // 2, work.h)
        chord(LWIN, LALT, LCTRL, then=SPACE)
        time.sleep(1.0)
        assert windows.is_maximized(hwnd)
    finally:
        if hwnd:
            user32.PostMessageW(hwnd, 0x10, 0, 0)      # WM_CLOSE（自分が起動した窓だけ）
        app.terminate()
        app.wait(5)


# ---------------- P2: スタッシュ / CLI / ドラッグスナップ ----------------
def _cli(env, *args):
    # 出力の文字コードを固定する（シェルの PYTHONIOENCODING やコードページに左右されないように）
    env = dict(env, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, "-m", "wiip.cli", *args], env=env, capture_output=True, text=True,
                          encoding="utf-8", timeout=30)


def _wait(pred, sec=8.0):
    end = time.time() + sec
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.1)
    return False


def _start_notepad():
    before = notepad_windows()
    subprocess.Popen(["notepad.exe"])
    for _ in range(50):
        new = notepad_windows() - before
        if new:
            return next(iter(new))
        time.sleep(0.2)
    return 0


def _enable_cli(home) -> None:
    """CLI は既定オフ（P9）。CLI を使うテストは設定で有効にして起動する。"""
    import json
    home.mkdir(parents=True, exist_ok=True)
    (home / "config.json").write_text(json.dumps({"schema_version": 2, "features": {"cli": {"enabled": True}}}), encoding="utf-8")


def test_stash_cli_and_rescue(tmp_path):
    from wiip.platform import monitors, windows

    home = tmp_path / "h"
    _enable_cli(home)
    env = dict(os.environ, WIIP_HOME=str(home), WIIP_NO_HELLO="1")
    app = subprocess.Popen([sys.executable, "-m", "wiip"], env=env)
    hwnd = _start_notepad()
    try:
        assert hwnd
        assert _wait(lambda: _cli(env, "status").returncode == 0, 15)
        work = monitors.ScreenMap.snapshot().from_hwnd(hwnd).work
        original = windows.frame_rect(hwnd)
        # スタッシュ → 画面外（右端にピーク分だけ見える）
        assert _cli(env, "run", "stash_right", "--window-id", str(hwnd)).returncode == 0
        assert _wait(lambda: windows.frame_rect(hwnd).x >= work.right - 40)
        assert windows.frame_rect(hwnd).x < work.right
        assert (home / "stash.json").exists()
        # 解除 → 元の枠
        assert _cli(env, "run", "unstash", "--window-id", str(hwnd)).returncode == 0
        assert _wait(lambda: windows.frame_rect(hwnd).near(original, 3))
        # 再度スタッシュ → 本体を強制終了（取り残し）→ 常駐なしの rescue で戻る
        assert _cli(env, "run", "stash_left", "--window-id", str(hwnd)).returncode == 0
        assert _wait(lambda: windows.frame_rect(hwnd).right <= work.x + 40)
        app.kill(); app.wait(5)
        r = _cli(env, "rescue")
        assert r.returncode == 0, r.stderr
        assert _wait(lambda: windows.frame_rect(hwnd).near(original, 3))
    finally:
        if hwnd:
            user32.PostMessageW(hwnd, 0x10, 0, 0)
        if app.poll() is None:
            app.terminate(); app.wait(5)


def test_stash_restored_on_graceful_quit_and_resumed(tmp_path):
    from wiip.platform import windows

    home = tmp_path / "h"
    _enable_cli(home)
    env = dict(os.environ, WIIP_HOME=str(home), WIIP_NO_HELLO="1")
    app = subprocess.Popen([sys.executable, "-m", "wiip"], env=env)
    hwnd = _start_notepad()
    app2 = None
    try:
        assert hwnd
        assert _wait(lambda: _cli(env, "status").returncode == 0, 15)
        original = windows.frame_rect(hwnd)
        assert _cli(env, "run", "stash_right", "--window-id", str(hwnd)).returncode == 0
        assert _wait(lambda: windows.frame_rect(hwnd) != original)
        assert _cli(env, "quit").returncode == 0
        app.wait(10)
        assert windows.frame_rect(hwnd).near(original, 3)          # 正常終了で必ず戻る
        data = json.loads((home / "stash.json").read_text(encoding="utf-8"))
        assert data["entries"] and data["entries"][0]["restored"] is True
        # 再起動: 前回スタッシュ中だったものは再び隠れる
        app2 = subprocess.Popen([sys.executable, "-m", "wiip"], env=env)
        assert _wait(lambda: _cli(env, "status").returncode == 0, 15)
        assert _wait(lambda: not windows.frame_rect(hwnd).near(original, 50))
        assert _cli(env, "rescue").returncode == 0                 # 常駐に頼んで全部戻す
        assert _wait(lambda: windows.frame_rect(hwnd).near(original, 3))
    finally:
        if hwnd:
            user32.PostMessageW(hwnd, 0x10, 0, 0)
        for p in (app, app2):
            if p is not None and p.poll() is None:
                p.terminate(); p.wait(5)


def test_cli_list_and_run_errors(tmp_path):
    _enable_cli(tmp_path / "h")
    env = dict(os.environ, WIIP_HOME=str(tmp_path / "h"), WIIP_NO_HELLO="1")
    app = subprocess.Popen([sys.executable, "-m", "wiip"], env=env)
    try:
        assert _wait(lambda: _cli(env, "status").returncode == 0, 15)
        r = _cli(env, "list", "actions", "--json")
        ids = {a["id"] for a in json.loads(r.stdout)}
        assert {"left_half", "maximize", "cycle:left"} <= ids
        assert _cli(env, "list", "screens").returncode == 0
        assert _cli(env, "run", "no_such_action").returncode == 1
        assert _cli(env, "url", "wiip://run/left_half").returncode == 1      # URL スキーム無効のため拒否
        assert _cli(env, "pause").returncode == 0 and _cli(env, "resume").returncode == 0
        assert _cli(env, "quit").returncode == 0
        app.wait(10)
        assert _cli(env, "status").returncode == 2
    finally:
        if app.poll() is None:
            app.terminate(); app.wait(5)


def test_drag_snap_zone_commit(tmp_path, monkeypatch):
    """ドラッグ中のカーソル位置からゾーンを判定し、離した時に配置される（OS のスナップ有効判定は偽装）。"""
    os.environ["WIIP_HOME"] = str(tmp_path / "h")
    from PySide6.QtWidgets import QApplication
    from wiip.core.geometry import Rect
    from wiip.platform import monitors, registry, windows

    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    monkeypatch.setattr(registry, "windows_snap_enabled", lambda: False)
    hwnd = _start_notepad()
    app = WiipApp(qa)
    try:
        assert hwnd
        app.drag_snap.start()
        assert app.drag_snap.status == "running"
        mon = monitors.ScreenMap.snapshot().from_hwnd(hwnd)
        work = mon.work
        monkeypatch.setattr(windows, "cursor_pos", lambda: (mon.rect.x + 1, mon.rect.center.y))
        app.drag_snap._begin(hwnd)
        app.drag_snap._tick()
        assert app.drag_snap._zone == "left" and app.drag_snap._action == "left_half"
        app.drag_snap._end(commit=True)
        end = time.time() + 3
        while time.time() < end and windows.frame_rect(hwnd) != Rect(work.x, work.y, work.w // 2, work.h):
            qa.processEvents(); time.sleep(0.02)
        assert windows.frame_rect(hwnd) == Rect(work.x, work.y, work.w // 2, work.h)
        # 画面中央ならゾーン無し → 配置されない
        before = windows.frame_rect(hwnd)
        monkeypatch.setattr(windows, "cursor_pos", lambda: (mon.rect.center.x, mon.rect.center.y))
        app.drag_snap._begin(hwnd); app.drag_snap._tick()
        assert app.drag_snap._zone is None
        app.drag_snap._end(commit=True)
        qa.processEvents(); time.sleep(0.2); qa.processEvents()
        assert windows.frame_rect(hwnd) == before
    finally:
        app.drag_snap.stop()
        app.shutdown()
        if hwnd:
            user32.PostMessageW(hwnd, 0x10, 0, 0)


# ---------------- P5: ハローの練習窓（自分のプロセスの窓を許可リストで配置対象にする） ----------------
def test_practice_window_allowlist_and_placement(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from wiip.core.geometry import Rect
    from wiip.platform import monitors, windows

    monkeypatch.setenv("WIIP_HOME", str(tmp_path / "h"))
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    from wiip.ui.hello.practice import PracticeWindow

    def pump(sec=0.3):
        end = time.time() + sec
        while time.time() < end:
            qa.processEvents(); time.sleep(0.02)

    app = WiipApp(qa, no_hello=True)
    pw = PracticeWindow(app)            # 自分が作った窓だけを操作する
    pw.show(); pump()
    hwnd = pw.hwnd()
    try:
        assert hwnd and windows.pid_of(hwnd) == os.getpid() and hwnd in windows._allowed_own
        assert hwnd not in windows.list_app_windows()          # スタッシュ・ドラッグスナップ・一覧の対象には入らない
        for _ in range(10):
            key(0x12); key(0x12, True)
            pw.activateWindow(); user32.SetForegroundWindow(hwnd)
            pump(0.4)
            if user32.GetForegroundWindow() == hwnd:
                break
        assert user32.GetForegroundWindow() == hwnd
        assert windows.foreground_window() == hwnd             # 許可リストにあるので自分の窓でも対象になる
        work = monitors.ScreenMap.snapshot().from_hwnd(hwnd).work
        assert app.engine.run("left_half", hwnd)
        pump(0.5)
        assert windows.frame_rect(hwnd) == Rect(work.x, work.y, work.w // 2, work.h)
    finally:
        pw.close(); pump()
        assert hwnd not in windows._allowed_own                 # 閉じたら許可を外す
        assert windows.foreground_window() != hwnd
        app.shutdown()
