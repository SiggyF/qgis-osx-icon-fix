"""QGIS plugin that restores menu icons on macOS (QGIS issue #64829)."""

import sys

from qgis.PyQt.QtCore import (
    QT_VERSION,
    QT_VERSION_STR,
    QCoreApplication,
    QEvent,
    QObject,
    Qt,
)
from qgis.PyQt.QtGui import QAction, QActionEvent
from qgis.PyQt.QtWidgets import QApplication, QMenu

QT6_MIN_VERSION = 0x060000


def _ensure_action_icon_visible(action: QAction) -> bool:
    """Ensure a QAction displays its icon in menus.

    Returns True if the action's visibility flag was updated.
    """
    if action.isIconVisibleInMenu():
        return False
    action.setIconVisibleInMenu(True)
    return True


def fix_widget_actions(root: QObject) -> int:
    """Enable menu icons for all QAction children under a QObject.

    Returns the number of actions updated.
    """
    return sum(
        _ensure_action_icon_visible(action) for action in root.findChildren(QAction)
    )


class _MenuIconEventFilter(QObject):
    """Event filter that enables menu icons for dynamically added actions."""

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        event_type = event.type()
        if event_type == QEvent.Type.ActionAdded and isinstance(event, QActionEvent):
            action = event.action()
            if action is not None:
                _ensure_action_icon_visible(action)
        elif event_type == QEvent.Type.Show and isinstance(obj, QMenu):
            for action in obj.actions():
                _ensure_action_icon_visible(action)
        return False


class OsxIconFixPlugin:
    """Workaround plugin for missing menu icons on macOS (QGIS #64829)."""

    def __init__(self, iface) -> None:
        self.iface = iface
        self._event_filter: _MenuIconEventFilter | None = None
        self._connected_init = False

    def _notify_not_needed(self, reason: str) -> None:
        """Inform the user why the plugin is inactive."""
        message_bar = self.iface.messageBar() if self.iface is not None else None
        if message_bar is not None:
            message_bar.pushInfo("OSX Icon Fix", reason)

        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(reason, "OSX Icon Fix", Qgis.MessageLevel.Info)

    def initGui(self) -> None:
        """Apply the macOS Qt 6 menu icon workaround and watch for new actions."""
        if sys.platform != "darwin":
            return

        if QT_VERSION < QT6_MIN_VERSION:
            self._notify_not_needed(
                f"Not needed on Qt {QT_VERSION_STR} (Qt < 6): "
                "menu icons are only hidden by default on macOS in Qt 6+."
            )
            return

        QCoreApplication.setAttribute(
            Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False
        )
        self.fix_all_actions()

        if self._event_filter is None:
            app = QApplication.instance()
            if app is not None:
                self._event_filter = _MenuIconEventFilter(app)
                app.installEventFilter(self._event_filter)

        if not self._connected_init and self.iface is not None:
            init_signal = getattr(self.iface, "initializationCompleted", None)
            if init_signal is not None:
                init_signal.connect(self.fix_all_actions)
                self._connected_init = True

    def fix_all_actions(self) -> int:
        """Enable menu icons for all existing QActions in the application."""
        updated = 0
        main_window = self.iface.mainWindow() if self.iface is not None else None
        if main_window is not None:
            updated += fix_widget_actions(main_window)

        app = QApplication.instance()
        if app is not None:
            updated += fix_widget_actions(app)
            for widget in app.topLevelWidgets():
                if widget is not main_window:
                    updated += fix_widget_actions(widget)

        return updated

    def unload(self) -> None:
        """Remove the event filter and disconnect signals on plugin unload."""
        if self._connected_init and self.iface is not None:
            init_signal = getattr(self.iface, "initializationCompleted", None)
            if init_signal is not None:
                init_signal.disconnect(self.fix_all_actions)
            self._connected_init = False

        if self._event_filter is not None:
            app = QApplication.instance()
            if app is not None:
                app.removeEventFilter(self._event_filter)
            self._event_filter.deleteLater()
            self._event_filter = None
