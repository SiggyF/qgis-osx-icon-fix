"""Unit tests for the qgis_osx_icon_fix plugin."""

import sys
import unittest
from unittest.mock import MagicMock, patch

import qgis.core
from PyQt6.QtCore import QCoreApplication, QEvent, QObject, Qt, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QMainWindow, QMenu

import qgis_osx_icon_fix
import qgis_osx_icon_fix.plugin as plugin_mod
from qgis_osx_icon_fix.plugin import OsxIconFixPlugin


class _FakeIface(QObject):
    initializationCompleted = pyqtSignal()

    def __init__(self, main_window: QMainWindow) -> None:
        super().__init__()
        self._main_window = main_window
        self._message_bar = MagicMock()
        self.added_menu_actions: list[tuple[str, QAction]] = []
        self.removed_menu_actions: list[tuple[str, QAction]] = []

    def mainWindow(self) -> QMainWindow:
        return self._main_window

    def messageBar(self) -> MagicMock:
        return self._message_bar

    def addPluginToMenu(self, name: str, action: QAction) -> None:
        self.added_menu_actions.append((name, action))

    def removePluginMenu(self, name: str, action: QAction) -> None:
        self.removed_menu_actions.append((name, action))


class OsxIconFixPluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.main_window = QMainWindow()
        self.iface = _FakeIface(self.main_window)
        self.plugin = qgis_osx_icon_fix.classFactory(self.iface)
        qgis.core.QgsMessageLog.logMessage.reset_mock()

    def tearDown(self) -> None:
        self.plugin.unload()
        self.main_window.deleteLater()

    def test_class_factory_returns_plugin(self) -> None:
        self.assertIsInstance(self.plugin, OsxIconFixPlugin)

    def test_init_gui_fixes_existing_and_dynamic_actions_on_darwin(self) -> None:
        existing_action = QAction("Existing", self.main_window)
        existing_action.setIconVisibleInMenu(False)
        self.assertFalse(existing_action.isIconVisibleInMenu())

        with patch.object(sys, "platform", "darwin"):
            self.plugin.initGui()

        self.assertFalse(
            QCoreApplication.testAttribute(
                Qt.ApplicationAttribute.AA_DontShowIconsInMenus
            )
        )
        self.assertTrue(existing_action.isIconVisibleInMenu())

        # Dynamically added action to a menu should be fixed by ActionAdded filter.
        menu = QMenu(self.main_window)
        dynamic_action = QAction("Dynamic", menu)
        dynamic_action.setIconVisibleInMenu(False)
        menu.addAction(dynamic_action)
        self.assertTrue(dynamic_action.isIconVisibleInMenu())

        # Actions added later under main_window are fixed on initializationCompleted.
        late_action = QAction("Late", self.main_window)
        late_action.setIconVisibleInMenu(False)
        self.iface.initializationCompleted.emit()
        self.assertTrue(late_action.isIconVisibleInMenu())

    def test_show_event_on_menu_fixes_actions(self) -> None:
        with patch.object(sys, "platform", "darwin"):
            self.plugin.initGui()

        menu = QMenu(self.main_window)
        action = QAction("Shown", menu)
        menu.addAction(action)
        action.setIconVisibleInMenu(False)

        QApplication.sendEvent(menu, QEvent(QEvent.Type.Show))
        self.assertTrue(action.isIconVisibleInMenu())

    def test_unload_stops_filtering(self) -> None:
        with patch.object(sys, "platform", "darwin"):
            self.plugin.initGui()
        self.plugin.unload()

        menu = QMenu(self.main_window)
        action = QAction("AfterUnload", menu)
        action.setIconVisibleInMenu(False)
        menu.addAction(action)
        self.assertFalse(action.isIconVisibleInMenu())

    def test_non_darwin_is_noop(self) -> None:
        existing_action = QAction("Existing", self.main_window)
        existing_action.setIconVisibleInMenu(False)

        with patch.object(sys, "platform", "linux"):
            self.plugin.initGui()

        self.assertFalse(existing_action.isIconVisibleInMenu())

    def test_qt_under_6_explains_not_needed(self) -> None:
        existing_action = QAction("Existing", self.main_window)
        existing_action.setIconVisibleInMenu(False)

        with (
            patch.object(sys, "platform", "darwin"),
            patch.object(plugin_mod, "QT_VERSION", 0x050F02),
            patch.object(plugin_mod, "QT_VERSION_STR", "5.15.2"),
        ):
            self.plugin.initGui()

        self.assertFalse(existing_action.isIconVisibleInMenu())
        self.iface.messageBar().pushInfo.assert_called_once()
        title, message = self.iface.messageBar().pushInfo.call_args[0]
        self.assertEqual(title, "OSX Icon Fix")
        self.assertIn("5.15.2", message)
        self.assertIn("Qt < 6", message)
        qgis.core.QgsMessageLog.logMessage.assert_called_once()

    def test_plugin_menu_reapply_and_about(self) -> None:
        with patch.object(sys, "platform", "darwin"):
            self.plugin.initGui()

        self.assertEqual(len(self.iface.added_menu_actions), 2)
        menu_names = {name for name, _ in self.iface.added_menu_actions}
        self.assertEqual(menu_names, {"OSX Icon Fix"})

        reapply_action = self.iface.added_menu_actions[0][1]
        about_action = self.iface.added_menu_actions[1][1]

        late_action = QAction("Late", self.main_window)
        late_action.setIconVisibleInMenu(False)
        with patch.object(sys, "platform", "darwin"):
            reapply_action.trigger()
        self.assertTrue(late_action.isIconVisibleInMenu())
        self.iface.messageBar().pushInfo.assert_called()

        with patch.object(plugin_mod.QMessageBox, "about") as mock_about:
            about_action.trigger()
        mock_about.assert_called_once()
        self.assertIn(plugin_mod.ISSUE_URL, mock_about.call_args[0][2])

        self.plugin.unload()
        self.assertEqual(len(self.iface.removed_menu_actions), 2)

    def test_reapply_emits_changed_even_when_attr_already_false_and_parentless(
        self,
    ) -> None:
        QCoreApplication.setAttribute(
            Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False
        )
        menu = self.main_window.menuBar().addMenu("File")
        # Default unset (-1) action with no parent, attached only to QMenu.
        parentless_action = QAction("Open")
        menu.addAction(parentless_action)

        changed_count = 0

        def on_changed() -> None:
            nonlocal changed_count
            changed_count += 1

        parentless_action.changed.connect(on_changed)
        self.assertTrue(parentless_action.isIconVisibleInMenu())

        with patch.object(sys, "platform", "darwin"):
            self.plugin.initGui()
        self.assertEqual(changed_count, 1)

        with patch.object(sys, "platform", "darwin"):
            self.plugin.reapply_from_menu()
        self.assertGreater(changed_count, 1)
        self.assertTrue(parentless_action.isIconVisibleInMenu())


if __name__ == "__main__":
    unittest.main()
