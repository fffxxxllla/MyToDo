"""贴边吸附与自动收起。

三种状态:
- 自由悬浮(dock_side 为空):与原来完全一致
- 贴边展开:窗口贴住屏幕某条边
- 贴边收起:窗口滑到屏幕外,边缘只留一条显示任务数的细条

收起后鼠标进入细条(或边缘热区)再滑回来。窗口隐藏/显示、显示器增删、
设置变更都由这里统一处理。
"""

from PySide6.QtCore import (
    QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QRect, QTimer, Qt,
)
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QMenu

from .i18n import t
from .peek_strip import PeekStrip

SIDES = ("left", "right", "top", "bottom")
SNAP_DIST = 30          # 可见面板离屏幕边多少像素内算吸附(留出透明外边距)
ANIM_MS = 180           # 滑入/滑出动画时长
OFFSCREEN = 2           # 收起时窗口完全移到屏幕外的距离
POLL_MS = 90            # 光标轮询间隔(收起态 enterEvent 不可靠)
EDGE_EXIT_PX = 2        # 光标贴到吸附边这几像素内算"已经离开窗口"


class EdgeDock(QObject):
    """管理主窗口的贴边与收起状态。"""

    def __init__(self, window):
        super().__init__(window)
        self.win = window
        self._collapsed = False
        self._target_collapsed = False
        self._drag_active = False
        self._drag_offset = QPoint()
        self._anchor_guard = False
        self._topmost_before = False
        # 收起瞬间细条正好出现在光标下时,先不展开,等光标离开再重新武装
        self._expand_armed = True

        self.strip = PeekStrip()
        self.strip.expand_requested.connect(self.expand)
        self.strip.hover_requested.connect(self._on_strip_hover)
        self.strip.drag_started.connect(self._begin_drag)
        self.strip.drag_moved.connect(self._drag_move)
        self.strip.drag_finished.connect(self._end_drag)
        self.strip.context_requested.connect(self._show_strip_menu)

        self._anim = QPropertyAnimation(window, b"pos", self)
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.collapse)

        self._hover_timer = QTimer(self)
        self._hover_timer.setInterval(POLL_MS)
        self._hover_timer.timeout.connect(self._poll_cursor)

        window.installEventFilter(self)
        app = QApplication.instance()
        if app is not None:
            app.screenAdded.connect(lambda _screen: self.reanchor())
            app.screenRemoved.connect(lambda _screen: self.reanchor())

    # ---- 状态查询 ----
    @property
    def side(self) -> str:
        side = self.win.settings.dock_side
        return side if side in SIDES else ""

    @property
    def is_docked(self) -> bool:
        return bool(self.side)

    @property
    def is_collapsed(self) -> bool:
        return self._collapsed

    # ---- 启动与设置 ----
    def start(self):
        """窗口首次显示后调用:按持久化设置贴边并开始轮询。"""
        self._sync_from_settings()
        if self.is_docked:
            self._snap(expanded=True)
            self._start_timers()

    def apply_settings(self):
        """设置窗口改动后调用。"""
        self._sync_from_settings()
        if self.is_docked:
            if not self.win.isVisible():
                return
            screen = self._screen()
            if screen is not None:
                self.win.settings.dock_screen = screen.name()
            self.win._apply_topmost_native(True)
            if not self.win.settings.auto_hide:
                # 关掉自动隐藏:立刻展开,不再轮询
                if self._collapsed:
                    self.expand()
                else:
                    self._snap(expanded=True)
                return
            self._snap(expanded=not self._collapsed)
            self._start_timers()
        else:
            self._stop_timers()
            self.strip.hide()
            self.win._apply_topmost_native(self.win._always_on_top)
            if self._collapsed:
                # 收起态下改成自由悬浮:先放回屏幕里,否则窗口留在屏幕外
                self._collapsed = False
                self._restore_free_position()
                self.win.show()
                self.win.raise_()

    def _restore_free_position(self):
        """解除贴边时把窗口放回屏幕内(优先上次保存的位置)。"""
        area = self._area()
        if area is None:
            return
        w = min(
            self.win.settings.window_width or self.win.width(), area.width(),
        )
        h = min(
            self.win.settings.window_height or self.win.height(), area.height(),
        )
        x = self.win.settings.window_x
        y = self.win.settings.window_y
        if x is None or y is None:
            x = area.center().x() - w // 2
            y = area.center().y() - h // 2
        x = min(max(x, area.left()), max(area.left(), area.right() - w + 1))
        y = min(max(y, area.top()), max(area.top(), area.bottom() - h + 1))
        self.win.setGeometry(x, y, w, h)

    def _sync_from_settings(self):
        settings = self.win.settings
        self.strip.set_peek_size(settings.peek_size)
        self.strip.set_side(self.side or "right")
        self._hide_timer.setInterval(settings.hide_delay_ms)
        self.strip.set_theme(
            self.win.theme.bg_color,
            self.win.theme.text_color,
            self.win.theme.accent_color,
        )
        self.strip.set_count(len(self.win.store.active_tasks()))

    def set_side(self, side: str):
        """由拖动吸附或设置窗口调用。"""
        side = side if side in SIDES else ""
        settings = self.win.settings
        if side:
            if not settings.dock_side:
                self._topmost_before = self.win._always_on_top
            settings.dock_side = side
            screen = self._screen()
            settings.dock_screen = screen.name() if screen is not None else ""
            self.win._persist_settings()
            self._collapsed = False
            self.strip.set_side(side)
            self._sync_from_settings()
            self._snap(expanded=True)
            self._start_timers()
            self.win._apply_topmost_native(True)
        else:
            self.undock()

    def undock(self):
        """解除贴边,回到自由悬浮。"""
        settings = self.win.settings
        if not settings.dock_side and not self.strip.isVisible():
            return
        self._hide_timer.stop()
        self._hover_timer.stop()
        self.strip.hide()
        self._anim.stop()
        if self._collapsed:
            self._collapsed = False
            self.win.move(self._expanded_pos())
            self.win.show()
        settings.dock_side = ""
        settings.dock_screen = ""
        self.win._persist_settings()
        self.win._apply_topmost_native(self.win._always_on_top)
        self.win.raise_()

    def update_count(self, count: int):
        self.strip.set_count(count)

    def refresh_theme(self):
        self.strip.set_theme(
            self.win.theme.bg_color,
            self.win.theme.text_color,
            self.win.theme.accent_color,
        )

    # ---- 收起 / 展开 ----
    def collapse(self):
        if not self.is_docked or self._collapsed or self._drag_active:
            return
        if not self.win.isVisible() or not self.win.settings.auto_hide:
            return
        if self._should_hold():
            return
        self._hide_timer.stop()
        self._target_collapsed = True
        self._animate_to(self._collapsed_pos())

    def expand(self):
        self._hide_timer.stop()
        if not self.is_docked:
            self.win.show_window()
            return
        self._target_collapsed = False
        self._collapsed = False
        if not self.win.isVisible():
            self.win.move(self._collapsed_pos())
            self.win.show()
        self.win.raise_()
        self._animate_to(self._expanded_pos())
        # 展开后必须保证轮询在跑,否则从托盘唤回后就再也不会自动收起
        self._start_timers()

    def toggle(self):
        if self._collapsed:
            self.expand()
        else:
            self.collapse()

    def on_enter(self):
        self._hide_timer.stop()

    def on_leave(self):
        if not self.is_docked or not self.win.settings.auto_hide:
            return
        if self._should_hold():
            return
        if self.win.isVisible() and not self._collapsed:
            self._hide_timer.start()

    # ---- 托盘显隐 ----
    def on_window_shown(self):
        if not self.is_docked:
            return
        self.expand()
        self._start_timers()
        self.win._apply_topmost_native(True)

    def on_window_hidden(self):
        self._hide_timer.stop()
        self._hover_timer.stop()
        self.strip.hide()

    # ---- 拖动 ----
    def snap_after_drag(self):
        """拖动松手时判断是否吸附到最近的屏幕边。

        以可见面板(不含 8px 透明外边距)到屏幕边的距离为准,
        并且"推到屏幕外"也算 0 距离,避免拖过头反而不吸附。
        """
        screen = self._screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        visible = self._visible_rect()
        distances = {
            "left": max(0, visible.left() - area.left()),
            "right": max(0, area.right() - visible.right()),
            "top": max(0, visible.top() - area.top()),
            "bottom": max(0, area.bottom() - visible.bottom()),
        }
        side, dist = min(distances.items(), key=lambda item: item[1])
        if dist <= SNAP_DIST:
            self.win.settings.dock_screen = screen.name()
            self.set_side(side)
        elif self.is_docked:
            self.undock()
        else:
            self._clamp_into_screen(area)

    def _margin(self) -> int:
        """窗口外框到可见面板的距离(透明外边距,通常 8px)。"""
        try:
            visible = self.win.container.mapToGlobal(QPoint(0, 0))
            return max(0, visible.x() - self.win.frameGeometry().x())
        except (AttributeError, RuntimeError):
            return 8

    def _visible_rect(self) -> QRect:
        container = self.win.container
        return QRect(container.mapToGlobal(QPoint(0, 0)), container.size())

    def _clamp_into_screen(self, area):
        g = self.win.frameGeometry()
        x = min(max(g.left(), area.left()), area.right() - g.width() + 1)
        y = min(max(g.top(), area.top()), area.bottom() - g.height() + 1)
        if x != g.left() or y != g.top():
            self.win.move(x, y)

    # ---- 动画与几何 ----
    def _animate_to(self, pos: QPoint):
        if self.win.pos() == pos:
            self._on_anim_finished()
            return
        self._anim.stop()
        self._anim.setStartValue(self.win.pos())
        self._anim.setEndValue(pos)
        self._anim.start()

    def _on_anim_finished(self):
        if self._target_collapsed:
            self._collapsed = True
            self._position_strip()
            self.strip.show()
            self.win.hide()
            # 光标若正好停在屏幕边缘(收起前从边上离开的),细条会出现在
            # 光标下;此时必须等光标先离开,否则会立刻弹回去,看起来像没缩进去
            self._expand_armed = not self._hot_rect().contains(QCursor.pos())
        else:
            self._collapsed = False
            self.strip.hide()
            self.win.raise_()
            if self.is_docked:
                self.win._apply_topmost_native(True)

    def _hot_rect(self, pad: int = 10) -> QRect:
        # 用细条自己记录的位置/尺寸,不依赖 frameGeometry
        # (窗口刚 show 出来时 frameGeometry 可能还没同步)
        return QRect(self.strip.pos(), self.strip.size()).adjusted(-pad, -pad, pad, pad)

    def _on_strip_hover(self):
        if self._expand_armed:
            self.expand()

    def _snap(self, expanded: bool):
        if not self.is_docked:
            return
        area = self._area()
        if area is None:
            return
        width = min(self.win.width(), area.width())
        height = min(self.win.height(), area.height())
        if width != self.win.width() or height != self.win.height():
            self.win.resize(width, height)
        self.win.move(self._expanded_pos() if expanded else self._collapsed_pos())
        self._position_strip()

    def _screen(self):
        name = self.win.settings.dock_screen
        screens = QApplication.screens()
        if name:
            for screen in screens:
                if screen.name() == name:
                    return screen
        screen = QApplication.screenAt(self.win.frameGeometry().center())
        return screen or QApplication.primaryScreen()

    def _area(self):
        screen = self._screen()
        return screen.availableGeometry() if screen is not None else None

    def _expanded_pos(self) -> QPoint:
        area = self._area()
        g = self.win.frameGeometry()
        if area is None:
            return g.topLeft()
        w, h = g.width(), g.height()
        side = self.side
        m = self._margin()
        y = min(max(g.y(), area.top()), max(area.top(), area.bottom() - h + 1))
        x = min(max(g.x(), area.left()), max(area.left(), area.right() - w + 1))
        if side == "left":
            return QPoint(area.left() - m, y)
        if side == "right":
            return QPoint(area.right() + 1 - w + m, y)
        if side == "top":
            return QPoint(x, area.top() - m)
        return QPoint(x, area.bottom() + 1 - h + m)

    def _collapsed_pos(self) -> QPoint:
        area = self._area()
        g = self.win.frameGeometry()
        if area is None:
            return g.topLeft()
        w, h = g.width(), g.height()
        side = self.side
        if side == "left":
            return QPoint(area.left() - w - OFFSCREEN, g.y())
        if side == "right":
            return QPoint(area.right() + 1 + OFFSCREEN, g.y())
        if side == "top":
            return QPoint(g.x(), area.top() - h - OFFSCREEN)
        return QPoint(g.x(), area.bottom() + 1 + OFFSCREEN)

    def _position_strip(self):
        if not self.is_docked:
            self.strip.hide()
            return
        area = self._area()
        if area is None:
            return
        sw, sh = self.strip.width(), self.strip.height()
        g = self.win.frameGeometry()
        if self.side == "left":
            x, y = area.left(), g.center().y() - sh // 2
        elif self.side == "right":
            x, y = area.right() - sw + 1, g.center().y() - sh // 2
        elif self.side == "top":
            x, y = g.center().x() - sw // 2, area.top()
        else:
            x, y = g.center().x() - sw // 2, area.bottom() - sh + 1
        x = min(max(x, area.left()), max(area.left(), area.right() - sw + 1))
        y = min(max(y, area.top()), max(area.top(), area.bottom() - sh + 1))
        self.strip.move(x, y)

    def reanchor(self):
        if not self.is_docked:
            return
        self._sync_from_settings()
        if self.win.isVisible():
            self.win.move(self._collapsed_pos() if self._collapsed else self._expanded_pos())
        self._position_strip()

    # ---- 内部 ----
    def _start_timers(self):
        self._hide_timer.setInterval(self.win.settings.hide_delay_ms)
        if not self._hover_timer.isActive():
            self._hover_timer.start()

    def _stop_timers(self):
        self._hide_timer.stop()
        self._hover_timer.stop()

    def _clear_stale_drag(self):
        """鼠标已经松开但拖拽状态没清掉时强制复位。

        松手事件偶尔会丢(比如拖到屏幕外、被别的窗口抢走),
        一旦 _drag_pos 一直留着,_should_hold 就会永远返回 True,
        窗口从此再也不收起。
        """
        if QApplication.mouseButtons() & Qt.LeftButton:
            return
        if self.win._drag_pos is not None:
            self.win._drag_pos = None
        if self.win._resize_dir is not None:
            self.win._resize_dir = None

    def _should_hold(self):
        """设置/历史窗口开着或正在拖拽缩放时先不收起。"""
        self._clear_stale_drag()
        app = QApplication.instance()
        if app is not None and app.activeModalWidget() is not None:
            return True
        for name in ("_settings_win", "_history_win"):
            win = getattr(self.win, name, None)
            if win is not None and win.isVisible():
                return True
        return self.win._drag_pos is not None or self.win._resize_dir is not None

    def _poll_cursor(self):
        if not self.is_docked:
            return
        cursor = QCursor.pos()
        if self._collapsed:
            if not self.strip.isVisible():
                return
            if not self._hot_rect().contains(cursor):
                # 光标离开边缘才算"重新武装",之后再次移入才展开
                self._expand_armed = True
                return
            if self._expand_armed:
                self.expand()
            return
        if not self.win.isVisible() or self._drag_active:
            return
        if self._anim.state() == QPropertyAnimation.State.Running:
            return
        if self._should_hold():
            self._hide_timer.stop()
            return
        if self._cursor_over_window(cursor):
            self._hide_timer.stop()
        elif self.win.settings.auto_hide and not self._hide_timer.isActive():
            self._hide_timer.start()

    def _cursor_over_window(self, cursor: QPoint) -> bool:
        """光标是否还算"在窗口上"。

        贴边时窗口外框会越过屏幕边(透明外边距),光标顶到屏幕边其实
        仍然落在窗口矩形里,会导致永远不收起;所以贴着吸附边那几像素
        直接算离开,用户把鼠标甩到屏幕边就等于收起。
        """
        if self.is_docked:
            area = self._area()
            if area is not None:
                side = self.side
                if side == "right" and cursor.x() >= area.right() - EDGE_EXIT_PX:
                    return False
                if side == "left" and cursor.x() <= area.left() + EDGE_EXIT_PX - 1:
                    return False
                if side == "bottom" and cursor.y() >= area.bottom() - EDGE_EXIT_PX:
                    return False
                if side == "top" and cursor.y() <= area.top() + EDGE_EXIT_PX - 1:
                    return False
        return self.win.frameGeometry().adjusted(-1, -1, 1, 1).contains(cursor)

    # ---- 细条拖动:拖出来即解除贴边 ----
    def _begin_drag(self, press: QPoint):
        self._drag_active = True
        self._hide_timer.stop()
        self._anim.stop()
        if self._collapsed:
            self._collapsed = False
            self.win.move(self._expanded_pos())
            self.win.show()
        self.strip.hide()
        self._drag_offset = QPoint(self.win.width() // 2, 36)
        self.win.raise_()

    def _drag_move(self, gpos: QPoint):
        if self._drag_active:
            self.win.move(gpos - self._drag_offset)

    def _end_drag(self):
        if not self._drag_active:
            return
        self._drag_active = False
        self.snap_after_drag()

    # ---- 细条右键菜单 ----
    def _show_strip_menu(self, global_pos: QPoint):
        menu = QMenu()
        menu.addAction(t("tray.show"), self.win.show_window)
        menu.addAction(t("main.menu_undock"), self.undock)
        menu.addSeparator()
        menu.addAction(t("tray.quit"), self.win.quit_app)
        menu.exec(global_pos)

    # ---- 窗口尺寸变化时保持贴边 ----
    def eventFilter(self, obj, event):
        if (
            obj is self.win
            and event.type() == QEvent.Resize
            and self.is_docked
            and not self._anchor_guard
        ):
            self._anchor_guard = True
            try:
                if not self._drag_active:
                    self.win.move(
                        self._collapsed_pos() if self._collapsed else self._expanded_pos()
                    )
                    self._position_strip()
            finally:
                self._anchor_guard = False
        return False
