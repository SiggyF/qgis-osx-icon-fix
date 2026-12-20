"""QGIS plugin that restores menu icons on macOS (QGIS issue #64829)."""

import sys
from pathlib import Path

from qgis.PyQt.QtCore import (
    QT_VERSION,
    QT_VERSION_STR,
    QCoreApplication,
    QEvent,
    QObject,
    Qt,
)
from qgis.PyQt.QtGui import QAction, QActionEvent, QIcon
from qgis.PyQt.QtWidgets import QApplication, QMenu, QMessageBox

QT6_MIN_VERSION = 0x060000
PLUGIN_MENU_NAME = "OSX Icon Fix"
ISSUE_URL = "https://github.com/qgis/QGIS/issues/64829"
REPO_URL = "https://github.com/SiggyF/qgis-osx-icon-fix"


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
        self._menu_actions: list[QAction] = []

    def _push_info(self, message: str) -> None:
        """Display an informational message in the QGIS message bar."""
        message_bar = self.iface.messageBar() if self.iface is not None else None
        if message_bar is not None:
            message_bar.pushInfo(PLUGIN_MENU_NAME, message)

    def _notify_not_needed(self, reason: str) -> None:
        """Inform the user why the plugin is inactive."""
        self._push_info(reason)

        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(reason, PLUGIN_MENU_NAME, Qgis.MessageLevel.Info)

    def _add_plugin_menu(self) -> None:
        """Register Re-apply and About actions under Plugins -> OSX Icon Fix."""
        if self.iface is None:
            return

        icon_path = Path(__file__).resolve().parent / "icon.png"
        icon = QIcon(str(icon_path)) if icon_path.is_file() else QIcon()
        parent = self.iface.mainWindow()

        reapply_action = QAction(icon, "Re-apply Menu Icon Fix", parent)
        reapply_action.triggered.connect(self.reapply_from_menu)

        about_action = QAction(icon, "About OSX Icon Fix", parent)
        about_action.triggered.connect(self.show_about)

        for action in (reapply_action, about_action):
            self.iface.addPluginToMenu(PLUGIN_MENU_NAME, action)
            self._menu_actions.append(action)

    def initGui(self) -> None:
        """Apply the macOS Qt 6 menu icon workaround and watch for new actions."""
        self._add_plugin_menu()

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

    def reapply_from_menu(self) -> None:
        """Re-apply the menu icon fix on demand from the Plugins menu."""
        if sys.platform != "darwin":
            self._push_info("Menu icon workaround is only needed on macOS.")
            return

        if QT_VERSION < QT6_MIN_VERSION:
            self._push_info(
                f"Not needed on Qt {QT_VERSION_STR} (Qt < 6): "
                "menu icons are only hidden by default on macOS in Qt 6+."
            )
            return

        QCoreApplication.setAttribute(
            Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False
        )
        updated = self.fix_all_actions()
        if updated:
            self._push_info(f"Updated {updated} menu action(s).")
        else:
            self._push_info("All menu action icons are already enabled.")

    def show_about(self) -> None:
        """Show the About dialog with a link to the upstream QGIS issue."""
        parent = self.iface.mainWindow() if self.iface is not None else None
        QMessageBox.about(
            parent,
            "About OSX Icon Fix",
            (
                "<p><b>OSX Icon Fix</b></p>"
                "<p>Restores missing menu icons on macOS in Qt 6+ by disabling "
                "<code>AA_DontShowIconsInMenus</code> and enabling "
                "<code>QAction.setIconVisibleInMenu(True)</code>.</p>"
                f'<p>Upstream issue: <a href="{ISSUE_URL}">qgis/QGIS#64829</a><br>'
                f'Repository: <a href="{REPO_URL}">SiggyF/qgis-osx-icon-fix</a></p>'
                "<p>Created with the use of Gemini.</p>"
            ),
        )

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
        """Remove menu entries, event filter, and signal connections on unload."""
        if self.iface is not None:
            for action in self._menu_actions:
                self.iface.removePluginMenu(PLUGIN_MENU_NAME, action)
                action.deleteLater()
        self._menu_actions.clear()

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
