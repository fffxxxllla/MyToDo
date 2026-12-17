"""系统托盘:常驻图标与快捷菜单。

主窗口不再占任务栏,所有入口都收在这里。菜单文案随状态实时刷新。
"""

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from . import APP_NAME
from . import autostart
from .i18n import t


class TrayIcon(QSystemTrayIcon):
    def __init__(self, window, icon: QIcon, parent=None):
        super().__init__(icon, parent)
        self._win = window
        self.setToolTip(APP_NAME)

        menu = QMenu()
        self._act_toggle = menu.addAction("", self._toggle)
        self._act_lock = menu.addAction("", window.toggle_locked)
        self._act_privacy = menu.addAction("", window.toggle_text_hidden)
        self._act_privacy.setCheckable(True)
        self._act_autohide = menu.addAction("", self._toggle_autohide)
        self._act_autohide.setCheckable(True)
        self._act_undock = menu.addAction("", window.undock)
        menu.addSeparator()
        self._act_settings = menu.addAction("", window.open_settings)
        self._act_history = menu.addAction("", window.open_history)
        menu.addSeparator()
        self._act_autostart = menu.addAction("", self._toggle_autostart)
        self._act_autostart.setCheckable(True)
        menu.addSeparator()
        menu.addAction(t("tray.quit"), window.quit_app)

        menu.aboutToShow.connect(self._refresh)
        self.setContextMenu(menu)
        self._menu = menu
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason):
        if reason in (
            QSystemTrayIcon.Trigger,
            QSystemTrayIcon.DoubleClick,
        ):
            self._toggle()

    def _toggle(self):
        if self._win.isVisible() and not self._win.is_collapsed:
            self._win.hide_to_tray()
        else:
            self._win.show_window()

    def _toggle_autohide(self, checked):
        self._win.set_auto_hide(checked)

    def _toggle_autostart(self, checked):
        try:
            autostart.set_enabled(checked)
        except OSError:
            # 写注册表失败时不改设置,菜单状态回退
            self._refresh()
            return
        self._win.settings.autostart = checked
        self._win._persist_settings()

    def _refresh(self):
        visible = self._win.isVisible() and not self._win.is_collapsed
        self._act_toggle.setText(t("tray.hide") if visible else t("tray.show"))
        self._act_lock.setText(
            t("main.lock_action_off") if self._win._locked
            else t("main.lock_action_on")
        )
        self._act_privacy.setChecked(self._win._text_hidden)
        self._act_privacy.setText(t("tray.privacy"))
        self._act_autohide.setChecked(self._win.settings.auto_hide)
        self._act_autohide.setText(t("tray.autohide"))
        self._act_undock.setText(t("main.menu_undock"))
        self._act_undock.setEnabled(self._win.dock.is_docked)
        self._act_settings.setText(t("main.settings_tooltip"))
        self._act_history.setText(t("history.title"))
        self._act_autostart.setChecked(bool(autostart.is_enabled()))
        self._act_autostart.setText(t("tray.autostart"))
        count = len(self._win.store.active_tasks())
        self.setToolTip(t("tray.tooltip", name=APP_NAME, n=count))
