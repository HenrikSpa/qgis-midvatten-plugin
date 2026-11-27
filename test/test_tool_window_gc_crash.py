"""Regression test: a tool window opened by the plugin must keep its Python
side alive while Qt still shows it.

In QGIS, ``iface.mainWindow()`` returns a wrapper that nothing in Python
holds, and ``_dispatch`` dropped its ``tool`` reference after ``show()`` for
non-persistent tools. A garbage collection then freed the dialog's Python
objects (and the lambdas connected to its comboboxes) while the C++ widgets
stayed on screen; the next combobox change crashed QGIS with an access
violation in ``import_fieldlogger.py`` ``<lambda>``.

A segfault would kill pytest, so the scenario runs in a child process.
"""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

CHILD_SCRIPT = textwrap.dedent(
    """
    import gc
    import os
    import sys
    from datetime import datetime
    from unittest import mock

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from qgis.core import QgsApplication

    app = QgsApplication([], True)
    app.initQgis()
    from qgis.PyQt import QtCore, QtWidgets, sip

    import midvatten_plugin
    from midvatten.tools import import_fieldlogger as fl

    fl.defs.get_last_used_quality_instruments = lambda: {
        "p1": {"st": [("p1", "u", "ins", "st", "2020")]}
    }
    fl.defs.w_flow_flowtypes_units = lambda: {"Aveflow": [("m3/s",)]}
    fl.defs.staff_list = lambda: (True, ["st"])
    fl.message_utils.MessagebarAndLog = mock.MagicMock()
    fl.common_utils.get_stored_settings = lambda ms, key: []
    observations = [
        {
            "obsid": "a",
            "sublocation": "a.1",
            "parametername": f"q.par{i:02d}.u",
            "value": "1",
            "date_time": datetime(2020, 1, 1),
        }
        for i in range(10)
    ]
    fl.FieldloggerImport.select_file_and_parse_rows = staticmethod(
        lambda parser: [dict(o) for o in observations]
    )

    # Like QGIS: the main window lives in C++ and no Python object holds
    # its wrapper; iface.mainWindow() hands out a fresh one each call.
    main = QtWidgets.QMainWindow()
    main.setObjectName("FAKE_QGIS_MAIN")
    sip.transferto(main, None)
    del main

    def main_window():
        return [
            w for w in app.topLevelWidgets() if w.objectName() == "FAKE_QGIS_MAIN"
        ][0]

    iface = mock.MagicMock()
    iface.mainWindow.side_effect = main_window
    ms = mock.MagicMock()
    ms.settingsdict = {}

    plugin = midvatten_plugin.Midvatten.__new__(midvatten_plugin.Midvatten)
    plugin.iface = iface
    plugin.ms = ms
    plugin._open_tools = {}
    plugin._live_tools = set()
    spec = midvatten_plugin.ActionSpec(
        id="import_fieldlogger",
        label="",
        icon="",
        menu="import",
        tool_class=fl.FieldloggerImport,
        needs_db=False,
    )
    plugin._dispatch(spec)

    gc.collect()
    gc.collect()
    method_combos = [
        c
        for c in main_window().findChildren(QtWidgets.QComboBox)
        if not c.isEditable() and c.findText("w_qual_field") != -1
    ]
    assert method_combos, "dialog widgets not found"
    for combo in method_combos:
        combo.setCurrentIndex(combo.findText("w_qual_field"))
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        gc.collect()
    # Closing the window (WA_DeleteOnClose) releases the held reference.
    (tool,) = plugin._live_tools
    tool.close()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    assert not plugin._live_tools, "closed tool still held"
    print("CHILD_OK", flush=True)
    """
)


STRATIGRAPHY_CHILD_SCRIPT = textwrap.dedent(
    """
    import gc
    import os
    from unittest import mock

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from qgis.core import QgsApplication

    app = QgsApplication([], True)
    app.initQgis()
    from qgis.PyQt import QtCore, QtWidgets, sip

    import midvatten_plugin
    from midvatten.tools import stratigraphy as st

    st.defs.stratigraphy_table = lambda: "stratigraphy"
    st.defs.geocolorsymbols = lambda: {}
    st.defs.hydrocolors = lambda: {}
    st.SurveyStore = mock.MagicMock()
    st.SurveyStore.return_value.get_data.return_value = {}

    main = QtWidgets.QMainWindow()
    main.setObjectName("FAKE_QGIS_MAIN")
    sip.transferto(main, None)
    del main

    def main_window():
        return [
            w for w in app.topLevelWidgets() if w.objectName() == "FAKE_QGIS_MAIN"
        ][0]

    iface = mock.MagicMock()
    iface.mainWindow.side_effect = main_window
    iface.activeLayer.return_value.selectedFeatureIds.return_value = [1]

    plugin = midvatten_plugin.Midvatten.__new__(midvatten_plugin.Midvatten)
    plugin.iface = iface
    plugin.ms = mock.MagicMock()
    plugin._open_tools = {}
    plugin._live_tools = set()
    spec = midvatten_plugin.ActionSpec(
        id="plot_stratigraphy",
        label="",
        icon="",
        menu="plot",
        tool_class=st.Stratigraphy,
        needs_db=False,
    )
    plugin._dispatch(spec)

    def visible_surveys():
        return [
            w
            for w in QtWidgets.QApplication.allWidgets()
            if isinstance(w, st.SurveyDialog) and w.isVisible()
        ]

    assert visible_surveys(), "survey dialog not shown"
    gc.collect()
    gc.collect()
    app.processEvents()
    surveys = visible_surveys()
    assert surveys, "survey dialog vanished after garbage collection"
    # Its signals still reach live Python slots.
    surveys[0].rad_hydro.setChecked(True)
    surveys[0].close()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    assert not plugin._live_tools, "closed survey dialog still held"
    print("CHILD_OK", flush=True)
    """
)


def _run_child(tmp_path, child_script: str) -> None:
    script = tmp_path / "child.py"
    script.write_text(child_script)
    env = dict(os.environ)
    env.pop("SESSION_MANAGER", None)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO_ROOT / "_pkgroot"), str(REPO_ROOT), env.get("PYTHONPATH", "")]
    )
    result = subprocess.run(
        [sys.executable, "-X", "faulthandler", str(script)],
        capture_output=True,
        text=True,
        env=env,
        timeout=240,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-3000:]
    assert "CHILD_OK" in result.stdout


def test_tool_window_survives_gc_after_dispatch(tmp_path):
    _run_child(tmp_path, CHILD_SCRIPT)


def test_stratigraphy_window_survives_gc_after_dispatch(tmp_path):
    _run_child(tmp_path, STRATIGRAPHY_CHILD_SCRIPT)
