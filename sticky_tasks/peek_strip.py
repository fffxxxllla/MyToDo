"""贴边收起后露在屏幕边缘的细条:显示未完成任务数,鼠标移入展开。

独立置顶小窗口,不抢焦点、不占任务栏。左右贴边时为竖条(数字旋转 90°),
上下贴边时为横条。
"""

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .i18n import t

LENGTH = 96          # 细条长度
HOVER_DELAY_MS = 120


class PeekStrip(QWidget):
    """屏幕边缘的任务数细条。"""

    expand_requested = Signal()   # 点击/明确要求展开
    hover_requested = Signal()    # 悬停一段时间后请求展开
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal()
    context_requested = Signal(QPoint)

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._side = "right"
        self._peek = 20
        self._count = 0
        self._bg = QColor("#25262c")
        self._fg = QColor("#e9e9ef")
        self._accent = QColor("#5ea0ff")
        self._hover = False
        self._press_global = None
        self._dragging = False
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(HOVER_DELAY_MS)
        self._hover_timer.timeout.connect(self.hover_requested)
        self._apply_size()

    # ---- 外观 ----
    def set_theme(self, bg: QColor, fg: QColor, accent: QColor):
        self._bg = QColor(bg)
        self._fg = QColor(fg)
        self._accent = QColor(accent)
        self.update()

    def set_side(self, side: str):
        self._side = side if side in ("left", "right", "top", "bottom") else "right"
        self._apply_size()
        self.update()

    def set_peek_size(self, px: int):
        self._peek = max(8, min(40, int(px)))
        self._apply_size()
        self.update()

    def set_count(self, count: int):
        count = max(0, int(count))
        if count == self._count:
            return
        self._count = count
        self.setToolTip(t("peek.tooltip", n=count))
        self.update()

    @property
    def vertical(self) -> bool:
        return self._side in ("left", "right")

    def _apply_size(self):
        if self.vertical:
            self.setFixedSize(self._peek, LENGTH)
        else:
            self.setFixedSize(LENGTH, self._peek)

    def sizeHint(self) -> QSize:
        return QSize(self._peek, LENGTH) if self.vertical else QSize(LENGTH, self._peek)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = min(rect.width(), rect.height()) / 2.0
        bg = QColor(self._bg)
        bg.setAlpha(240 if self._hover else 226)
        border = QColor(self._accent)
        border.setAlpha(170 if self._hover else 90)
        p.setBrush(bg)
        p.setPen(QPen(border, 1.0))
        p.drawRoundedRect(rect, radius, radius)

        f = QFont(self.font())
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(self._fg)
        text = str(self._count)
        if self.vertical:
            # 竖条:数字旋转,从下往上读
            p.translate(rect.center())
            p.rotate(-90)
            p.drawText(
                QRectF(-rect.height() / 2, -rect.width() / 2, rect.height(), rect.width()),
                Qt.AlignCenter,
                text,
            )
        else:
            p.drawText(rect, Qt.AlignCenter, text)
        p.end()

    # ---- 交互 ----
    def enterEvent(self, event):
        super().enterEvent(event)
        self._hover = True
        self.update()
        if not self._press_global:
            self._hover_timer.start()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._hover = False
        self.update()
        self._hover_timer.stop()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self._hover_timer.stop()
        self._press_global = event.globalPosition().toPoint()
        self._dragging = False

    def mouseMoveEvent(self, event):
        if self._press_global is None:
            return
        gpos = event.globalPosition().toPoint()
        if not self._dragging:
            if (gpos - self._press_global).manhattanLength() < 12:
                return
            self._dragging = True
            self.drag_started.emit(self._press_global)
        self.drag_moved.emit(gpos)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self._dragging:
            self.drag_finished.emit()
        else:
            self.expand_requested.emit()
        self._press_global = None
        self._dragging = False

    def contextMenuEvent(self, event):
        self.context_requested.emit(event.globalPos())
