"""单实例锁:防止多开程序导致两个实例互相覆盖数据文件。

用户再次点开程序(开始菜单/桌面快捷方式)时,通过本地套接字通知
已在运行的实例把窗口叫出来,而不是弹一个"已在运行"的提示。
"""

import os
from pathlib import Path

from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket

SHOW_MESSAGE = b"show"


def _channel_name() -> str:
    user = os.environ.get("USERNAME") or "user"
    return f"MyToDo-wakeup-{user}"


class SingleInstance:
    """进程存活期间持有锁文件;进程退出(含崩溃)后锁自动释放。"""

    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = QLockFile(str(data_dir / "app.lock"))
        self._lock.setStaleLockTime(0)  # 崩溃残留锁由 QLockFile 自动识别清理
        self._server = None
        self._name = _channel_name()

    def try_acquire(self, timeout_ms: int = 0) -> bool:
        # 0 = 不等待,拿不到立即返回;重启场景传正值等待旧进程释放锁
        return self._lock.tryLock(timeout_ms)

    def listen(self, on_show):
        """拿到锁之后开始监听唤醒请求。"""
        QLocalServer.removeServer(self._name)
        self._server = QLocalServer()
        if not self._server.listen(self._name):
            self._server = None
            return
        self._server.newConnection.connect(lambda: self._on_connection(on_show))

    def _on_connection(self, on_show):
        if self._server is None:
            return
        socket = self._server.nextPendingConnection()
        if socket is None:
            return
        socket.readyRead.connect(lambda: self._read(socket, on_show))
        socket.disconnected.connect(socket.deleteLater)

    @staticmethod
    def _read(socket, on_show):
        data = bytes(socket.readAll())
        if SHOW_MESSAGE in data:
            on_show()

    def close(self):
        if self._server is not None:
            self._server.close()
            self._server = None

    def send_show(self) -> bool:
        """通知已在运行的实例显示窗口;没有实例在听时返回 False。"""
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if not socket.waitForConnected(500):
            return False
        socket.write(SHOW_MESSAGE)
        socket.flush()
        socket.waitForBytesWritten(500)
        socket.disconnectFromServer()
        return True
