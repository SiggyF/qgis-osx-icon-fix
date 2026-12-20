"""Unit tests for the qgis_osx_icon_fix plugin."""

import sys
import types
import unittest
from unittest.mock import MagicMock, patch

import PyQt6.QtCore
import PyQt6.QtGui
import PyQt6.QtWidgets


def _install_qgis_shim() -> None:
    """Expose PyQt6 and minimal qgis.core stubs when running outside QGIS."""
    if "qgis.PyQt" in sys.modules:
        return
    qgis_mod = types.ModuleType("qgis")
    pyqt_mod = types.ModuleType("qgis.PyQt")
    pyqt_mod.QtCore = PyQt6.QtCore
    pyqt_mod.QtGui = PyQt6.QtGui
    pyqt_mod.QtWidgets = PyQt6.QtWidgets

    core_mod = types.ModuleType("qgis.core")

    class _MessageLevel:
        Info = 0

    class _Qgis:
        MessageLevel = _MessageLevel

    class _QgsMessageLog:
        logMessage = MagicMock()

    core_mod.Qgis = _Qgis
    core_mod.QgsMessageLog = _QgsMessageLog

    qgis_mod.PyQt = pyqt_mod
    qgis_mod.core = core_mod
    sys.modules["qgis"] = qgis_mod
    sys.modules["qgis.PyQt"] = pyqt_mod
    sys.modules["qgis.PyQt.QtCore"] = PyQt6.QtCore
    sys.modules["qgis.PyQt.QtGui"] = PyQt6.QtGui
    sys.modules["qgis.PyQt.QtWidgets"] = PyQt6.QtWidgets
    sys.modules["qgis.core"] = core_mod


_install_qgis_shim()

from PyQt6.QtCore import QCoreApplication, QEvent, QObject, Qt, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QMainWindow, QMenu

import qgis.core
import qgis_osx_icon_fix
import qgis_osx_icon_fix.plugin as plugin_mod
from qgis_osx_icon_fix.plugin import OsxIconFixPlugin


class _FakeIface(QObject):
    initializationCompleted = pyqtSignal()

    def __init__(self, main_window: QMainWindow) -> None:
        super().__init__()
        self._main_window = main_window
        self._message_bar = MagicMock()

    def mainWindow(self) -> QMainWindow:
        return self._main_window

    def messageBar(self) -> MagicMock:
        return self._message_bar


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


if __name__ == "__main__":
    unittest.main()
