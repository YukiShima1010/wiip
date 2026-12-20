"""名前付きパイプの IPC サーバー（別スレッドで受け、処理はメインスレッドへ渡す）。"""
from __future__ import annotations

import logging
import threading
from multiprocessing.connection import AuthenticationError, Client, Listener

from PySide6.QtCore import QObject, Qt, Signal, Slot

from . import protocol
from .common import load_key, pipe_address

log = logging.getLogger("wiip.ipc")
WAIT_S = 3.0


class _Pending:
    def __init__(self, cmd: str, args: dict) -> None:
        self.cmd, self.args = cmd, args
        self.reply: bytes = protocol.err("timeout", "the application did not respond")
        self.done = threading.Event()


class IpcServer(QObject):
    request = Signal(object)

    def __init__(self, handler, parent: QObject | None = None) -> None:
        """handler(cmd, args) -> bytes（メインスレッドで呼ばれる）。"""
        super().__init__(parent)
        self.handler = handler
        self._listener: Listener | None = None
        self._thread: threading.Thread | None = None
        self._stopping = False
        self.request.connect(self._on_request, Qt.QueuedConnection)

    def start(self) -> bool:
        key = load_key(create=True)
        try:
            self._listener = Listener(pipe_address(), family="AF_PIPE", authkey=key)
        except OSError:
            log.exception("ipc listen failed")
            return False
        self._stopping = False
        self._thread = threading.Thread(target=self._serve, name="wiip-ipc", daemon=True)
        self._thread.start()
        log.info("ipc listening on %s", pipe_address())
        return True

    def stop(self) -> None:
        self._stopping = True
        lis = self._listener
        if lis is None:
            return
        try:    # accept() を起こしてから閉じる
            c = Client(pipe_address(), family="AF_PIPE", authkey=load_key(False))
            c.close()
        except Exception:
            pass
        try:
            lis.close()
        except OSError:
            pass
        self._listener = None

    @Slot(object)
    def _on_request(self, p: _Pending) -> None:
        try:
            p.reply = self.handler(p.cmd, p.args)
        except Exception:
            log.exception("ipc command %s failed", p.cmd)
            p.reply = protocol.err("internal", "command failed")
        finally:
            p.done.set()

    def _serve(self) -> None:
        while not self._stopping and self._listener is not None:
            try:
                conn = self._listener.accept()
            except AuthenticationError:
                log.warning("ipc auth failed")
                continue
            except (OSError, EOFError):
                if self._stopping:
                    return
                continue
            try:
                if self._stopping:
                    return
                data = conn.recv_bytes(protocol.MAX_BYTES)
                try:
                    cmd, args = protocol.decode_request(data)
                except protocol.ProtocolError as e:
                    conn.send_bytes(protocol.err("bad_request", str(e)))
                    continue
                p = _Pending(cmd, args)
                self.request.emit(p)
                p.done.wait(WAIT_S)
                conn.send_bytes(p.reply)
            except (OSError, EOFError):
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
