"""enum_to_int turns Qt enum values into plain ints on PyQt5 and PyQt6."""

import enum

from qgis.PyQt.QtCore import Qt

from midvatten.tools.utils.qt_enum import enum_to_int


class _Pyqt6StyleArea(enum.Flag):
    """PyQt6 Qt enums are enum.Flag/Enum members: int() raises on them."""

    LEFT = 0x1
    RIGHT = 0x2


def test_pyqt6_style_enum_member():
    assert enum_to_int(_Pyqt6StyleArea.RIGHT) == 2
    assert type(enum_to_int(_Pyqt6StyleArea.RIGHT)) is int


def test_installed_qt_dock_widget_area():
    assert enum_to_int(Qt.DockWidgetArea.RightDockWidgetArea) == 2
    assert type(enum_to_int(Qt.DockWidgetArea.RightDockWidgetArea)) is int


def test_plain_int():
    assert enum_to_int(8) == 8


def _stub_dock(area):
    from types import SimpleNamespace
    from unittest import mock

    return SimpleNamespace(
        parent=mock.Mock(**{"dockWidgetArea.return_value": area}),
        ms=SimpleNamespace(settingsdict={}, save_settings=mock.Mock()),
    )


def test_sectionplot_set_location_stores_int_for_pyqt6_enum():
    from midvatten.tools.sectionplot._sectionplot import SectionPlot

    stub = _stub_dock(_Pyqt6StyleArea.RIGHT)
    SectionPlot.set_location(stub)
    assert stub.ms.settingsdict["secplotlocation"] == 2
    assert type(stub.ms.settingsdict["secplotlocation"]) is int


def test_settingsdialog_set_location_stores_int_for_pyqt6_enum():
    from midvatten.midvsettingsdialog import MidvattenSettingsDock

    stub = _stub_dock(_Pyqt6StyleArea.RIGHT)
    MidvattenSettingsDock.set_location(stub)
    assert stub.ms.settingsdict["settingslocation"] == 2
    assert type(stub.ms.settingsdict["settingslocation"]) is int
    stub.ms.save_settings.assert_called_once_with("settingslocation")


def test_set_location_round_trip_with_real_dock():
    """Runs on the installed Qt (PyQt5 under QGIS 3, PyQt6 under QGIS 4)."""
    from types import SimpleNamespace
    from unittest import mock

    from qgis.PyQt.QtWidgets import QDockWidget, QMainWindow

    from midvatten.midvsettingsdialog import MidvattenSettingsDock
    from midvatten.tools.sectionplot._sectionplot import SectionPlot

    for set_location, key in (
        (SectionPlot.set_location, "secplotlocation"),
        (MidvattenSettingsDock.set_location, "settingslocation"),
    ):
        for area in (
            Qt.DockWidgetArea.LeftDockWidgetArea,
            Qt.DockWidgetArea.BottomDockWidgetArea,
        ):
            main_window = QMainWindow()
            dock = QDockWidget()
            main_window.addDockWidget(area, dock)
            dock.parent = main_window
            dock.ms = SimpleNamespace(settingsdict={}, save_settings=mock.Mock())

            set_location(dock)

            stored = dock.ms.settingsdict[key]
            assert type(stored) is int
            assert Qt.DockWidgetArea(stored) == area
            main_window.deleteLater()
