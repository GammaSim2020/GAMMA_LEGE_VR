# !/usr/bin/python
# -*- coding:iso8859-15 -*-
# $Id:
#
# FIR.py 2324 2006-05-21 14:56:27Z toledo $
#
#
# This file is part of GAMMA.
#
# GAMMA is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# GAMMA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with GAMMA; if not, write to the Free Software
# Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""Information regarding a Flight Information Region"""


import os
import re


# Application imports
from MathUtil import *
import Route
import math
import random
from openpyxl import load_workbook


# TODO the whole FIR object should be rewritten
# The file format should probably be switched to an XML file that more closely follows
# the internal structure of the information, and the FIR model should structure
# its information using more ideas from the Aeronautical Information Conceptual Model
# See http://www.eurocontrol.int/ais/aixm/aicm40/
# We might even want to consider whether we want to implement AIXM fully,
# although AIXM does not support ATC procedures, which we need to save
class ESCENARIO:

    def __init__(self, fir_file):
        self.book = load_workbook(filename=fir_file, read_only=True)

        self.x0 = self.book['Escenario']['C2'].value
        self.y0 = self.book['Escenario']['D2'].value
        self.Cx0 = self.book['Escenario']['E2'].value
        self.Cy0 = self.book['Escenario']['F2'].value

        self.ap = []
        self.rwys = []
        self.elevation = 0
        self.field_up = 0
        self.dec_mag = 0

        for row in self.book['Escenario'].rows:
            if row[0].value == 'pistas':
                rwys = (str(row[1].value)).split(',')
                for rwy in rwys:
                    self.rwys.append(rwy)
            elif row[0].value == 'elevaciones':
                self.elevation = float(row[1].value)
            elif row[0].value == 'aeropuerto':
                self.ap.append(str(row[1].value).upper())
            elif row[0].value == 'field_up':
                self.field_up = float(row[1].value)
            elif row[0].value == 'dec_magnetica':
                self.dec_mag = float(row[1].value)

        self.line = {}
        self.stands = {}
        self.t_side = {}

        try:
            for row in self.book['Linea costa'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.line.keys():
                    self.line[row[0].value] = []
                self.line[row[0].value].append([row[1].value, row[2].value])
        except ValueError:
            logging.error("Unable to read 'Linea costa' sheet data. Error: %s", row)

        try:

            for row in self.book['Stands'].rows:
                if row[2].value is None:
                    break
                if row[2].value not in self.stands.keys():
                    self.stands[row[1].value] = []
                self.stands[row[1].value].append([row[2].value, row[3].value])
        except ValueError:
            logging.error("Unable to read 'Stands' sheet data. Error: %s", row)

        try:
            for row in self.book['Lado tierra'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.t_side.keys():
                    self.t_side[row[0].value] = {}
                if row[1].value not in self.t_side[row[0].value].keys():
                    self.t_side[row[0].value][row[1].value] = []
                self.t_side[row[0].value][row[1].value].append([row[2].value, row[3].value])
        except ValueError:
            logging.error("Unable to read 'Lado Tierra' sheet data. Error: %s", row)

        self.air_side = {}
        try:
            for row in self.book['Lado aire'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.air_side.keys():
                    self.air_side[row[0].value] = {}
                if row[1].value not in self.air_side[row[0].value].keys():
                    self.air_side[row[0].value][row[1].value] = []
                self.air_side[row[0].value][row[1].value].append([row[2].value, row[3].value])
        except ValueError:
            logging.error("Unable to read 'Lado Aire' sheet data. Error: %s", row)

        self.rod_points = {}
        self.taxiways = {}

        try:

            for row in self.book['Puntos rodaje'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.taxiways.keys():
                    self.taxiways[row[0].value] = {}
                if row[1].value not in self.taxiways[row[0].value]:
                    self.taxiways[row[0].value][row[1].value] = []
                self.taxiways[row[0].value][row[1].value].append(row[2].value)

                if row[0].value not in self.rod_points.keys():
                    self.rod_points[row[0].value] = {}
                if row[1].value not in self.rod_points[row[0].value].keys():
                    self.rod_points[row[0].value][row[1].value] = {}
                if row[2].value not in self.rod_points[row[0].value][row[1].value].keys():
                    self.rod_points[row[0].value][row[1].value][row[2].value] = {}
                if row[3].value not in self.rod_points[row[0].value][row[1].value][row[2].value].keys():
                    self.rod_points[row[0].value][row[1].value][row[2].value][row[3].value] = []
                try:
                    self.rod_points[row[0].value][row[1].value][row[2].value][row[3].value].append(
                        [row[4].value, row[5].value, row[6].value])
                except IndexError:  # catch the error
                    self.rod_points[row[0].value][row[1].value][row[2].value][row[3].value].append(
                        [row[4].value, row[5].value, None])
        except ValueError:
            logging.error("Unable to read 'Puntos rodaje' sheet data. Error: %s", row)

        self.procedures = {}
        try:

            for row in self.book['Rodaje'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.procedures.keys():
                    self.procedures[row[0].value] = {}
                if row[1].value not in self.procedures[row[0].value].keys():
                    self.procedures[row[0].value][row[1].value] = {}
                if row[2].value not in self.procedures[row[0].value][row[1].value].keys():
                    self.procedures[row[0].value][row[1].value][row[2].value] = {}
                for point in str(row[4].value).split(','):
                    if 'DEP' in str(row[2].value).split('_'):
                        rutarod = [point] + str(row[5].value).split(',') + [row[1].value]
                        self.procedures[row[0].value][row[1].value][row[2].value][point] = []
                        self.procedures[row[0].value][row[1].value][row[2].value][point].extend(
                            self.rod_points[row[0].value][point]['Dep']['p'])
                    else:
                        rutarod = [row[1].value] + str(row[5].value).split(',') + [point]
                        self.procedures[row[0].value][row[1].value][row[2].value][point] = []
                    for c in range(1, len(rutarod) - 1):
                        ini = self.taxiways[row[0].value][rutarod[c]].index(rutarod[c - 1])
                        fin = self.taxiways[row[0].value][rutarod[c]].index(rutarod[c + 1])
                        pas = 1 if ini < fin else -1
                        if 'c' in self.rod_points[row[0].value][rutarod[c]][self.taxiways[row[0].value][rutarod[c]][ini]].keys():
                            self.procedures[row[0].value][row[1].value][row[2].value][point].extend(
                                self.rod_points[row[0].value][rutarod[c]][self.taxiways[row[0].value][rutarod[c]][ini]]['c'])
                        for pto in range(ini, fin, pas):
                            if 'p' in self.rod_points[row[0].value][rutarod[c]][self.taxiways[row[0].value][rutarod[c]][pto]]\
                                    .keys():
                                self.procedures[row[0].value][row[1].value][row[2].value][point].extend(
                                    self.rod_points[row[0].value][rutarod[c]][self.taxiways[row[0].value][rutarod[c]][pto]]['p'])
                    if 'LND' in str(row[2].value).split('_'):
                        self.procedures[row[0].value][row[1].value][row[2].value][point].extend(
                            self.rod_points[row[0].value][point]['Lnd']['p'])
        except ValueError:
            logging.error("Unable to read Rodaje sheet data. Error: %s", row)

        try:

            for row in self.book['Procedimientos'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.procedures.keys():
                    self.procedures[row[0].value] = {}
                if row[1].value not in self.procedures[row[0].value].keys():
                    self.procedures[row[0].value][row[1].value] = {}
                if row[2].value not in self.procedures[row[0].value][row[1].value].keys():
                    self.procedures[row[0].value][row[1].value][row[2].value] = {}
                if row[2].value == 'IA':
                    if row[3].value not in self.procedures[row[0].value][row[1].value][row[2].value].keys():
                        self.procedures[row[0].value][row[1].value][row[2].value][row[3].value] = {}
                    if row[8].value not in self.procedures[row[0].value][row[1].value][row[2].value][row[3].value].keys():
                        self.procedures[row[0].value][row[1].value][row[2].value][row[3].value][row[8].value] = []
                    self.procedures[row[0].value][row[1].value][row[2].value][row[3].value][row[8].value]\
                        .append([row[4].value, row[5].value, row[7].value, row[6].value])
                else:
                    if row[3].value not in self.procedures[row[0].value][row[1].value][row[2].value].keys():
                        self.procedures[row[0].value][row[1].value][row[2].value][row[3].value] = []
                    self.procedures[row[0].value][row[1].value][row[2].value][row[3].value]\
                        .append([row[4].value, row[5].value])

            for row in self.book['LLZ']:
                if row[0].value is None:
                    break
                if row[0].value not in self.procedures.keys():
                    self.procedures[row[0].value] = {}
                if row[1].value not in self.procedures[row[0].value].keys():
                    self.procedures[row[0].value][row[1].value] = {}
                if row[2].value not in self.procedures[row[0].value][row[1].value].keys():
                    self.procedures[row[0].value][row[1].value][row[2].value] = {}
                if row[3].value not in self.procedures[row[0].value][row[1].value][row[2].value].keys():
                    self.procedures[row[0].value][row[1].value][row[2].value][row[3].value] = []
                self.procedures[row[0].value][row[1].value][row[2].value][row[3].value].append(
                    [row[4].value, row[5].value, row[6].value, row[7].value, row[8].value, row[9].value])
        except ValueError:
            logging.error("Unable to read 'Procedimientos' sheet data. Error: %s", row)

        self.sacta = {}
        self.sacta_order = []
        try:
            for row in self.book['SACTA'].rows:
                if row[1].value is None:
                    break
                if row[1].value not in self.sacta.keys():
                    self.sacta[row[1].value] = {}
                    self.sacta_order.append(row[1].value)
                if row[2].value not in self.sacta[row[1].value].keys():
                    self.sacta[row[1].value][row[2].value] = {}
                if row[3].value not in self.sacta[row[1].value][row[2].value].keys():
                    try:
                        self.sacta[row[1].value][row[2].value][row[3].value] = [row[6].value]
                    except IndexError:  # catch the error
                        self.sacta[row[1].value][row[2].value][row[3].value] = [None]

                self.sacta[row[1].value][row[2].value][row[3].value].append([row[4].value, row[5].value])
        except ValueError:
            logging.error("Unable to read 'SACTA' sheet data. Error: %s", row)

        self.holdings = {}

        try:
            for row in self.book['Esperas'].rows:
                if row[0].value is None:
                    break
                if row[1].value not in self.holdings.keys():
                    self.holdings[row[1].value] = [float(row[2].value), float(row[3].value), str(row[4].value)]
        except ValueError:
            logging.error("Unable to read 'Esperas' sheet data. Error: %s", row)

        self.sectors = {}

        try:
            for row in self.book['Sector'].rows:
                if row[0].value is None:
                    break
                if row[0].value not in self.sectors.keys():
                    self.sectors[row[0].value] = {}
                if row[1].value not in self.sectors[row[0].value].keys():
                    self.sectors[row[0].value][row[1].value] = []
                self.sectors[row[0].value][row[1].value].append([row[2].value])
        except ValueError:
            logging.error("Unable to read 'Sector' sheet data. Error: %s", row)

# All fir elements should be turned into classes, just as the Hold is now


class TRANSFORM:
    def __init__(self):
        pass

    def polyline(self, obj, color, geo2NM):

        map_obj = []
        for el in ['polyline', color]:
            map_obj.append(el)
        for point in obj:
            (x, y) = geo2NM(point[1], point[0])
            for el in [x, y]:
                map_obj.append(el)

        return map_obj

    def polygon(self, obj, color, geo2NM):

        map_obj = []
        for el in ['polygon', color]:
            map_obj.append(el)
        for point in obj:
            (x, y) = geo2NM(point[1], point[0])
            for el in [x, y]:
                map_obj.append(el)

        return map_obj

    def circle(self, value, color, geo2NM):

        (x, y) = geo2NM(value[0][1], value[0][0])
        radius = float(value[1][0])

        x0 = x - radius
        y0 = y - radius
        x1 = x + radius
        y1 = y + radius

        map_obj = []
        for el in ['circulo', float(x0), float(y0), float(x1), float(y1), 0.0, float(value[2][0]), color]:
            map_obj.append(el)

        return map_obj

    def text(self, obj, types, color, geo2NM):

        map_obj = []

        (x, y) = geo2NM(obj[0][1], obj[0][0])

        if types[0] != 'Simbolos':
            obj_tp = 'texto'
        else:
            obj_tp = 'simbolo'
        if len(types[1]) == 2:
            lon = 'NDB'
        elif len(types[1]) == 3:
            lon = 'VOR'
        else:
            lon = 'FIX'

        if obj_tp != 'texto':
            for el in [obj_tp, x, y, lon, color]:
                map_obj.append(el)
        else:
            for el in [obj_tp, x, y, types[1], color, 'sw']:
                map_obj.append(el)

        return map_obj

    def arc(self, value, color, geo2NM):

        xypoint = []
        for pnt in value:
            (x, y) = geo2NM(pnt[1], pnt[0])
            xypoint.append((x, y))
        centre = (xypoint[0][0], xypoint[0][1])
        p1 = (xypoint[1][0], xypoint[1][1])
        p2 = (xypoint[2][0], xypoint[2][1])
        (radius, azim1) = rp(r(p1, centre))
        (radius, azim2) = rp(r(p2, centre))
        if azim2 < azim1:
            azim2 += 360.0
        coord_list = []
        coord_azim = s(centre, pr((radius, azim1)))
        coord_list.append(coord_azim[0])
        coord_list.append(coord_azim[1])
        for azim in range(int(azim1) + 1, int(azim2), 10):
            coord_azim = s(centre, pr((radius, azim)))
            coord_list.append(coord_azim[0])
            coord_list.append(coord_azim[1])
        coord_azim = s(centre, pr((radius, azim2)))
        coord_list.append(coord_azim[0])
        coord_list.append(coord_azim[1])
        obj = ['polyline', color]
        for coord in coord_list:
            obj.append(coord)

        return obj

    def circumference(self, value, color, geo2NM):
        (x, y) = geo2NM(value[0][1], value[0][0])
        radius = float(value[1][0])
        centre = (x, y)
        coord_list = []
        for azim in range(0, 370, 10):
            coord_azim = s(centre, pr((radius, float(azim))))
            coord_list.append(coord_azim[0])
            coord_list.append(coord_azim[1])

        obj = ['polyline', color]
        for coord in coord_list:
            obj.append(coord)

        return obj

    def findfix(self, rte, points, geo2NM, i, flag, string):

        ord_wp = []

        if string in ['SID', 'DEP']:
            init_end_rte = [0]
        elif string == 'LND':
            init_end_rte = [len(rte) - 1]
        else:
            init_end_rte = [0, len(rte)-1]

        j = 0

        for p_rte in rte:

            fl = False
            if j in init_end_rte:
                (x, y) = geo2NM(p_rte[1], p_rte[0])
                for key, p_points in points.items():

                    if str(round(p_points[0], 4)) == str(round(x, 4)) \
                            and str(round(p_points[1], 4)) == str(round(y, 4)):
                        fl = True
                        if flag:
                            if p_rte[2] is not None:
                                ord_wp.append(str(key) + str(p_rte[2]))
                                break
                            else:
                                ord_wp.append(str(key))
                                break
                        else:
                            ord_wp.append(str(key))

            if fl:
                pass
            else:
                if flag and p_rte[2] is not None:
                    ord_wp.append('p' + str(i) + str(p_rte[2]))
                else:
                    ord_wp.append('p' + str(i))
                i += 1
            j += 1

        return ord_wp


class FIR:
    """FIR information and processess"""
    def __init__(self, fir_file):
        """Create a FIR instance"""
        datos_escenario = ESCENARIO(fir_file)
        transformation = TRANSFORM()
        self.file = fir_file

        self.pos = self.GetPointCoordinates  # Method alias

        Route.fir = self

        # Following properties added in order to read taxiway files

        self.arpcoords = (0.0, 0.0)  # coordinates of the arp in NM (longitud, latitud)
        self.field_up = 0.0  # Alternate plot up-orientation for surface radar

        self.coords = {}  # Dictionary with point coordinates
        self.rel_points = {}  # Dictionary of points relative to another Format:[RELATIVE_POINT NAME]:[POINT_NAME],
        # [RADIAL],[DISTANCE]
        self.local_maps = {}  # Dictionary of local maps
        self.aerodromes = {}  # Dictionary of AD_HP objects
        self.tramos = {}
        self._sector_sections = {}  # Section name of each sector
        self.boundaries = {}  # List of boundary points for each sector
        self.min_sep = {}  # Minimum radar separation for each sector
        self.ifr_auto_approach = {}  # Whether there are autodepartures for each sector
        self.sacta_mode = {}  # Select sacta_mode for each sector
        self.lvl_min = {}
        self.lvl_max = {}
        self.frequency = {}
        self.fijos_impresion = {}
        self.fijos_impresion_bahia = {}
        self.fijos_impresion_secundarios = {}
        self.local_ads = {}
        self.release_required_ads = {}
        self.iaps = {}  # Instrument Approach Procedures

        self.sectors = []  # List of sector names
        self.holds = []  # List of published holds (See Hold class)
        self.points = []  # List of geo coordinates of points
        self.geo2NMscale = []  # scales to convert from degrees to NM
        self.local_maps_order = []
        self.iafs = []

        # 1 arc-minute in latitude equals 1NM
        # 1 arc-minute in longitude varies with the latitude of the reference point
        self.geo2NMscale = (datos_escenario.Cx0, datos_escenario.Cy0)  # factor de escala
        self.x0 = datos_escenario.x0
        self.y0 = datos_escenario.y0

        self.name = str(os.path.basename(self.file))[0:-5]
        self.field_up = datos_escenario.field_up
        self.dec_mag = radians(datos_escenario.dec_mag)

        try:
            # Elevaciones
            for airp in datos_escenario.ap:
                self.aerodromes[airp] = ADHP(airp)
                self.aerodromes[airp].val_elev = float(datos_escenario.elevation)
        except ValueError:
            logging.error("Unable to save Aerodrome Elevation")

        try:
            # Published holding patterns
            for fijo, datos in datos_escenario.holdings.items():
                if datos[2] == 'D':
                    std_turns = True
                else:
                    std_turns = False
                self.holds.append(HOLD(fijo.upper(), datos[0], datos[1], std_turns))
        except ValueError:
            logging.error("Unable to save Holdings")


        self.designators(datos_escenario)

        self.localmaps_function(datos_escenario, transformation)

        self.procedures_function(datos_escenario, transformation)

        self.approach_procedures(datos_escenario)

        self.sector(datos_escenario)

        self.sacta(datos_escenario, transformation)

    def designators(self, datos_escenario):

        try:
            # Puntos y stands del FIR
            for key in datos_escenario.air_side.keys():
                if key in ['Punto', 'DVORDME', 'VORDME', 'DME', 'NDB', 'PISTA', 'SECTOR']:
                    for sub_key, value in datos_escenario.air_side[key].items():
                        (x, y) = self.Geo2NM(value[0][1], value[0][0])
                        self.points.append([sub_key.upper(), (x, y)])
                        self.coords[str(sub_key.upper())] = (x, y)
        except ValueError:
            logging.error("Unable to save Designators data")

        try:
            for key, value in datos_escenario.stands.items():
                (x, y) = self.Geo2NM(value[0][1], value[0][0])
                self.points.append([key.upper(), (x, y)])
                self.coords[str(key.upper())] = (x, y)
        except ValueError:
            logging.error("Unable to save 'Stand' data")

    def localmaps_function(self, datos_escenario, transformation):
        try:
            color = 'white'
            map_objects = []
            for key in datos_escenario.line.keys():
                map_objects.append(transformation.polyline(datos_escenario.line[key], color, self.Geo2NM))

            self.local_maps['Linea de Costa'] = map_objects
            self.local_maps_order.append('Linea de Costa')

            map_objects = []

            for k in (datos_escenario.t_side[datos_escenario.ap[0]]).keys():
                map_objects.append(
                    transformation.polyline(datos_escenario.t_side[datos_escenario.ap[0]][k], color, self.Geo2NM))

            self.local_maps['Rodadura' + datos_escenario.ap[0]] = map_objects
            self.local_maps_order.append('Rodadura' + datos_escenario.ap[0])

            for map_section in ['TMA', 'CTA']:
                map_objects = []
                if map_section in datos_escenario.air_side.keys():
                    for key, value in datos_escenario.air_side[map_section].items():
                        map_objects.append(
                            transformation.polyline(datos_escenario.air_side[map_section][key], color, self.Geo2NM))

                    self.local_maps[map_section + datos_escenario.ap[0]] = map_objects
                    self.local_maps_order.append(map_section + datos_escenario.ap[0])
        except ValueError:
            logging.error("Unable to save LocalMaps data")

    def procedures_function(self, datos_escenario, transformation):

        # IFR Runways
        ad = None
        for airp in datos_escenario.ap:
            ad = self.aerodromes[airp.upper()]
        for rwy in datos_escenario.rwys:
            ad.rwy_direction_list.append(RWYDIRECTION(rwy))

        # First runway if the preferential
        ad.rwy_in_use = ad.rwy_direction_list[0]

        # SID and STAR procedures
        for ad, rwy_direction in ((ad, rwy) for ad in self.aerodromes.values() for rwy in
                                  ad.rwy_direction_list):

            # Procedures -> SID
            if 'SI' in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig].keys():
                index = 0

                for (sid_desig, sid_points) in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig]['SI'].\
                        items():
                    index += 1
                    sid_desig = sid_desig.upper()
                    rwy_direction.sid_dict[sid_desig] = SID(sid_desig, sid_points, self.coords,
                                                            transformation, self.Geo2NM, index)

            # Procedures -> STAR
            if 'ST' in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig].keys():
                index = 0

                for (star_desig, star_points) in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig]['ST'].\
                        items():
                    index += 1
                    star_desig = star_desig.upper()
                    rwy_direction.star_dict[star_desig] = STAR(star_desig, star_points, self.coords, transformation,
                                                               self.Geo2NM, index)

            # Procedures -> DEP & LND
            if 'DEP' in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig].keys():
                try:
                    for park, points in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig]['DEP'].items():
                        rwy_direction.dep_dict[park] = DEP(park, points, self.coords, transformation, self.Geo2NM)
                except ValueError:
                    logging.error("Unable to save DEP procedures")

            if 'LND' in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig].keys():
                try:
                    for park, points in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig]['LND'].items():
                        rwy_direction.lnd_dict[park] = LND(park, points, self.coords, transformation, self.Geo2NM)
                except ValueError:
                    logging.error("Unable to save LND procedures")

    def approach_procedures(self, datos_escenario):

        com_points = None
        mis_points = None
        # Instrument Approach Procedures -> APP
        for ad, rwy_direction in ((ad, rwy) for ad in self.aerodromes.values() for rwy in ad.rwy_direction_list):

            # Procedimientos aproximacion: PUNTOS ESPECIFICOS + PUNTOS COMUNES (C)  + LLZ (LLZ) + FRUSTRADA (MIS)
            if 'IA' in datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig].keys():
                apps = datos_escenario.procedures[ad.code_id][rwy_direction.txt_desig]['IA']
                points = apps['LLZ']
                (x, y) = self.Geo2NM(points[0][1], points[0][0])
                llz_points = [(x, y), float(points[0][2]), float(points[0][3]),
                              float(points[0][4]), float(points[0][5])]

                for app_name, phases in apps.items():  # APPROX. & PHASES(MIS, COM
                    if str(app_name) == 'LLZ':
                        pass
                    else:
                        for phase, points in phases.items():
                            if str(phase) == 'C':
                                com_points = points
                            elif str(phase) == 'MIS':
                                mis_points = points
                            else:
                                pass
                        iaps = {}
                        for phase, points in phases.items():
                            if str(phase) in ['C', 'MIS']:
                                pass
                            elif 'VFR' in str(phase) or '_3_' in str(phase) or '_1_' in str(phase):
                                iaps[str(phase).upper()] = points
                            else:
                                iaps[str(phase).upper()] = (points + com_points)
                        i = 100
                        for iap_name, pnts in iaps.items():
                            lst1 = []
                            for point in pnts:
                                if point[3] == 'AGL':
                                    elev = datos_escenario.elevation * 100
                                else:
                                    elev = 0
                                (x, y) = self.Geo2NM(point[1], point[0])
                                fl = False
                                key = None
                                if point == pnts[0]:
                                    for key, p_points in self.coords.items():
                                        if str(round(p_points[0], 4)) == str(round(x, 4)) and str(
                                                round(p_points[1], 4)) == str(round(y, 4)):
                                            if point == pnts[0] and '_1_' not in key and '_3_' not in key:
                                                lst1.append(((x, y), str(key)+'*', '', float(point[2]+elev) if point[2] is not None else None))
                                            else:
                                                lst1.append(((x, y), str(key), '', float(point[2]+elev) if point[2] is not None else None))
                                            fl = True
                                            break
                                    if not fl:
                                        if point == pnts[0] and '_1_' not in key and '_3_' not in key:
                                            lst1.append(((x, y), str(key)+'*', '', float(point[2]+elev) if point[2] is not None else None))
                                        else:
                                            lst1.append(((x, y), str(key), '', float(point[2]+elev) if point[2] is not None else None))
                                else:
                                    lst1.append(((x, y), str(i), '', float(point[2]+elev) if point[2] is not None else None))
                                i += 1

                            lst2 = []
                            for point in mis_points:
                                if point[3] == 'AGL':
                                    elev = datos_escenario.elevation * 100
                                else:
                                    elev = 0
                                (x, y) = self.Geo2NM(point[1], point[0])

                                if point[0] == mis_points[-1][0] and point[1] == mis_points[-1][1]:
                                    fl = False
                                    for key, p_points in self.coords.items():
                                        if str(round(p_points[0], 4)) == str(round(x, 4)) and str(
                                                round(p_points[1], 4)) == str(round(y, 4)):
                                            lst2.append(((x, y), str(key)+'*', '', float(point[2]+elev) if point[2] is not None else None))
                                            fl = True
                                            break
                                    if not fl:
                                        lst2.append(((x, y), str(i)+'*', '', float(point[2]+elev) if point[2] is not None else None))
                                else:
                                    lst2.append(((x, y), str(i), '', float(point[2]+elev) if point[2] is not None else None))
                                    i += 1

                            rwy_direction.iaps[iap_name] = (lst1, llz_points, lst2)
                            self.iafs.append(iap_name.upper())

    def sector(self, datos_escenario):
        try:
            for sector, elements in datos_escenario.sectors.items():
                sector_name = str(sector)
                self.sectors.append(sector_name)
                self.boundaries[sector_name] = []
                self.fijos_impresion[sector_name] = []
                self.fijos_impresion_secundarios[sector_name] = []
                self.local_ads[sector_name] = []
                self.release_required_ads[sector_name] = []

                for section, list_x in elements.items():
                    item = list_x[0][0]
                    if section == 'lvl_min':
                        if item is not None:
                            self.lvl_min[sector] = float(item)
                        else:
                            self.lvl_min[sector] = 0

                    elif section == 'lvl_max':
                        if item is not None:
                            self.lvl_max[sector] = float(item)
                        else:
                            self.lvl_max[sector] = 1000

                    elif section == 'min_sep':
                        if item is not None:
                            self.min_sep[sector] = float(item)
                        else:
                            self.min_sep[sector] = 8.0

                    elif section == 'frequency':
                        if item is not None:
                            self.frequency[sector] = float(item)
                        else:
                            self.frequency[sector] = '000.000'

                    elif section == 'local_ads':
                        if item is not None:
                            for point in list_x:
                                self.local_ads[sector].append((str(point[0])).upper())
                        else:
                            ads = []
                            self.local_ads[sector] = ads

                    elif section == 'release_required_ads':
                        if item is not None:
                            for point in list_x:
                                self.release_required_ads[sector].append((str(point[0])).upper())
                        else:
                            ads = []
                            self.release_required_ads[sector] = ads

                    elif section == 'sacta_mode':
                        if item is not None:
                            self.sacta_mode[sector] = (str(item)).upper()
                        else:
                            self.sacta_mode[sector] = 'PICT'

                    elif section == 'auto_departure':
                        if (str(item)) == 'MANUAL':
                            self.ifr_auto_approach[sector] = False
                        else:
                            self.ifr_auto_approach[sector] = True

                    elif section == 'limites':
                        if list_x[0][0] is not None:
                            for point in list_x:
                                lon, lat = self.coords[(str(point[0])).upper()]

                                self.boundaries[sector].append((lon, lat))
                        else:
                            pass

                    elif section == 'fijos_de_impresion':
                        if item is not None:
                            for point in list_x:
                                self.fijos_impresion[sector].append((str(point[0])).upper())
                        else:
                            pass

                    elif section == 'fijos_de_impresion_secundarios':
                        if item is not None:
                            for point in list_x:
                                self.fijos_impresion_secundarios[sector].append((str(point[0])).upper())
                        else:
                            pass
        except ValueError:
            logging.error("Unable to save Sectors data")

    def sacta(self, datos_escenario, transformation):
        try:
            for dat in datos_escenario.sacta_order:
                self.local_maps_order.append(dat)

            for map_section in datos_escenario.sacta.keys():
                self.local_maps[map_section] = []

                for key, value in datos_escenario.sacta[map_section].items():

                    if key == 'Arcos':
                        for sub_key, values in datos_escenario.sacta[map_section][key].items():
                            self.local_maps[map_section].append(transformation.arc(values[1::], self.set_maps_color(values[0]), self.Geo2NM))

                    elif key in ['Circunferencias', 'Circunferencia']:
                        for sub_key, values in datos_escenario.sacta[map_section][key].items():
                            self.local_maps[map_section].append(transformation.circumference(values[1::], self.set_maps_color(values[0]), self.Geo2NM))

                    elif key in ['Fijos', 'Simbolos', 'Textos']:
                        for sub_key, values in datos_escenario.sacta[map_section][key].items():
                            keys = [key, sub_key]

                            map_objects = transformation.text(values[1::], keys, self.set_maps_color(values[0]), self.Geo2NM)
                            self.local_maps[map_section].append(map_objects)

                    elif key in ['Circulos', 'Circulo', 'Circle', 'Circles']:
                        for sub_key, values in datos_escenario.sacta[map_section][key].items():
                            self.local_maps[map_section].append(transformation.circle(values[1::], self.set_maps_color(values[0]), self.Geo2NM))

                    elif key in ['Poligono', 'Poligonos', 'Polygon', 'Polygons']:
                        for sub_key, values in datos_escenario.sacta[map_section][key].items():
                            self.local_maps[map_section].append(transformation.polygon(values[1::], self.set_maps_color(values[0]), self.Geo2NM))
                    else:
                        for sub_key, values in datos_escenario.sacta[map_section][key].items():
                            map_objects = transformation.polyline(values[1::], self.set_maps_color(values[0]), self.Geo2NM)
                            self.local_maps[map_section].append(map_objects)
        except ValueError:
            logging.error("Unable to save SACTA data")


    def set_maps_color(self, color):
        if color is not None:
            return str(color)
        return 'white'

    def GetPointCoordinates(self, point_name):

        if point_name in self.coords.keys():
            return self.coords[point_name]
        elif re.match(r"X([-+]?(\d+(\.\d*)?|\d*\.\d+))Y([-+]?(\d+(\.\d*)?|\d*\.\d+))", point_name.upper()):
            v = re.match(r"X([-+]?(\d+(\.\d*)?|\d*\.\d+))Y([-+]?(\d+(\.\d*)?|\d*\.\d+))", point_name.upper()).groups()
            return float(v[0]), float(v[3])
        else:
            raise RuntimeError('Point %s not found in %s' % (point_name, self.file))

    def AdHasIfrRwys(self, code_id):
        return code_id in self.aerodromes.keys() \
               and len(self.aerodromes[code_id].rwy_direction_list) > 0

    def MagRotation(self, x, y):
        x_rm = cos(self.dec_mag) * x - sin(self.dec_mag) * y
        y_rm = sin(self.dec_mag) * x + cos(self.dec_mag) * y
        return x_rm, y_rm

    def DesMagRotation(self, x_rm, y_rm):
        x = cos(-(self.dec_mag)) * x_rm - sin(-(self.dec_mag)) * y_rm
        y = sin(-(self.dec_mag)) * x_rm + cos(-(self.dec_mag)) * y_rm
        return x, y

    def Geo2NM(self, lat, lon):
        x = self.arpcoords[0]+(lon+-self.x0) * self.geo2NMscale[0]
        y = self.arpcoords[1]+(lat-self.y0) * self.geo2NMscale[1]
        x_rm, y_rm = self.MagRotation(x, y)
        return x_rm, y_rm

    def NM2Geo(self, x, y):
        lat = self.y0 + (y-self.x0) / self.geo2NMscale[1]
        lon = self.x0 + (x-self.y0) / self.geo2NMscale[0]
        return lat, lon


def LoadFirs(path, escenario):
    root_esc = find_path(path, escenario)
    fir = None
    firs = None
    for esc in escenario:
        for f in [f for f in os.listdir(root_esc) if f == esc + '.xlsx']:
            f = os.path.join(root_esc, f)
            try:
                fir = FIR(f)
            except ValueError:
                logging.warning("Unable to read FIR file"+f, exc_info=True)
                continue

        if firs is None:
            firs = fir
        else:
            firs = Add_fir(firs, fir)

    return firs


def find_path(path, escenario):
    root_esc = None
    lst_path = path.split('/')
    lst_path = lst_path[::-1]

    for element in lst_path:
        position = path.find(element)
        root_path = path[0:position + len(element)]
        for filename in os.listdir(root_path.decode('utf8')):
            if os.path.basename(filename).split('.')[0] in escenario:
                root_esc = root_path
                break
        if root_esc is not None:
            print('Ruta Escenario: ' + root_path)
            break
    return root_esc


def Add_fir(firs, fir):
    firs.aerodromes = check_len_dict(firs.aerodromes, fir.aerodromes)
    firs.ifr_auto_approach = check_len_dict(firs.ifr_auto_approach, fir.ifr_auto_approach)
    firs.boundaries = check_len_dict(firs.boundaries, fir.boundaries)
    firs.coords = check_len_dict(firs.coords, fir.coords)
    firs.fijos_impresion = check_len_dict(firs.fijos_impresion, fir.fijos_impresion)
    firs.fijos_impresion_bahia = check_len_dict(firs.fijos_impresion_bahia, fir.fijos_impresion_bahia)
    firs.fijos_impresion_secundarios = check_len_dict(firs.fijos_impresion_secundarios, fir.fijos_impresion_secundarios)
    firs.frequency = check_len_dict(firs.frequency, fir.frequency)
    firs.holds = check_len_dict(firs.holds, fir.holds)
    firs.iafs = check_len_dict(firs.iafs, fir.iafs)
    firs.local_ads = check_len_dict(firs.local_ads, fir.local_ads)
    firs.local_maps = check_len_dict(firs.local_maps, fir.local_maps)
    firs.local_maps_order = check_len_dict(firs.local_maps_order, fir.local_maps_order)
    firs.lvl_max = check_len_dict(firs.lvl_max, fir.lvl_max)
    firs.lvl_min = check_len_dict(firs.lvl_min, fir.lvl_min)
    firs.min_sep = check_len_dict(firs.min_sep, fir.min_sep)
    firs.release_required_ads = check_len_dict(firs.release_required_ads, fir.release_required_ads)
    firs.sacta_mode = check_len_dict(firs.sacta_mode, fir.sacta_mode)
    firs.sectors = check_len_dict(firs.sectors, fir.sectors)

    return firs


def check_len_dict(firs_atributte, fir_atributte):

    if len(fir_atributte) == 0:
        pass

    elif isinstance(fir_atributte, dict):

        if len(fir_atributte.keys()) > 1:

            for key, value in fir_atributte.items():
                if key not in firs_atributte.keys():
                    firs_atributte[key] = value
        else:
            firs_atributte[fir_atributte.keys()[0]] = fir_atributte.values()[0]

    elif isinstance(fir_atributte, list):

        for value in fir_atributte:
            if value not in firs_atributte:
                firs_atributte.append(value)

    return firs_atributte


# TODO
# There is currently no support for lat/lon coordinates, so we are using
# the non-standard attribute 'pos' to store the cartesian coordinates of objects,
# rather than the aicm standard geo_lat and geo_lon

class ADHP:  # Aerodrome / Heliport
    def __init__(self, code_id, txt_name='', pos=None, val_elev=0):
        self.code_id = code_id
        self.txt_name = txt_name
        self.pos = pos
        self.val_elev = val_elev
        self.rwy_direction_list = []
        self.rwy_in_use = None

    def get_sid_dep(self, txt_desig, pista, park):
        for rwy in self.rwy_direction_list:
            if rwy.txt_desig == pista:
                for sid in rwy.sid_dict.values():
                    if sid.txt_desig == txt_desig:
                        try:
                            taxi_dep = rwy.dep_dict[park]
                        except:
                            taxi_dep = rwy.dep_dict[random.choice(list(rwy.dep_dict.keys()))]

                        return sid, taxi_dep, rwy.txt_desig
        return None, None, None

    def get_star(self, txt_desig, pista):
        for rwy in self.rwy_direction_list:
            if rwy.txt_desig == pista:
                return [star for star in rwy.star_dict.values()
                        if star.txt_desig == txt_desig][0]


class HOLD:
    # TODO this does not reflect AICM. We need to support the whole
    # procedure_leg in order to do this
    def __init__(self, fix, inbd_track=180, outbd_time=1, std_turns=True, min_FL=000, max_FL=999):
        self.fix = fix         # The fix on which this hold is based
        self.inbd_track = inbd_track  # Inbound track of the holding pattern
        self.outbd_time = outbd_time  # For how long to fly on the outbd track
        self.std_turns = std_turns   # Standard turns are to the right
        self.min_FL = min_FL        # minimun FL at the holding pattern
        self.max_FL = max_FL        # maximun FL at the holding pattern


class RWYDIRECTION:
    def __init__(self, txt_desig):
        self.txt_desig = txt_desig  # TXT_DESIG must have between 2 and 3 characters, of which the first 2 may be any
        # digit between 0 and 9. Examples: 09, 09L, 09R, 09C, 09T, etc..
        self.sid_dict = {}
        self.star_dict = {}
        self.lnd_dict = {}
        self.dep_dict = {}
        self.iap_dict = {}
        self.iaps = {}


class STAR:
    # TODO this only covers basic AICM attributes.
    # We need to support the whole procuedure_leg object in order to
    # to support things like SLP and vertical limitations
    def __init__(self, txt_desig, rte, points, Transformaciones, geo2NM, index=0):

        ord_lst = Transformaciones.findfix(rte, points, geo2NM, 0, False, 'STAR')

        self.txt_desig = txt_desig
        self.rte = Route.Route(Route.get_waypoints(ord_lst))
        i = 0
        for wp in self.rte:
            (x, y) = geo2NM(rte[i][1], rte[i][0])
            wp._pos = (x, y)
            i += 1
        if len(txt_desig) > 3:
            self.start_fix = txt_desig[:-2]
        else:
            self.start_fix = txt_desig

        self.index = index

    def __str__(self): return self.txt_desig


class SID:
    # TODO this only covers basic AICM attributes.
    # We need to support the whole procuedure_leg object in order to
    # to support things like SLP and vertical limitations
    def __init__(self, txt_desig, rte, points, Transformaciones, geo2NM, index=0):

        ord_lst = Transformaciones.findfix(rte, points, geo2NM, 0, False, 'SID')
        self.txt_desig = txt_desig
        self.rte = Route.Route(Route.get_waypoints(ord_lst))

        i = 0
        for wp in self.rte:

            (x, y) = geo2NM(rte[i][1], rte[i][0])
            i += 1
            wp._pos = (x, y)

        if len(txt_desig) > 3:
            self.end_fix = txt_desig[:-2]
        else:
            self.end_fix = txt_desig
        self.index = index

    def __str__(self): return self.txt_desig


class LND:
    # TODO this only covers basic AICM attributes.
    # We need to support the whole procuedure_leg object in order to
    # to support things like SLP and vertical limitations
    def __init__(self, txt_desig, rte, points, Transformaciones, geo2NM):

        ord_lst = Transformaciones.findfix(rte, points, geo2NM, 1000, True, 'LND')

        self.txt_desig = txt_desig
        self.rte = Route.Route(Route.get_waypoints(ord_lst))
        i = 0
        for wp in self.rte:
            (x, y) = geo2NM(rte[i][1], rte[i][0])
            wp._pos = (x, y)
            i += 1

        self.txt_fix = txt_desig

    def __str__(self): return self.txt_desig


class DEP:
    # TODO this only covers basic AICM attributes.
    # We need to support the whole procuedure_leg object in order to
    # to support things like SLP and vertical limitations
    def __init__(self, txt_desig, rte, points, Transformaciones, geo2NM):

        ord_lst = Transformaciones.findfix(rte, points, geo2NM, 1000, True, 'DEP')

        self.txt_desig = txt_desig
        self.rte = Route.Route(Route.get_waypoints(ord_lst))
        i = 0
        for wp in self.rte:
            (x, y) = geo2NM(rte[i][1], rte[i][0])
            wp._pos = (x, y)
            i += 1

        self.txt_fix = txt_desig

    def __str__(self): return self.txt_desig


if __name__ == "__main__":
    FIR('/temp/radisplay/pasadas/Ruta-Convencional/Ruta-Convencional.fir')
