"""P2: スタッシュのデータモデル/保存、IPC プロトコル・URL、CLI、IPC 往復。"""
import json
import threading

import pytest

from wiip.core.geometry import MonitorInfo, Rect
from wiip.core.stash_model import StashEntry, hidden_rect, safe_original, shown_rect
from wiip.ipc import protocol


# ---- stash model ----
def entry(**kw):
    d = dict(hwnd=10, pid=20, exe="a.exe", title="t", original=Rect(100, 100, 800, 600), edge="left")
    d.update(kw)
    return StashEntry(**d)


def test_entry_roundtrip_drops_runtime_fields():
    e = entry(maximized=True, restored=True, hidden=Rect(1, 2, 3, 4), revealed=True)
    d = e.to_dict()
    assert "hidden" not in d and "revealed" not in d
    back = StashEntry.from_dict(json.loads(json.dumps(d)))
    assert back.original == e.original and back.maximized and back.restored and back.hidden is None


@pytest.mark.parametrize("bad", [None, {}, {"hwnd": 1}, {"hwnd": "x", "pid": 1, "exe": "a", "original": [0, 0, 1, 1], "edge": "left"},
                                 {"hwnd": 1, "pid": 1, "exe": "a", "original": [0, 0, 0, 1], "edge": "left"},
                                 {"hwnd": 1, "pid": 1, "exe": "a", "original": [0, 0, 1, 1], "edge": "top"},
                                 {"hwnd": 1, "pid": 1, "exe": "a", "original": [0, 0, 1], "edge": "left"}])
def test_entry_rejects_broken(bad):
    assert StashEntry.from_dict(bad) is None


def test_safe_original_moves_back_when_monitor_gone():
    m = MonitorInfo(0, Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040), 1.0, True)
    assert safe_original(Rect(100, 100, 400, 300), (m,)) == Rect(100, 100, 400, 300)
    far = safe_original(Rect(3000, 200, 400, 300), (m,))
    assert m.work.contains(far.center) and far.w == 400


def test_hidden_and_shown_positions():
    work = Rect(0, 0, 1920, 1040)
    f = Rect(500, 100, 800, 600)
    assert hidden_rect(f, work, "left", 12) == Rect(-788, 100, 800, 600)
    assert hidden_rect(f, work, "right", 12) == Rect(1908, 100, 800, 600)
    assert shown_rect(f, work, "left").x == 0 and shown_rect(f, work, "right").right == 1920


# ---- stash store ----
def test_store_save_load_and_broken_file(tmp_path):
    from wiip.features import stash_store
    stash_store.save([entry(), entry(hwnd=11)])
    assert [e.hwnd for e in stash_store.load()] == [10, 11]
    stash_store.stash_path().write_text("{broken", encoding="utf-8")
    assert stash_store.load() == []
    stash_store.stash_path().write_text(json.dumps({"entries": [{"nonsense": 1}, entry().to_dict()]}), encoding="utf-8")
    assert len(stash_store.load()) == 1


def test_restore_skips_dead_windows(monkeypatch):
    from wiip.features import stash_store
    from wiip.platform import windows
    monkeypatch.setattr(windows, "same_window", lambda *_: False)
    assert stash_store.restore_windows([entry()]) == 0


# ---- protocol ----
def test_request_roundtrip_and_rejections():
    assert protocol.decode_request(protocol.encode_request("run", {"action": "left_half"})) == ("run", {"action": "left_half"})
    for bad in (b"not json", b'{"v":2,"cmd":"ping"}', b'{"v":1,"cmd":"rm_rf"}', b'{"v":1,"cmd":"run","args":[]}',
                b"x" * (protocol.MAX_BYTES + 1)):
        with pytest.raises(protocol.ProtocolError):
            protocol.decode_request(bad)


@pytest.mark.parametrize("url,ok", [
    ("wiip://run/left_half", True), ("wiip://run/cycle:left?screen=1", True), ("WIIP://RUN/maximize", True),
    ("wiip://quit", False), ("wiip://run/", False), ("wiip://run/a b", False), ("wiip://run/x?screen=abc", False),
    ("wiip://run/x?screen=99", False), ("wiip://run/x?evil=1", False), ("http://run/left_half", False),
    ("wiip://other/left_half", False), ("wiip://run/../../etc", False), ("", False),
])
def test_parse_url(url, ok):
    r = protocol.parse_url(url)
    assert (r is not None) == ok
    if r:
        assert r["cmd"] == "run" and r["args"]["source"] == "url"


def test_parse_url_screen():
    assert protocol.parse_url("wiip://run/left_half?screen=2")["args"] == {"action": "left_half", "source": "url", "screen_id": 2}


# ---- CLI ----
def test_cli_usage_errors_exit_3(capsys):
    from wiip import cli
    for argv in (["list", "bogus"], ["run"], ["nope"], ["run", "x", "--window-id", "abc"]):
        with pytest.raises(SystemExit) as e:
            cli.main(argv)
        assert e.value.code == 3


def test_cli_not_running_exit_2(capsys):
    from wiip import cli
    assert cli.main(["status"]) == 2
    assert cli.main(["pause"]) == 2


def test_cli_url_rejects_bad(capsys):
    from wiip import cli
    assert cli.main(["url", "wiip://quit"]) == 3


# ---- IPC 往復（実際の名前付きパイプ）----
def test_ipc_roundtrip_in_process():
    from PySide6.QtWidgets import QApplication as QCoreApplication
    from wiip.ipc import client
    from wiip.ipc.server import IpcServer

    qa = QCoreApplication.instance() or QCoreApplication([])
    seen = []

    def handler(cmd, args):
        seen.append((cmd, args, threading.current_thread() is threading.main_thread()))
        return protocol.ok({"echo": cmd})

    srv = IpcServer(handler)
    assert srv.start()
    result = {}

    def call():
        try:
            result["r"] = client.request("ping")
            result["bad"] = client.request("list", {"kind": "x"})
        except Exception as e:      # noqa: BLE001
            result["e"] = e

    t = threading.Thread(target=call)
    t.start()
    import time
    end = time.time() + 5
    while t.is_alive() and time.time() < end:
        qa.processEvents()
        time.sleep(0.01)
    t.join(1)
    srv.stop()
    assert "e" not in result, result
    assert result["r"] == {"ok": True, "result": {"echo": "ping"}}
    assert seen[0] == ("ping", {}, True)          # ハンドラはメインスレッドで実行される


def test_ipc_wrong_key_is_rejected(tmp_path):
    from multiprocessing.connection import AuthenticationError, Client
    from PySide6.QtWidgets import QApplication as QCoreApplication
    from wiip.ipc.common import pipe_address
    from wiip.ipc.server import IpcServer

    qa = QCoreApplication.instance() or QCoreApplication([])
    srv = IpcServer(lambda c, a: protocol.ok(1))
    assert srv.start()
    res = {}

    def call():
        try:
            Client(pipe_address(), family="AF_PIPE", authkey=b"wrong-key-wrong-key-wrong-key-00")
            res["connected"] = True
        except (AuthenticationError, OSError, EOFError) as e:
            res["rejected"] = type(e).__name__

    t = threading.Thread(target=call)
    t.start()
    import time
    end = time.time() + 5
    while t.is_alive() and time.time() < end:
        qa.processEvents()
        time.sleep(0.01)
    srv.stop()
    assert "connected" not in res and "rejected" in res
