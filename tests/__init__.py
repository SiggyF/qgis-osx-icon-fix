"""Test package initialization with minimal QGIS shims for standalone runs."""

import sys
import types
from unittest.mock import MagicMock

import PyQt6.QtCore
import PyQt6.QtGui
import PyQt6.QtWidgets


def install_qgis_shim() -> None:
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


install_qgis_shim()
