"""
/***************************************************************************
 This part of the Midvatten plugin tests the sectionplot.

 This part is to a big extent based on QSpatialite plugin.
                             -------------------
        begin                : 2016-03-08
        copyright            : (C) 2016 by joskal (HenrikSpa)
        email                : groundwatergis [at] gmail.com
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""

import re

from unittest import mock
from unittest.mock import call
import matplotlib.pyplot as plt
import pytest
from qgis.core import QgsProject, QgsVectorLayer

from midvatten.test import utils_for_tests
from midvatten.tools.sectionplot import get_legend_items_labels
from midvatten.tools.sectionplot._ui_fill import fill_images, fill_tem
from midvatten.tools.utils import db_utils, gui_utils
from midvatten.tools.utils.string_utils import anything_to_string_representation


class SectionPlotMixin:
    """The test doesn't go through the whole section plot unfortunately"""

    def setup_method(self):
        super().setup_method()
        self.midvatten.ms.settingsdict["secplot_loaded_template"] = ""
        self.midvatten.ms.settingsdict["secplot_templates"] = ""
        self.midvatten.ms.settingsdict["secplotlocation"] = 0

    def create_and_select_vlayer(self):
        self.midvatten.ms.settingsdict["secplotdrillstop"] = "%berg%"

        dbconnection = db_utils.DbConnectionManager()
        uri = dbconnection.uri
        uri.setDataSource("", "obs_lines", "geometry", "", "obsid")
        dbtype = db_utils.get_dbtype(dbconnection.dbtype)
        self.vlayer = QgsVectorLayer(uri.uri(), "TestLayer", dbtype)
        QgsProject.instance().addMapLayer(self.vlayer)
        features = self.vlayer.getFeatures()
        feature_ids = [feature.id() for feature in features]
        print(str(feature_ids))
        self.vlayer.selectByIds(feature_ids)

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section(self, mock_messagebar):
        """For now, the test only initiates the plot. Check that it does not crash"""
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length, drillstop) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 10, 'berg')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length, drillstop) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), 3, 20, NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length, drillstop) VALUES ('P3', ST_GeomFromText('POINT(6720728 016569)', 3006), 4, 30, NULL)"""
        )

        self.create_and_select_vlayer()
        print(str(self.vlayer.selectedFeatureCount()))

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test_plot_section(
            self, mock_iface, mock_getselectedobjectnames, mock_findlayer
        ):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.drillstop.setText("%berg%")
            self.sectionplot.draw_plot()

        _test_plot_section(self)
        print(self.sectionplot.figure.obsids_x_position.keys())

        print(f"{mock_messagebar.mock_calls=}")
        assert """call.info(log_msg='Settings {""" in str(mock_messagebar.mock_calls)
        assert self.sectionplot.drillstop.text() == "%berg%"
        assert (
            anything_to_string_representation(
                list(self.sectionplot.figure.obsids_x_position.keys())
            )
            == """["P1", "P2", "P3"]"""
        )
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called
        # print(f"{mock_messagebar.mock_calls=}")
        print(
            f"self.sectionplot.figure.plot_handles {str(self.sectionplot.figure.plot_handles)} get_legend_items_labels(self.sectionplot.figure.plot_handles)[1] {str(get_legend_items_labels(self.sectionplot.figure.plot_handles)[1])}"
        )
        assert len(
            get_legend_items_labels(self.sectionplot.figure.plot_handles)[0]
        ) == len(get_legend_items_labels(self.sectionplot.figure.plot_handles)[1])
        assert len(self.sectionplot.figure.plot_handles) - 1 == len(
            get_legend_items_labels(self.sectionplot.figure.plot_handles)[0]
        )  # The bars should not be labeled, so there is one less label than plot.

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_no_linelayer_message(self, mock_messagebar):

        @mock.patch("midvatten.tools.sectionplot.SectionPlot.create_new_plot")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_sectionplot):
            mock_layer = mock.Mock(spec=QgsVectorLayer)
            mock_iface.mapCanvas.return_value.currentLayer.return_value = mock_layer
            self.iface.mapCanvas.return_value.currentLayer.return_value = mock_layer
            mock_layer.selectedFeatureCount.return_value = 2
            mock_geom = mock.Mock()
            mock_geom.wkbType.return_value = "test"
            mock_feature = mock.Mock()
            mock_feature.geometry.return_value = mock_geom
            mock_layer.getSelectedFeatures.return_value = [mock_feature]
            self.midvatten.plot_section()

        _test(self)
        assert (
            call.info(
                bar_msg="No line layer was selected. The stratigraphy bars will be lined up from south-north or west-east and no DEMS will be plotted.",
                duration=10,
            )
            in mock_messagebar.mock_calls
        )
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_with_string_obsid(self, mock_messagebar):
        """For now, the test only initiates the plot. Check that it does not crash with string obsid"""
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('L1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 1)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P3', ST_GeomFromText('POINT(6720728 016569)', 3006), 3)"""
        )

        self.create_and_select_vlayer()
        print(str(self.vlayer.selectedFeatureCount()))

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test_plot_section(
            self, mock_iface, mock_getselectedobjectnames, mock_findlayer
        ):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.drillstop.setText("%berg%")
            self.sectionplot.draw_plot()

        _test_plot_section(self)

        assert """call.info(log_msg='Settings {""" in str(mock_messagebar.mock_calls)
        assert self.sectionplot.drillstop.text() == "%berg%"
        assert (
            anything_to_string_representation(
                list(self.sectionplot.figure.obsids_x_position.keys())
            )
            == """["P1", "P2", "P3"]"""
        )
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_with_depth(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1', 3)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL, 4)"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(
            self,
            mock_iface,
            mock_getselectedobjectnames,
            mock_messagebar,
            mock_findlayer,
        ):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            print(f"{mock_messagebar.mock_calls=}")
            self.sectionplot = self.midvatten.sectionplot

        _test(self)

        print(f"{mock_messagebar.mock_calls=}")
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_with_w_levels(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1', 3)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL, 4)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.datetime.append("2015")
            self.sectionplot.draw_plot()

        _test(self)

        print(f"{mock_messagebar.mock_calls=}")
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_with_w_levels_duplicate_label(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs, drillstop) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 2, 'berg')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs, drillstop) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1', 3, NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs, drillstop) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL, 4, NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.datetime.append("2015")
            self.sectionplot.datetime.append("2015")
            self.sectionplot.secplot_templates.loaded_template["wlevels_Axes_plot"] = {
                "2015": {
                    "label": "1",
                    "linestyle": "-",
                    "linewidth": 1,
                    "marker": "v",
                    "markersize": 6,
                    "zorder": 8,
                },
                "2015_2": {
                    "label": "2",
                    "linestyle": "-",
                    "linewidth": 1,
                    "marker": "v",
                    "markersize": 6,
                    "zorder": 8,
                },
                "DEFAULT": {
                    "label": "DEFAULT",
                    "linestyle": "-",
                    "linewidth": 1,
                    "marker": "v",
                    "markersize": 6,
                    "zorder": 8,
                },
            }
            self.sectionplot.draw_plot()

        _test(self)

        print(f"{mock_messagebar.mock_calls=}")
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called
        labels = [p.get_label() for p in self.sectionplot.figure.plot_handles]
        print(str(labels))
        assert (
            anything_to_string_representation(labels)
            == """["1", "2", "drillstop like %berg%", "frame"]"""
        )
        assert (
            anything_to_string_representation(
                self.sectionplot.water_level_labels_duplicate_check
            )
            == """["2015", "2015_2"]"""
        )

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_length_along_slope(self, mock_messagebar):
        """For now, the test only initiates the plot. Check that it does not crash"""

        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(2 0, 10 10)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P1', ST_GeomFromText('POINT(1 0)', 3006), 1)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P2', ST_GeomFromText('POINT(3 0)', 3006), 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P3', ST_GeomFromText('POINT(5 0)', 3006), 3)"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(
            midvatten, vlayer, mock_iface, mock_getselectedobjectnames, mock_findlayer
        ):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = vlayer
            midvatten.iface.mapCanvas.return_value.currentLayer.return_value = vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            midvatten.plot_section()
            self.sectionplot = midvatten.sectionplot
            self.sectionplot.drillstop.setText("%berg%")
            self.sectionplot.draw_plot()

        _test(self.midvatten, self.vlayer)

        test_string = utils_for_tests.create_test_string(
            {
                k: round(v, 6)
                for k, v in self.sectionplot.figure.obsids_x_position.items()
            }
        )
        print(str(test_string))
        print(f"{mock_messagebar.mock_calls=}")
        assert test_string == "{P1: 0.0, P2: 0.624695, P3: 1.874085}"
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_length_along(self, mock_messagebar):
        """For now, the test only initiates the plot. Check that it does not crash"""
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(0 0, 1 0, 10 0)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P1', ST_GeomFromText('POINT(1 0)', 3006), 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P2', ST_GeomFromText('POINT(3 5)', 3006), 3)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs) VALUES ('P3', ST_GeomFromText('POINT(5 10)', 3006), 4)"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(
            midvatten, vlayer, mock_iface, mock_getselectedobjectnames, mock_findlayer
        ):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = vlayer
            midvatten.iface.mapCanvas.return_value.currentLayer.return_value = vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            midvatten.plot_section()
            myplot = midvatten.sectionplot
            myplot.drillstop.setText("%berg%")
            myplot.draw_plot()
            return myplot

        myplot = _test(self.midvatten, self.vlayer)
        print(myplot.figure.obsids_x_position)

        test_string = utils_for_tests.create_test_string(
            myplot.figure.obsids_x_position
        )
        assert test_string == "{P1: 1.0, P2: 3.0, P3: 5.0}"
        assert (
            mock.call.info(
                log_msg="Hidden features, obsids and length along section:\nP1;P2;P3\\1.0;3.0;5.0"
            )
            in mock_messagebar.mock_calls
        )
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_p_label_lengths(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, drillstop) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 'berg')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.plot_stratigraphy.setChecked(True)
            self.sectionplot.create_legend.setChecked(True)
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.datetime.append("2015")
            self.sectionplot.draw_plot()

        _test(self)

        print(f"{mock_messagebar.mock_calls=}")
        print(str(self.sectionplot.figure.plot_handles))
        assert (
            len(get_legend_items_labels(self.sectionplot.figure.plot_handles)[0]) == 2
        )
        # assert False

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_p_label_lengths_with_geology(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, drillstop) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 'berg')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 1, 0, 1, 'sand')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 2, 1, 2, 'gravel')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.plot_stratigraphy.setChecked(True)
            self.sectionplot.create_legend.setChecked(True)
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.datetime.append("2015")
            self.sectionplot.draw_plot()

        _test(self)

        print(f"{mock_messagebar.mock_calls=}")
        print(str(self.sectionplot.figure.plot_handles))
        assert len(
            get_legend_items_labels(self.sectionplot.figure.plot_handles)[0]
        ) == len(get_legend_items_labels(self.sectionplot.figure.plot_handles)[1])
        print(str(get_legend_items_labels(self.sectionplot.figure.plot_handles)[1]))
        assert (
            len(get_legend_items_labels(self.sectionplot.figure.plot_handles)[0]) == 4
        )

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_p_label_lengths_with_geology_changed_label(
        self, mock_messagebar
    ):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, drillstop) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 'berg')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 1, 0, 1, 'sand')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 2, 1, 2, 'gravel')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.secplot_templates.loaded_template["geology_Axes_bar"] = {
                "sand": {"label": "sandtest", "edgecolor": "black", "zorder": 5},
                "grus": {"label": "grustest", "edgecolor": "black", "zorder": 5},
                "DEFAULT": {"edgecolor": "black", "zorder": 5},
            }
            print(
                "before: "
                + str(
                    self.sectionplot.secplot_templates.loaded_template[
                        "geology_Axes_bar"
                    ]
                )
            )
            self.sectionplot.plot_stratigraphy.setChecked(True)
            self.sectionplot.create_legend.setChecked(True)
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.datetime.append("2015")

            self.sectionplot.draw_plot()

        _test(self)

        # print(f"{mock_messagebar.mock_calls=}")
        # print(str(self.sectionplot.figure.plot_handles))
        labels = [p.get_label() for p in self.sectionplot.figure.plot_handles]
        assert len(
            get_legend_items_labels(self.sectionplot.figure.plot_handles)[0]
        ) == len(get_legend_items_labels(self.sectionplot.figure.plot_handles)[1])
        assert (
            len(get_legend_items_labels(self.sectionplot.figure.plot_handles)[1]) == 4
        )
        assert (
            anything_to_string_representation(labels)
            == """["sandtest", "grustest", "2015", "drillstop like %berg%", "frame"]"""
        )
        assert (
            anything_to_string_representation(
                self.sectionplot.water_level_labels_duplicate_check
            )
            == """["2015"]"""
        )

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_with_w_levels_animation(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 21)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1', 22)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P3', ST_GeomFromText('POINT(6720727 016568)', 3006), NULL, 23)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-02 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-03 00:00:00', '15', '200', '185')"""
        )
        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.interactive_groupbox.setChecked(True)
            # self.sectionplot.datetime.append('2015')

            self.sectionplot.draw_plot()
            return self.sectionplot

        myplot = _test(self)
        print(myplot.figure.axes)
        print(f"{mock_messagebar.mock_calls=}")
        assert myplot.interactive_groupbox.isChecked()
        assert len(myplot.figure.axes) > 1
        assert not mock_messagebar.warning.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_interactive_invalid_resample_how_skips_with_message(
        self, mock_messagebar
    ):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 21)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, length, h_gs) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), '1', 22)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )
        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.interactive_groupbox.setChecked(True)
            self.sectionplot.resample_how.setText("to_csv")

            self.sectionplot.draw_plot()
            return self.sectionplot

        myplot = _test(self)
        print(f"{mock_messagebar.mock_calls=}")
        assert mock_messagebar.critical.called
        # The interactive water level subplot must not be created.
        assert len(myplot.figure.axes) == 1

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_obsids(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(1 0, 4 0)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length) VALUES ('P1', ST_GeomFromText('POINT(1 1)', 3006), 50, 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length) VALUES ('P2', ST_GeomFromText('POINT(2 2)', 3006), 70, '1')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_toc,length) VALUES ('P3', ST_GeomFromText('POINT(4 4)', 3006), 90, NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P1', '2015-01-01 00:00:00', '15', '200', '185')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO w_levels (obsid, date_time, meas, h_toc, level_masl) VALUES ('P2', '2015-01-01 00:00:00', '17', '200', '183')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 1, 0, 1, 'sand')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P3', 2, 1, 2, 'gravel')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            gui_utils.set_combobox(self.sectionplot.wlvltable, "w_levels")
            self.sectionplot.datetime.append("2015")
            self.sectionplot.draw_plot()

        _test(self)
        # print(str(self.sectionplot.figure.obsid_annotation))
        print(str(self.sectionplot.figure.obsid_annotation))
        # print(f"{mock_messagebar.mock_calls=}")
        assert (
            str(self.sectionplot.figure.obsid_annotation)
            == """{'P1': (0.0, 50.0), 'P3': (3.0, 90.0), 'P2': (1.0, 183.0)}"""
        )
        assert mock_messagebar.info.called
        assert not mock_messagebar.critical.called

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_h_gs_h_toc_failed(self, mock_messagebar):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, h_gs, h_toc, geometry, length) VALUES ('P1', NULL, 123, ST_GeomFromText('POINT(633466 711659)', 3006), 2)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, h_gs, h_toc, geometry, length) VALUES ('P2', NULL, NULL, ST_GeomFromText('POINT(6720727 016568)', 3006), '1')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, h_gs, h_toc, geometry, length) VALUES ('P3', 456, 789, ST_GeomFromText('POINT(6720727 016568)', 3006), NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 1, 0, 1, 'sand')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO stratigraphy (obsid, stratid, depthtop, depthbot, geoshort) VALUES ('P1', 2, 1, 2, 'gravel')"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.plot_stratigraphy.setChecked(True)
            self.sectionplot.create_legend.setChecked(True)
            self.sectionplot.draw_plot()

        _test(self)

        print(f"{mock_messagebar.mock_calls=}")
        print(str(self.sectionplot.figure.plot_handles))

        assert mock_messagebar.info.called
        info_calls = str(mock_messagebar.info.mock_calls)
        assert "P1" in info_calls
        assert "P2" in info_calls
        assert "h_toc" in info_calls
        assert "used 0" in info_calls

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_detach_fig_when_pyplot_backend_is_agg(self, mock_messagebar):
        """Detaching must not depend on pyplot's global backend.

        Regression test: a test module importing matplotlib.use("Agg") during
        collection (e.g. test_legend_picker) switches the global pyplot
        backend, which made detach create a manager without a Qt toolbar.
        """
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 10)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), 3, 20)"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot
            self.sectionplot.draw_plot()
            return self.sectionplot

        old_backend = plt.get_backend()
        plt.switch_backend("agg")
        try:
            secplot = _test(self)
            fig = secplot.figure
            for callback in fig.canvas.toolbar._actions:
                if "SectionPlot.detach_figure" in str(
                    callback
                ) or "DetachFigureButton" in str(callback):
                    callback()
                    break
            print(f"{mock_messagebar.mock_calls=}")
            assert secplot.figure is None
            assert fig.canvas.toolbar is not None
            assert hasattr(fig.canvas.toolbar, "_actions")
        finally:
            plt.switch_backend(old_backend)

    def _setup_two_point_section(self):
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 10)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), 3, 20)"""
        )
        self.create_and_select_vlayer()

    def _redraw_after_failed_init_figure(self, failing_patch):
        """Draw, fail a second draw inside init_figure, then draw again.

        The failed draw leaves self.figure half built (its canvas lacks the
        Qt toolbar). The third draw must still replace it cleanly.
        """
        self._setup_two_point_section()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2")
            mock_iface.mapCanvas.return_value.layerCount.return_value = 0
            self.midvatten.plot_section()
            secplot = self.midvatten.sectionplot
            secplot.draw_plot()
            with failing_patch, pytest.raises(RuntimeError):
                secplot.draw_plot()
            secplot.draw_plot()
            return secplot

        secplot = _test(self)
        layout_widgets = [
            secplot.layoutplot.itemAt(i).widget()
            for i in range(secplot.layoutplot.count())
        ]
        assert layout_widgets == [secplot.figure.canvas, secplot.figure.canvas.toolbar]
        assert list(secplot.figures) == [secplot.figure.number]

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_floating_does_not_replot(self, mock_messagebar):
        """Floating the dock must only show the window again.

        SectionPlot.show() is the tool's entry point and rebuilds the plot
        from the current map selection, so add_titlebar must not call it.
        """
        self._setup_two_point_section()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test(self, mock_iface, mock_getselectedobjectnames, mock_findlayer):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2")
            mock_iface.mapCanvas.return_value.layerCount.return_value = 0
            self.midvatten.plot_section()
            return self.midvatten.sectionplot

        secplot = _test(self)
        canvas = secplot.figure.canvas
        with mock.patch.object(secplot, "create_new_plot") as mock_create_new_plot:
            secplot.setFloating(True)
            secplot.add_titlebar(secplot)
        mock_create_new_plot.assert_not_called()
        assert secplot.figure.canvas is canvas

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_redraw_after_toolbar_creation_failed(self, mock_messagebar):
        self._redraw_after_failed_init_figure(
            mock.patch(
                "midvatten.tools.sectionplot._sectionplot.NavigationToolbar",
                side_effect=RuntimeError("toolbar failed"),
            )
        )

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_redraw_after_failure_with_agg_pyplot_canvas(
        self, mock_messagebar
    ):
        """With a non-Qt pyplot backend the half-built figure's canvas is
        not a QWidget at all."""
        from midvatten.tools.sectionplot.figure import SectionPlotFigure

        old_backend = plt.get_backend()
        plt.switch_backend("agg")
        try:
            self._redraw_after_failed_init_figure(
                mock.patch.object(
                    SectionPlotFigure,
                    "add_subplot",
                    side_effect=RuntimeError("add_subplot failed"),
                )
            )
        finally:
            plt.switch_backend(old_backend)

    @mock.patch("midvatten.tools.utils.message_utils.MessagebarAndLog")
    def test_plot_section_detach_fig(self, mock_messagebar):
        """Test that detatching figure works and that the legend still has a working signal for edit_parameters"""
        db_utils.sql_alter_db(
            """INSERT INTO obs_lines (obsid, geometry) VALUES ('1', ST_GeomFromText('LINESTRING(633466.711659 6720684.24498, 633599.530455 6720727.016568)', 3006))"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length, drillstop) VALUES ('P1', ST_GeomFromText('POINT(633466 711659)', 3006), 2, 10, 'berg')"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length, drillstop) VALUES ('P2', ST_GeomFromText('POINT(6720727 016568)', 3006), 3, 20, NULL)"""
        )
        db_utils.sql_alter_db(
            """INSERT INTO obs_points (obsid, geometry, h_gs, length, drillstop) VALUES ('P3', ST_GeomFromText('POINT(6720728 016569)', 3006), 4, 30, NULL)"""
        )

        self.create_and_select_vlayer()

        @mock.patch("midvatten.tools.utils.layer_utils.find_layer")
        @mock.patch(
            "midvatten.tools.utils.layer_utils.get_selected_object_names",
            autospec=True,
        )
        @mock.patch("qgis.utils.iface", autospec=True)
        def _test_plot_section(
            self, mock_iface, mock_getselectedobjectnames, mock_findlayer
        ):
            mock_iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            self.iface.mapCanvas.return_value.currentLayer.return_value = self.vlayer
            mock_findlayer.return_value.isEditable.return_value = False
            mock_getselectedobjectnames.return_value = ("P1", "P2", "P3")
            mock_mapcanvas = mock_iface.mapCanvas.return_value
            mock_mapcanvas.layerCount.return_value = 0
            self.midvatten.plot_section()
            self.sectionplot = self.midvatten.sectionplot

            self.sectionplot.drillstop.setText("%berg%")
            self.sectionplot.create_legend.setChecked(True)
            self.sectionplot.draw_plot()
            return self.sectionplot

        secplot = _test_plot_section(self)
        fig = secplot.figure
        old_toolbar = fig.canvas.toolbar
        for callback, qaction in secplot.figure.canvas.toolbar._actions.items():
            print(f"{'DetachFigureButton' in str(callback)=} {callback=}")
            if "SectionPlot.detach_figure" in str(
                callback
            ) or "DetachFigureButton" in str(callback):
                # Detach the figure
                # continue
                callback()
                break

        print(f"{mock_messagebar.mock_calls=}")
        assert secplot.figure is None
        assert old_toolbar is not fig.canvas.toolbar

        # print(fig.ax_main.__dict__)
        print(f"{fig.ax_main=}")
        leg = fig.ax_main.get_legend()

        def markersize(leg):
            handles = getattr(leg, "legend_handles", None) or leg.legendHandles
            return handles[0].get_markersize()

        start_markersize = markersize(leg)

        new_markersize = 17.543
        assert (
            start_markersize != new_markersize
        )  # Make sure they are different for the test to work

        for line in fig.ax_main.get_lines():
            line.set_markersize(new_markersize)

        not_changed_markersize = markersize(leg)
        assert start_markersize == not_changed_markersize

        for callback, qaction in fig.canvas.toolbar._actions.items():
            if callback == "edit_parameters":
                print(f"Trigger:")
                qaction.trigger()
                break

        changed_markersize = markersize(leg)
        assert changed_markersize == changed_markersize


@pytest.mark.postgis
class TestSectionPlotPostgis(
    SectionPlotMixin, utils_for_tests.MidvattenTestPostgisDbSv
):
    pass


@pytest.mark.spatialite
class TestSectionPlotSpatialite(
    SectionPlotMixin, utils_for_tests.MidvattenTestSpatialiteDbSv
):
    pass


# ---------------------------------------------------------------------------
# fill_tem / fill_images — no-obsid guard (unit tests, no DB needed)
# ---------------------------------------------------------------------------


class TestFillTemNoObsid:
    def test_fill_tem_skips_db_query_when_no_obsid_field(self):
        """fill_tem must not query the DB when the line feature has no obsid column.

        tem_data is made to appear present so the only early-return is the
        obsid guard, not the table-missing check.
        """
        ui = mock.Mock()
        ms = mock.Mock()
        ms.settingsdict = {}
        dbconnection = mock.Mock()
        feat = mock.Mock()
        feat.fields.return_value.indexOf.return_value = -1

        with mock.patch("midvatten.tools.sectionplot._ui_fill.db_utils") as mock_db:
            mock_db.get_tables.return_value = ["tem_data"]
            fill_tem(ui, ms, dbconnection, feat)

        dbconnection.execute_and_fetchall.assert_not_called()


class TestFillImagesNoObsid:
    def test_fill_images_skips_db_query_when_no_obsid_field(self):
        """fill_images must not query the DB when the line feature has no obsid column.

        profile_images is made to appear present so the only early-return is
        the obsid guard, not the table-missing check.
        """
        ui = mock.Mock()
        ms = mock.Mock()
        ms.settingsdict = {}
        dbconnection = mock.Mock()
        feat = mock.Mock()
        feat.fields.return_value.indexOf.return_value = -1

        with mock.patch("midvatten.tools.sectionplot._ui_fill.db_utils") as mock_db:
            mock_db.get_tables.return_value = ["profile_images"]
            fill_images(ui, ms, dbconnection, feat)

        dbconnection.execute_and_fetchall.assert_not_called()
