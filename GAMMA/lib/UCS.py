#!/usr/bin/python
# -*- coding:iso8859-15 -*-
# $Id: UCS.py 2382 2007-06-01 17:19:14Z rodrigo $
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
"""Classes used by the air traffic controller's interface of GAMMA"""

from RaDisplay import *  # This also imports all RaElements classes
import Aircraft
import Route
from RaElements import RaBahia
from RaElements import ATCBahia


class UCS(RaDisplay):
    """Air Traffic Controllers' radar display and user interface"""

    def __init__(self, conf, title, icon_path, fir, tlpv, sector, flights, disp_number, mode='atc',
                 display_remote=None):
        """Instantiate a Pseudopilot Radar Display
        
        title - window title
        icon_path - path to the windows task bar icon
        fir -- fir object
        sector -- name of the sector to work with
        """
        self.display_remote = display_remote
        self.conf = conf
        self.toolbar_height = 60  # Pseudopilot display toolbar height
        self._flights_tracks = {}
        self._tracks_flights = {}
        layout_str = "Layout" + str(disp_number)
        sector = self.conf.read_option(layout_str, "sector", sector, 'string')
        self.mode = mode
        self.smrOn = False

        RaDisplay.__init__(self, self.conf, title, icon_path, fir, tlpv, sector, self.toolbar_height, disp_number)

        self.flights = flights
        for f in self.flights:
            vt = VisTrack(self, self.vt_handler, self.do_scale, self.undo_scale)
            vt.adep = f.adep
            vt.ades = f.ades
            vt.local_dep = (vt.adep in self.fir.local_ads[sector.split(',')[0]])
            vt.local_des = (vt.ades in self.fir.local_ads[sector.split(',')[0]])
            # Setting mode implicitly configures label
            vt.rules = f.fr
            if self.correlar_off:
                vt.mode = 'atc-nocorrel'
            else:
                vt.mode = 'atc'
            vt.l_font_size = self.label_font_size
            vt.cfl = f.cfl
            self.tracks.append(vt)
            self._flights_tracks[f] = vt
            self._tracks_flights[vt] = f

        self.killed_flights = []
        self.fs_zone = {}
        self.fs_line = {}
        self.t = datetime.datetime.today()
        self.synchronised = False
        self.last_update = self.t - datetime.timedelta(seconds=5)

        self.routes = []  # List of tracks whose routes are displayed
        self.waypoints = []  # List of tracks whose waypoints are displayed 

        self.speed_vector_var = tix.IntVar()
        self.speed_vector_var.set(0)
        self.clock_speed_var = tix.DoubleVar()
        self.clock_speed_var.set(1.0)

        self.l2_onoff_var = tix.BooleanVar()
        self.l2_onoff_var.set(True)

        self.l3_onoff_var = tix.BooleanVar()
        self.l3_onoff_var.set(True)

        self.l4_onoff_var = tix.BooleanVar()
        self.l4_onoff_var.set(False)

        self.toolbar = ventana_auxiliar(self)
        self.update_tracks()

        offset = 0
        delta = 5

        self.giw = GeneralInformationWindow(self, fir.sectors, sector.split(','), position=(219, -11))
        offset += delta
        # self.clock=RaClock(self.c,position=[offset, offset])
        self.clock = RaClock(self.c, position=[1700, 40])
        self.clock.configure(time='%02d:%02d:%02d' % (self.t.hour, self.t.minute, self.t.second))
        offset += delta

        self.windrose = RaWindRose(self.c, position=[0, 0])
        self.windrose.configure(wind_spd='20', wind_dir=0.0, metar='')
        offset += delta

        self.coor_tabular = CoorTabular(self, self.c, mode='atc', position=[240, 40])
        self.coor_tabular.adjust(0, 32, 0, 0)
        self.preact_tabular = PreactTabular(self, self.c, mode='atc', position=[750, 40])
        self.preact_tabular.adjust(0, 32, 0, 0)
        self.act_tabular = ActTabular(self, self.c, mode='atc', position=[1240, 40])
        self.act_tabular.adjust(0, 32, 0, 0)

        if 'LEST' in self.fir.aerodromes:
            self.alarmNoCorr_tab = AlarmNoCorrTabular(self, self.c, mode='atc', position=[240, 200])
            self.alarmNoCorr_tab.adjust(0, 20, 0, 0)

        if self.fir.sacta_mode[self.sector.split(',')[0]] == 'OSF':
            role_gnd = role_lcl = False
            for sector in self.sector.split(','):
                if sector.find('GMC') > -1:
                    role_gnd = True
                if sector.find('TWR') > -1:
                    role_lcl = True
            if role_gnd and role_lcl:
                self.fichas_tabular = RaBahia(self, 'CLR+GND+LCL')
                self.predesp_tabular = RaBahia(self, 'CLR')
            elif role_gnd:
                self.fichas_tabular = RaBahia(self, 'CLR+GND')
                self.predesp_tabular = RaBahia(self, 'CLR')
            elif role_lcl:
                self.fichas_tabular = RaBahia(self, 'LCL')
                self.predesp_tabular = RaBahia(self, 'CLR')
            else:
                self.fichas_tabular = RaBahia(self, 'CLR+GND+LCL')
                self.predesp_tabular = RaBahia(self, 'CLR')
        else:
            self.atc_bahia = ATCBahia(self)
            layout_str = "Layout" + str(self.disp_number)
            geometry = self.conf.read_option(layout_str, "atc_bahia_geometry", '0x0+0+0', 'string')
            self.atc_bahia.wm_geometry(geometry)
            self.atc_bahia.update_idletasks()
            self.atc_bahia.wm_state('zoomed')
            self.atc_bahia.update_idletasks()
        # self.dep_tabular.hide()

        # Get stored values to show/hide the local maps
        for map_name in self.fir.local_maps:
            self.toolbar.var_ver_localmap[map_name].set(self.conf.read_option(layout_str, map_name, False, "bool"))

        # Get stored values to show/hide the auxiliary tabs (Departures)
        coor_tab = self.conf.read_option("Aux_Tabs", "Coor_tabular", True, "bool")
        if coor_tab:
            self.coor_tabular.show()
        else:
            self.coor_tabular.hide()

        # Get stored values to show/hide the local maps
        for map_name in self.fir.local_maps:
            self.toolbar.var_ver_localmap[map_name].set(self.conf.read_option(layout_str, map_name, False, "bool"))

        # Get stored values to show/hide the auxiliary tabs (Departures)
        preact_tab = self.conf.read_option("Aux_Tabs", "Preact_tabular", True, "bool")
        if preact_tab:
            self.preact_tabular.show()
        else:
            self.preact_tabular.hide()

        act_tab = self.conf.read_option("Aux_Tabs", "Act_tabular", True, "bool")
        if act_tab:
            self.act_tabular.show()
        else:
            self.act_tabular.hide()

        layout_str = "Layout" + str(self.disp_number)
        if self.fir.sacta_mode[self.sector] == 'OSF':
            predesp_tab = self.conf.read_option(layout_str, "Predesp_tabular", True, "bool")
            if predesp_tab:
                self.predesp_tabular.show()
            else:
                self.predesp_tabular.hide()

            fichas_tab = self.conf.read_option(layout_str, "fichas_tabular", True, "bool")
            if fichas_tab:
                self.fichas_tabular.show()
            else:
                self.fichas_tabular.hide()
        else:
            # bahia_tab = self.conf.read_option("Aux_Tabs","atc_bahia",True,"bool")
            self.atc_bahia.showed = self.conf.read_option(layout_str, "atc_bahia", True, 'bool')
            if self.atc_bahia.showed:
                self.atc_bahia.show()
            else:
                self.atc_bahia.hide()

        # Scale and center done in RaDisplay
        # self.center_x = self.width/2
        # self.center_y = (self.height-40.)/2
        # self.get_scale()
        self.reposition()
        self.toolbar.redraw()
        self.redraw()
        self.separate_labels()
        self.c.master.bind('<F7>', self.imprimir_ficha)

    def imprimir_ficha(self, e=None):
        for radisp in self.master.display:
            if radisp.selected_flight != None:
                radisp.atc_bahia.insertar_ficha(self.selected_flight)

    def process_message(self, m):
        def update_flight(new):
            if new.callsign in self.killed_flights:
                return
            # Check whether this is a new flight
            if new.callsign not in [f.callsign for f in self.flights]:
                vt = VisTrack(self, self.vt_handler, self.do_scale, self.undo_scale)
                vt.adep = new.adep
               # vt.ades = new.ades
                sector_list = self.sector.split(",")
                vt.local_dep = False
                for sector in sector_list:
                    if (vt.adep in self.fir.local_ads[sector]):
                        vt.local_dep = (vt.adep in self.fir.local_ads[sector])
              #  vt.local_des = (vt.ades in self.fir.local_ads[self.sector])
                # Setting mode implicitly configures label
                if self.correlar_off:
                    vt.mode = 'atc-nocorrel'
                else:
                    vt.mode = 'atc'
                vt.l_font_size = self.label_font_size
                vt.cfl = new.cfl

                self.tracks.append(vt)
                self._flights_tracks[new] = vt
                self._tracks_flights[vt] = new
                self.flights.append(new)
                return new

            else:  # Otherwise we are updating
                old = [f for f in self.flights if f.uid == new.uid][0]
                for name, value in new.__dict__.items():
                    setattr(old, name, value)
                return old

        def reload_flights(flights, time):

            self.clock.configure(time='%02d:%02d:%02d' % (time.hour, time.minute, time.second))
            self.last_update = time - datetime.timedelta(seconds=5)

            for vt in self._tracks_flights:
                vt.destroy()

            self.flights = flights

            self.tracks = []
            self._flights_tracks = {}
            self._tracks_flights = {}

            for f in self.flights:
                vt = VisTrack(self, self.vt_handler, self.do_scale, self.undo_scale)
                vt.adep = f.adep
                vt.ades = f.ades
                vt.local_dep = (vt.adep in self.fir.local_ads[self.sector])
                vt.local_des = (vt.ades in self.fir.local_ads[self.sector])
                # Setting mode implicitly configures label
                vt.rules = f.fr
                if self.correlar_off:
                    vt.mode = 'atc-nocorrel'
                else:
                    vt.mode = 'atc'
                vt.l_font_size = self.label_font_size
                vt.cfl = f.cfl
                self.tracks.append(vt)
                self._flights_tracks[f] = vt
                self._tracks_flights[vt] = f

            self.killed_flights = []

            self.reposition()
            self.toolbar.redraw()
            self.redraw()
            self.separate_labels()

            if self.fir.sacta_mode[self.sector] == 'OSF':
                self.fichas_tabular.update()
                self.predesp_tabular.update()
            else:
                if self.atc_bahia.showed:
                    self.atc_bahia.update()

            self.coor_tabular.update()
            self.preact_tabular.update()
            self.act_tabular.update()

            # SMR LEST. No Correlados tab update
            if 'LEST' in self.fir.aerodromes:
                self.alarmNoCorr_tab.update()

        def step_update_flight(flight_update):
            if flight_update.callsign in self.killed_flights: return
            old = [f for f in self.flights if f.callsign == flight_update.callsign][0]
            old.pos = flight_update.pos
            old.lvl = flight_update.lvl
            old.cfl = flight_update.cfl
            old.ias = flight_update.ias
            old.ground_spd = flight_update.ground_spd
            old.hdg = flight_update.hdg
            old.track = flight_update.track
            old.pof = flight_update.pof
            return old

        if m['message'] == 'squawk_ident':
            flight = [f for f in self.flights if f.callsign == m['flight'].callsign][0]
            self._flights_tracks[flight].flash_p(0)

        if m['message'] == 'time':
            t = m['data']
            self.update_clock(t)
            self.t = t
            if not self.synchronised:
                self.last_update = self.t - datetime.timedelta(seconds=1)
                self.synchronised = True

        if m['message'] == 'update':
            if self.updating:
                print("Not update")
                return
            self.updating = True
            flight_updates = m['flight_updates']
            for flight_update in flight_updates: step_update_flight(flight_update)
            complete_flight_updates = m['complete_flight_updates']
            for complete_flight_update in complete_flight_updates:
                f = update_flight(complete_flight_update)  # Returns the updated flight
                if f is not None:
                    self.update_track(f)
            self.write_flightstrips_file()
            if self.disp_number == 1:
                self.write_Cesium_file()
            self.wind = m['wind']
            self.metar = m['metar']
            self.update_wind(self.wind, self.metar)
            self.giw.qnh = m['qnh']
            self.radar_off = m['radar_off']
            self.correlar_off = m['correlar_off']
            # JRAR: Why stop separating labels?
            # self.stop_separating = True
            if self.fir.sacta_mode[self.sector.split(",")[0]] == 'OSF':
                if self.disp_number == 1:
                    self.fichas_tabular.update()
                    self.predesp_tabular.update()
            else:
                if self.atc_bahia.showed:
                    self.atc_bahia.update()

            self.coor_tabular.update()
            self.preact_tabular.update()
            self.act_tabular.update()

            # SMR LEST. No Correlados tab update
            if 'LEST' in self.fir.aerodromes:
                self.alarmNoCorr_tab.update()

            if (self.t - self.last_update).seconds >= self.refresco:
                self.update()
                self.last_update = self.t
            self.updating = False

        if m['message'] == 'update_complete_flight':
            complete_flight_updates = m['complete_flight_updates']
            for complete_flight_update in complete_flight_updates:
                f = update_flight(complete_flight_update)  # Returns the updated flight
                if f is not None:
                    self.update_track(f)

        if m['message'] == 'update_flight':
            f = update_flight(m['flight'])  # Returns the updated flight
            if f is not None:
                self.update_track(f)
        if m['message'] == "restart":
            reload_flights(m['flights'], m['init_time'])

        if m['message'] == 'update_strip':
            f = update_flight(m['flight'])  # Returns the updated flight
            if f is not None:
                self.update_track(f)
            if self.fir.sacta_mode[self.sector.split(",")[0]] == 'OSF':
                if self.disp_number == 1:
                    self.fichas_tabular.update_strip(m['flight'])
                    self.predesp_tabular.update_strip(m['flight'])
            else:
                if self.atc_bahia.showed:
                    self.atc_bahia.update_strip(m['flight'])

        if m['message'] == 'kill_flight':
            try:
                f = [f for f in self.flights if f.callsign == m['cs']][0]
            except:
                return
            self.flights.remove(f)
            ###################### If the pseudopilot remove the track, the strip is deleted in the UCS_bahia
            try:
                self.atc_bahia.remove_fs(f)
            except:
                pass
            ######################
            vt = self._flights_tracks[f]
            vt.destroy()
            del self._flights_tracks[f]
            del self._tracks_flights[vt]
            self.tracks.remove(vt)
            self.killed_flights.append(m['cs'])

    def toggle_select(self, f):
        for radisp in self.master.display:
            canvas = radisp.c
            flight = [fl for fl in radisp.flights if fl.callsign == f.callsign][0]
            vt = radisp._flights_tracks[flight]
            remove_flag = (radisp.selected_track != None)
            add_flag = (radisp.selected_track != vt)
            if remove_flag:
                try:
                    radisp.selected_track.selected = False
                except:
                    logging.warning('Unable to unselect track')
                radisp.selected_track = None
                radisp.selected_flight = None
            # If current track was not selected already, select it
            if add_flag:
                vt.selected = True
                radisp.selected_track = vt
                radisp.selected_flight = flight

    def delete_routes(self, e=None):
        for track in self.tracks:
            self.c.delete(track.cs + 'fpr')
            self.c.delete(track.cs + 'wp')
            self.routes = []
            self.waypoints = []

    def draw_fpr(self, track):
        canvas = self.c
        canvas.delete(track.callsign + 'fpr')
        canvas.delete(track.callsign + 'wp')
        line = ()
        # TODO This must be changed now that UCS will not have direct info from the Aircraft
        if track.to_do == 'fpr':
            line = line + self.do_scale(track.pos)
        for a in [wp for wp in track.route if wp.type == Route.WAYPOINT]:
            if a.fix == '_LLZ': break
            try:
                pto = self.do_scale(a.pos())
            except:
                continue
            if a.fix[0] != '_' or a.fix in self.fir.iaps.keys():
                try:
                    eto = '%02d:%02d' % (a.eto.hour, a.eto.minute)
                except:
                    eto = ''
                if len(a.fix) <= 5:
                    canvas.create_text(pto, text=a.fix, fill='orange', tag=track.callsign + 'fpr', anchor=tix.SE,
                                       font='-*-Helvetica-*--*-10-*-')
                    canvas.create_text(pto, text=eto, fill='orange', tag=track.callsign + 'fpr', anchor=tix.NE,
                                       font='-*-Helvetica-*--*-10-*-')
            line = line + pto
        if len(line) > 3: canvas.create_line(line, fill='orange', tags=track.callsign + 'fpr')
        self.routes.append(track)
        self.c.lift(track.callsign + 'fpr')
        self.c.lift('track')
        # self.master.delete_routes

    def show_hide_fpr(self, track):
        canvas = self.c
        do_scale = self.do_scale
        if canvas.itemcget(track.callsign + 'fpr', "fill") == 'orange':
            canvas.delete(track.callsign + 'fpr')
            self.routes.remove(track)
        else:
            self.draw_fpr(track)

    def draw_way_point(self, track):
        canvas = self.c
        do_scale = self.do_scale

        canvas.delete(track.callsign + 'fpr')
        canvas.delete(track.callsign + 'wp')
        line = ()
        # TODO must be changed now that UCS will not have info from the actual aircraft
        if track.to_do == 'fpr':
            line = line + do_scale(track.pos)
        for a in [wp for wp in track.route if wp.type == Route.WAYPOINT]:
            try:
                pto = do_scale(a.pos())
            except:
                continue
            if a.fix[0] != '_':
                try:
                    eto = '%02d:%02d' % (a.eto.hour, a.eto.minute)
                except:
                    eto = ''
                canvas.create_text(pto, text=a.fix, fill='yellow', tag=track.callsign + 'wp', anchor=tix.SE,
                                   font='-*-Helvetica-*--*-10-*-')
                canvas.create_text(pto, text=eto, fill='yellow', tag=track.callsign + 'wp', anchor=tix.NE,
                                   font='-*-Helvetica-*--*-10-*-')
            line = line + pto
        if len(line) > 3: canvas.create_line(line, fill='yellow', tags=track.callsign + 'wp')
        size = 2
        for a in track.route:
            (rect_x, rect_y) = do_scale(a.pos())
            point_ident = canvas.create_rectangle(rect_x - size, rect_y - size, rect_x + size, rect_y + size,
                                                  fill='yellow', outline='yellow', tags=track.callsign + 'wp')

            def clicked_on_waypoint(e, point_coord=a.pos(), point_name=a.fix):
                # Display window offering "Direct to..." and "Cancel" options.
                track.last_lad = e.serial
                win = tix.Frame(canvas)
                id_avo = tix.Label(win, text=track.callsign, bg='blue', fg='white')
                id_pto = tix.Entry(win, width=8, justify=tix.CENTER)
                id_pto.insert(0, point_name)
                but_direct = tix.Button(win, text="Dar directo")
                but_cancel = tix.Button(win, text="Cancelar")
                id_avo.grid(row=0, column=0, columnspan=1, sticky=tix.W + tix.E)
                id_pto.grid(row=1, column=0, columnspan=1, sticky=tix.W + tix.E)
                but_direct.grid(row=2, column=0, columnspan=1, sticky=tix.W + tix.E)
                but_cancel.grid(row=3, column=0, columnspan=1, sticky=tix.W + tix.E)
                win_identifier = canvas.create_window(e.x, e.y, window=win)

                def close_win(ident=win_identifier):
                    canvas.delete(ident)

                def direct_to():
                    pto = id_pto.get()
                    # Caso de dar directo al punto seleccionado
                    if pto == point_name:
                        # print "Selected plane should fly direct to point", point_coord
                        for i in range(len(track.route)):
                            if point_coord == track.route[i].pos():
                                aux = track.route[i:]
                        # TODO all of this must be rewritten, pending
                        # proper implementation of TLPV. Currently we are only
                        # showing the actual aircraft's route
                        # track.set_route(aux)
                        close_win()
                        canvas.delete(track.callsign + 'wp')
                    else:
                        aux = None
                        # Si es un punto intermedio de la ruta, lo detecta
                        for i in range(len(track.route)):
                            if track.route[i][1] == pto.upper():
                                aux = track.route[i:]
                                # Si no est� en la ruta, insertamos el punto como n 1
                        if aux == None:
                            for [nombre, coord] in self.fir.coords.items():
                                if nombre == pto.upper():
                                    aux = [[coord, nombre, '']]
                                    # print "Selected plane should fly direct to point", nombre,coord
                                    for a in track.route:
                                        aux.append(a)
                                        # Si no encuentra el punto, fondo en rojo y no hace nada
                        if aux == None:
                            id_pto.config(bg='red')
                            # print 'Punto ',pto.upper(),' no encontrado'
                        else:
                            # TODO all of this must be rewritten, pending
                            # proper implementation of TLPV. Currently we are only
                            # showing the actual aircraft's route
                            # track.set_route(aux)
                            close_win()
                            canvas.delete(track.callsign + 'wp')

                but_cancel['command'] = close_win
                but_direct['command'] = direct_to

            canvas.tag_bind(point_ident, "<1>", clicked_on_waypoint)
        self.waypoints.append(track)
        self.c.lift(track.callsign + 'wp')
        self.c.lift('track')

    def show_hide_way_point(self, track):
        canvas = self.c
        do_scale = self.do_scale

        if canvas.itemcget(track.callsign + 'wp', "fill") == 'yellow':
            canvas.delete(track.callsign + 'wp')
            self.waypoints.remove(track)
            return

        self.draw_way_point(track)

    def change_size(self, e):
        RaDisplay.change_size(self, e)
        self.toolbar.redraw()

    def update(self):
        # def after_tracks(x):
        #    self.c.lift('track')
        #    self.c.lift('plot')  # Otherwise the most recent history dot comes above
        # and prevents correct clicking of the plot
        #    RaDisplay.update(self)
        # threads.deferToThread(self.update_tracks).addCallback(after_tracks)
        self.update_tracks()
        self.c.lift('track')
        self.c.lift('plot')
        RaDisplay.update(self)
        # after_tracks(True)
        self.update_clock()

    def update_clock(self, t=None):
        if t == None:
            t = self.t
        else:
            self.t = t
        self.clock.configure(time='%02d:%02d:%02d' % (t.hour, t.minute, t.second))

    def update_wind(self, wind, metar):
        self.windrose.configure(wind_spd='%02d' % wind[0], wind_dir=(wind[1] + 180.0) % 360.0, metar=metar)

    def update_tracks(self):
        # If we update the tracks all at once from here, when we are dealing with
        # many of them it will take a long time and the display will feel sluggish
        # Instead we cycle through them inside a thread, and let the main thread
        # update the actual tracks in bunches of 30. This improves responsiveness
        # JRAR: remove sleep, it will probably make the responsiveness worse
        for i in range(len(self.flights)):
            self.update_track(self.flights[i])
            if not i % 5: self.c.update_idletasks()  # Let the display refresh for every n tracks
        return True

    def update_track(self, f):
        vt = self._flights_tracks[f]

        if f.pof in (Aircraft.GROUND, Aircraft.LANDED):
            vt.alt = 'GND'
        else:
            vt.alt = f.lvl

        vt.cs = f.callsign
        vt.release_atc_pos = f.release_atc_pos
        vt.wake = f.wake
        vt.ltype = f.type
        vt.lrwy = f.lrwy_atc
        vt.flight_phase = f.AirportElev
        if f.pof == Aircraft.GROUND:
            vt.echo = '   '
        else:
            vt.echo = f.campo_eco

        vt.stand_sid = f.stand_sid_atc
        if self.fir.AdHasIfrRwys(f.ades):
            vt.trans = ' ' + f.campo_trans
        else:
            vt.trans =  f.campo_trans
        vt.gs = f.ground_spd
        vt.osf_act = f.OSF_pof
        if self.fir.AdHasIfrRwys(f.ades) and f.pof == 'FLYING':
            try:
                [xy_llz, rdl, dist_ayuda, pdte_ayuda, alt_pista] = f.llz
                (rx, ry) = r(xy_llz, f.pos)  # Coordenadas relativas a la radioayuda
                dist_thr = rp((rx, ry))[0] - dist_ayuda
                vt.thr_nm = dist_thr
                vt.thr_min = dist_thr / f.ground_spd * 60.
            except:
                vt.thr_nm = ''
                vt.thr_min = ''
        else:
            vt.thr_nm = ''
            vt.thr_min = ''
        vt.mach = f.get_mach()
        vt.rules = f.fr
        vt.colat = f.colat
        vt.colat_app = f.colat_app
        # vt.r_speed= f.r_speed
        # vt.r_head= f.r_head
        # vt.r_rate= f.r_rate
        vt.hdg = f.hdg
        vt.track = f.track
        vt.rate = f.get_rate_descend()
        vt.ias = f.ias

        vt.adep = f.adep
        sector_list = self.sector.split(",")
        vt.local_dep = False
        for sector in sector_list:
            if (vt.adep in self.fir.local_ads[sector]):
                vt.local_dep = True
        vt.ades = f.ades
        vt.local_des = False
        for sector in sector_list:
            if (vt.ades in self.fir.local_ads[sector]):
                vt.local_des = True
        vt.type = f.type
        vt.radio_cs = f.radio_callsign
        if f.cfl != f.lvl:
            vt.cfl = f.cfl_c

        vt.arrow = f.cfl
        vt.rfl = f.rfl
        vt.ecl = f.ecl
        vt.tfl = f.tfl  # TFL IS A CONTROLLER CONCEPT, NOT AN AIRCRAFT VARIABLE

        vt.line_onoff = [True, True, self.l2_onoff_var.get(), self.l3_onoff_var.get(), self.l4_onoff_var.get(), True]

        if f.adep == 'LEST' and self.smrOn:  # Departures in LEST if SMR is On show only 1 line
            vt.line_onoff = [True, True, False, False, False, True]

        vt.flashing = f.trans_atc_pos
        # JRAR: Change from position assignment to sector assignment
        # if (f.atc_pos == None) or (f.atc_pos != self.pos_number): vt.assumed = False
        # if f.atc_pos == self.pos_number: vt.assumed = True
        if (f.atc_sector == None) or (f.atc_sector != self.sector): vt.assumed = False
        if f.atc_sector == self.sector: vt.assumed = True

        [x0, y0] = self.do_scale(f.pos)
        vt.coords(x0, y0, self.t)
        #       JRAR: code to implement radar or SACTA malfunctions (PCATS)
        if (f.lvl < self.select_FALT_varmin.get()) or (f.lvl > self.select_FALT_varmax.get()):
            vt.visible = False  # Temporary altitude filter at 1000 feet for the controlleR
        elif self.radar_off and f.pof == 'FLYING':
            vt.visible = False

        elif self.sector == 'LEGR' and vt.alt < 50.:
            vt.visible = False  # Temporary altitude filter at 5000 feet for LEGR

        # LEST departures if SMR is On are visibles but not assumed
        elif 'LEST' in self.sector and f.adep == 'LEST' and ((f.eobt - self.t) < (datetime.timedelta(minutes=10))) and self.smrOn:
            vt.assumed = True
            vt.visible = True
            vt.redraw_p()

        else:
            vt.visible = (f.pof not in (Aircraft.INACTIVE, Aircraft.LOADING)) and not (
                        f.pof == Aircraft.GROUND and f.spof == Aircraft.PARKED and f.pp_pos == None)
        # Setting mode implicitly redraws labels
        if self.correlar_off:
            vt.mode = 'atc-nocorrel'
        else:
            vt.mode = 'atc'
        # Label color update when:
        # 1. Dep and Lnd Aircraft. After last Sid point
        # 2. Dep or Overflight. If the Aircraft needs to do App procedure
        vt_color = vt.color.get_basecolor()
        if self.fir.AdHasIfrRwys(f.ades) and f.fr != 'VEH' and vt_color != vt.ASSUMED_COLOR_UCS:
            if self.fir.AdHasIfrRwys(f.adep) and (len(f.route) != 0 and f.star is not None and f.route[0].fix == f.star.start_fix) or f.to_do == 'app':
                vt.color.set(vt.ASSUMED_COLOR_UCS)
                vt.color_change()

        # Refresh Label to update Arrow (Next Aircraft Level)
        vt.refresh()

    def vt_handler(self, vt, item, action, value, e=None):
        RaDisplay.vt_handler(self, vt, item, action, value, e)
        f = self._tracks_flights[vt]
        if item == 'ecl':
            if action == 'update':
                self.sendMessage({"message": "set_ecl", "cs": f.callsign, "ecl": int(value)})
        if item == 'cfl_c':
            if action == 'update':
                self.sendMessage({"message": "set_cfl_c", "cs": f.callsign, "cfl": int(value)})
        if item == 'tfl':
            if action == 'update':
                self.sendMessage({"message": "set_tfl", "cs": f.callsign, "tfl": int(value)})
            if action == '<Double-Button-1>':
                vt.cfl = int(value)
                self.sendMessage({"message": "set_tfl", "cs": f.callsign, "tfl": int(value)})
                # TODO: JRAR Temporary fix, there shold be a SACTA (controller) cfl different from the pilot cfl
                # self.sendMessage({"message": "set_cfl", "cs": track.callsign, "cfl": int(value)})
        if item == 'plot':
            if action == '<Button-1>': self.show_hide_fpr(f)
        if item == 'cs':
            if action == '<Button-1>':
                pass
        # if item=='echo':
        #    if action=='<Button-3>':
        #        self.show_hide_way_point(track)

    def reposition(self):
        RaDisplay.reposition(self)
        r = self.routes[:]
        w = self.waypoints[:]
        self.delete_routes()
        for track in r:
            self.draw_fpr(track)
        for track in w:
            self.draw_way_point(track)

    def redraw(self):
        RaDisplay.redraw(self)
        self.update_tracks()

    def b1_cb(self, e):
        self.toolbar.close_windows()
        if not self.smrOn:
            RaDisplay.b1_cb(self, e)
        else:
            pass

    def b2_cb(self, e):
        self.toolbar.close_windows()
        if not self.smrOn:
            RaDisplay.b2_cb(self, e)
        else:
            pass

    def b3_cb(self, e):
        self.toolbar.close_windows()
        if not self.smrOn:
            RaDisplay.b3_cb(self, e)
        else:
            pass

    def play(self):
        pass

    def pause(self):
        pass

    def exit(self):
        #        self.clock.close()
        #        del (self.clock)
        # Save local map options
        tl = self.top_level
        tl.update_idletasks()
        layout_str = "Layout" + str(self.disp_number)
        if self.fir.sacta_mode[self.sector.split(",")[0]] == 'OSF':
            if self.disp_number == 1:
                self.conf.write_option(layout_str, "Predesp_tabular", self.predesp_tabular.showed)
                self.conf.write_option(layout_str, "fichas_tabular", self.fichas_tabular.showed)
        else:
            self.conf.write_option(layout_str, "atc_bahia", self.atc_bahia.showed)
            if self.atc_bahia.showed:
                self.atc_bahia.update_idletasks()
                self.conf.write_option(layout_str, "atc_bahia_geometry", self.atc_bahia.wm_geometry())
            self.atc_bahia.destroy()
        self.conf.write_option(layout_str, "sector", self.sector)
        for map_name in self.fir.local_maps:
            self.conf.write_option("Aux_Maps",map_name,bool(self.toolbar.var_ver_localmap[map_name].get()))
        RaDisplay.exit(self)

    def __del__(self):
        logging.debug("PpDisplay.__del__")


class ventana_auxiliar:
    def __init__(self, master):
        self.master = master
        self.conf = master.conf
        self.opened_windows = []
        self.vr = tix.IntVar()
        self.vr.set(master.draw_routes)
        self.vf = tix.IntVar()
        self.vf.set(master.draw_point)
        self.vfn = tix.IntVar()
        self.vfn.set(master.draw_point_names)
        self.vs = tix.IntVar()
        self.vs.set(master.draw_sector)
        self.vsl = tix.IntVar()
        self.vsl.set(master.draw_lim_sector)
        self.vt = tix.IntVar()
        self.vt.set(master.draw_tmas)
        self.vd = tix.IntVar()
        self.vd.set(master.draw_deltas)
        self.var_ver_localmap = {}
        self.var_ver_coor_tab = tix.IntVar()
        self.var_ver_predesp_tab = tix.IntVar()
        self.var_ver_preact_tab = tix.IntVar()
        self.var_ver_act_tab = tix.IntVar()
        self.var_ver_windrose = tix.IntVar()
        if master.fir.sacta_mode[master.sector.split(',')[0]] == 'OSF':
            self.var_ver_fichas_tab = tix.IntVar()
        else:
            self.var_ver_bahia_tab = tix.IntVar()

        for map_name in master.fir.local_maps:
            self.var_ver_localmap[map_name] = tix.IntVar()

        self.auto_sep = tix.IntVar()
        self.auto_sep.set(self.master.auto_separation)
        self.speed_vector_var = tix.IntVar()
        self.speed_vector_var.set(0)
        self.clock_speed_var = tix.DoubleVar()
        self.clock_speed_var.set(1.0)
        self.toolbar_id = None
        self.smrOn = master.smrOn

        # === Nuevas variables para estilo LEBL (botonera 4 filas) ===
        # Colores para sistema de toggle visual (estilo SACTA)
        self.NORMAL_BG = '#534d4d'
        self.NORMAL_FG = 'white'
        self.ACTIVE_BG = 'white'
        self.ACTIVE_FG = 'black'

        # Flags y IDs de ventanas emergentes (para toggle + cierre por clic en canvas)
        self._mapas_window_open = False
        self._tabs_window_open = False
        self._orient_window_open = False
        self._tamano_window_open = False
        self._mapas_window_id = None
        self._tabs_window_id = None
        self._orient_window_id = None
        self._tamano_window_id = None

        # Control global de botones activos
        self.active_buttons = []
        self.any_button_pressed = False

        # Placeholder (sin logica de refresco conectada)
        self.filterFGND = False

    # === INICIO close_windows ORIGINAL (comentado, reemplazado por version con IDs) ===
    # def close_windows(self):
    #     for w in self.opened_windows[:]:
    #         self.master.c.delete(w)
    #         self.opened_windows.remove(w)
    # === FIN close_windows ORIGINAL ===

    def close_windows(self):
        """Cierra ventanas emergentes y desactiva sus botones.
        Se llama desde b1_cb/b2_cb/b3_cb cuando se hace clic en el canvas,
        y tambien desde los propios botones toggle."""

        # Cerrar ventana de MAPAS
        if self._mapas_window_id:
            self.master.c.delete(self._mapas_window_id)
            if self._mapas_window_id in self.opened_windows:
                self.opened_windows.remove(self._mapas_window_id)
        self._mapas_window_open = False
        self._mapas_window_id = None

        # Cerrar ventana de TABS
        if self._tabs_window_id:
            self.master.c.delete(self._tabs_window_id)
            if self._tabs_window_id in self.opened_windows:
                self.opened_windows.remove(self._tabs_window_id)
        self._tabs_window_open = False
        self._tabs_window_id = None

        # Cerrar ventana de ORIENTACION
        if self._orient_window_id:
            self.master.c.delete(self._orient_window_id)
            if self._orient_window_id in self.opened_windows:
                self.opened_windows.remove(self._orient_window_id)
        self._orient_window_open = False
        self._orient_window_id = None

        # Cerrar ventana de TAMANO ETIQUETAS
        if self._tamano_window_id:
            self.master.c.delete(self._tamano_window_id)
            if self._tamano_window_id in self.opened_windows:
                self.opened_windows.remove(self._tamano_window_id)
        self._tamano_window_open = False
        self._tamano_window_id = None

        # Desactivar visualmente TODOS los botones que controlan ventanas
        botones_con_ventanas = []
        if hasattr(self, 'but_ver_maps'):
            botones_con_ventanas.append(self.but_ver_maps)
        if hasattr(self, 'but_ver_tabs'):
            botones_con_ventanas.append(self.but_ver_tabs)
        if hasattr(self, 'but_orient'):
            botones_con_ventanas.append(self.but_orient)
        if hasattr(self, 'but_tamano_etiq'):
            botones_con_ventanas.append(self.but_tamano_etiq)

        for btn in botones_con_ventanas:
            if hasattr(btn, 'toggle_state'):
                btn.toggle_state['active'] = False
                btn.configure(bg=self.NORMAL_BG, fg=self.NORMAL_FG)
                if btn in self.active_buttons:
                    self.active_buttons.remove(btn)

        # Actualizar el flag global
        self.any_button_pressed = len(self.active_buttons) > 0

    def create_toggle_button(self, parent, button_config, original_command=None):
        """Crea un boton con toggle visual (cambia de color al presionar)"""
        button_state = {'active': False}

        def toggle_and_execute():
            """Toggle visual + ejecutar comando original"""
            button_state['active'] = not button_state['active']

            if button_state['active'] and original_command is not None:
                button.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
                if button not in self.active_buttons:
                    self.active_buttons.append(button)
                self.any_button_pressed = len(self.active_buttons) > 0
            elif button_state['active'] and original_command is None:
                button.configure(bg=self.NORMAL_BG, fg=self.NORMAL_FG)
            else:
                button.configure(bg=self.NORMAL_BG, fg=self.NORMAL_FG)
                if button in self.active_buttons:
                    self.active_buttons.remove(button)
                self.any_button_pressed = len(self.active_buttons) > 0

            if original_command is not None:
                original_command()

        # Inyectar fuente bold por defecto si no se especifica una
        if 'font' not in button_config:
            button_config['font'] = ('TkDefaultFont', 9, 'bold')
        button = tix.Button(parent, **button_config)
        button.configure(command=toggle_and_execute,
                        bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        button.toggle_state = button_state

        return button

    def wrap_button_with_toggle(self, button):
        """Envuelve un boton existente con funcionalidad de toggle visual.
        Util para botones cuyo command se asigna despues de crearlos."""
        button_state = {'active': False}
        original_command_holder = {'func': None}

        def toggle_wrapper():
            """Toggle visual + ejecutar comando asignado"""
            button_state['active'] = not button_state['active']

            if button_state['active'] and original_command_holder['func'] is not None:
                button.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
                if button not in self.active_buttons:
                    self.active_buttons.append(button)
                self.any_button_pressed = len(self.active_buttons) > 0
            elif button_state['active'] and original_command_holder['func'] is None:
                button.configure(bg=self.NORMAL_BG, fg=self.NORMAL_FG)
            else:
                button.configure(bg=self.NORMAL_BG, fg=self.NORMAL_FG)
                if button in self.active_buttons:
                    self.active_buttons.remove(button)
                self.any_button_pressed = len(self.active_buttons) > 0

            if original_command_holder['func'] is not None:
                original_command_holder['func']()

        button.configure(bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        button.toggle_state = button_state
        button._original_command_holder = original_command_holder
        button._toggle_wrapper = toggle_wrapper

        # Sobrescribir __setitem__ para interceptar asignacion de command
        original_setitem = button.__setitem__

        def custom_setitem(key, value):
            if key == 'command':
                original_command_holder['func'] = value
                original_setitem(key, toggle_wrapper)
            else:
                original_setitem(key, value)

        button.__setitem__ = custom_setitem

    # === INICIO BOTONERA ORIGINAL (comentada, reemplazada por botonera LEBL 4 filas) ===
    # def redraw(self):
    #     master = self.master
    #     w = master.c
    #     ancho = master.width
    #     alto = master.height
    #     scale = master.scale
    #     w.delete(self.toolbar_id)
    #     MINIMUM_DISPLACEMENT = 80
    #     NORMAL_DISPLACEMENT = 10
    #     MAXIMUM_DISPLACEMENT = 3
    #     def set_displacement(mouse_pressed_button):
    #         if mouse_pressed_button == 1: return NORMAL_DISPLACEMENT
    #         elif mouse_pressed_button == 2: return MAXIMUM_DISPLACEMENT
    #         elif mouse_pressed_button == 3: return MINIMUM_DISPLACEMENT
    #     def b_izquierda(event):
    #         master.center_x += ancho / set_displacement(event.num)
    #         master.reposition()
    #     def b_derecha(event):
    #         master.center_x -= ancho / set_displacement(event.num)
    #         master.reposition()
    #     def b_arriba(event):
    #         master.center_y += alto / set_displacement(event.num)
    #         master.reposition()
    #     def b_abajo(event):
    #         master.center_y -= alto / set_displacement(event.num)
    #         master.reposition()
    #     MINIMUM_SCALE_FACTOR = 1.01
    #     NORMAL_SCALE_FACTOR = 1.1
    #     MAXIMUM_SCALE_FACTOR = 1.5
    #     LABEL_MIN_FONT_SIZE = 8
    #     LABEL_MAX_FONT_SIZE = 12
    #     LABEL_SIZE_STEP = 1
    #     def set_zoom_scale_on_event(event_number=1):
    #         if event_number == 3: return MINIMUM_SCALE_FACTOR
    #         elif event_number == 2: return MAXIMUM_SCALE_FACTOR
    #         elif event_number == 1: return NORMAL_SCALE_FACTOR
    #     def b_zoom_mas(event):
    #         master.scale *= set_zoom_scale_on_event(event.num)
    #         master.reposition()
    #     def b_zoom_menos(event):
    #         master.scale /= set_zoom_scale_on_event(event.num)
    #         master.reposition()
    #     def b_standard():
    #         master.center_x = ancho / 2
    #         master.center_y = (alto - 40.) / 2
    #         master.get_scale()
    #         master.reposition()
    #     def b_tamano_fichas(event):
    #         if event.num == 1: step_increment = LABEL_SIZE_STEP
    #         elif event.num == 3: step_increment = -LABEL_SIZE_STEP
    #         elif event.num == 2: step_increment = LABEL_MIN_FONT_SIZE
    #         font_size = master.label_font_size
    #         font_size += step_increment
    #         if font_size > LABEL_MAX_FONT_SIZE: font_size = LABEL_MIN_FONT_SIZE
    #         elif font_size < LABEL_MIN_FONT_SIZE: font_size = LABEL_MAX_FONT_SIZE
    #         master.label_font_size = font_size
    #         for vt in self.master.tracks:
    #             vt.l_font_size = font_size
    #         master.label_font.configure(size=master.label_font_size)
    #     def b_show_hide_localmaps():
    #         master.local_maps_shown = []
    #         for map_name in master.fir.local_maps:
    #             try:
    #                 if self.var_ver_localmap[map_name].get() != 0:
    #                     master.local_maps_shown.append(map_name)
    #                     self.master.maps[map_name].show()
    #                 else:
    #                     self.master.maps[map_name].hide()
    #             except:
    #                 logging.debug("Unable to show/hide localmaps", exc_info=True)
    #     b_show_hide_localmaps()
    #     def ver_detalles():
    #         sel = self.master.selected_track
    #         if sel == None:
    #             RaDialog(w, label='Ver Detalles', text='No hay ningun vuelo seleccionado')
    #             return
    #         RaDialog(self.master.c, label=sel.cs + ': Detalles',
    #                  text='Origen: ' + sel.adep + '\tDestino: ' + sel.ades +
    #                       '\nTipo:   ' + sel.type.ljust(4) + '\tRFL:     ' + str(int(sel.rfl)) +
    #                       '\nCallsign: ' + sel.radio_cs)
    #     ventana = tix.Frame(w, bg='gray', width=ancho)
    #     grid_column = 0
    #     self.but_orient = tix.Button(ventana, text=master.orient.upper())
    #     self.but_orient.grid(row=0, column=grid_column)
    #     ... (resto de botonera original de 1 fila)
    #     self.but_smr = tix.Button(ventana, text='SMR OFF', command=smr)
    #     grid_column += 1
    #     self.but_smr.grid(row=0, column=grid_column)
    #     if 'LEST' in master.fir.aerodromes.keys():
    #         self.but_smr ['state'] = tix.NORMAL
    #     else:
    #         self.but_smr ['state'] = tix.DISABLED
    # === FIN BOTONERA ORIGINAL ===

    def redraw(self):
        """Botonera estilo LEBL/SACTA con 4 filas de botones"""
        master = self.master
        w = master.c
        ancho = master.width
        alto = master.height
        scale = master.scale

        w.delete(self.toolbar_id)

        # ===== CONFIGURACION DE TAMANOS DE BOTONES =====
        BUTTON_HEIGHT = 1
        BUTTON_HEIGHT_PX = 25
        BUTTON_WIDTH_NORMAL = 8
        BUTTON_WIDTH_HALF = 4
        BUTTON_FONT = ('TkDefaultFont', 9, 'bold')
        SMALL_FONT = ('TkDefaultFont', 8, 'bold')

        MINIMUM_DISPLACEMENT = 80
        NORMAL_DISPLACEMENT = 10
        MAXIMUM_DISPLACEMENT = 3

        def set_displacement(mouse_pressed_button):
            if mouse_pressed_button == 1:
                return NORMAL_DISPLACEMENT
            elif mouse_pressed_button == 2:
                return MAXIMUM_DISPLACEMENT
            elif mouse_pressed_button == 3:
                return MINIMUM_DISPLACEMENT

        def b_izquierda(event):
            master.center_x += ancho / set_displacement(event.num)
            master.reposition()

        def b_derecha(event):
            master.center_x -= ancho / set_displacement(event.num)
            master.reposition()

        def b_arriba(event):
            master.center_y += alto / set_displacement(event.num)
            master.reposition()

        def b_abajo(event):
            master.center_y -= alto / set_displacement(event.num)
            master.reposition()

        MINIMUM_SCALE_FACTOR = 1.01
        NORMAL_SCALE_FACTOR = 1.1
        MAXIMUM_SCALE_FACTOR = 1.5

        LABEL_MIN_FONT_SIZE = 8
        LABEL_MAX_FONT_SIZE = 12
        LABEL_SIZE_STEP = 1

        def set_zoom_scale_on_event(event_number=1):
            if event_number == 3:
                return MINIMUM_SCALE_FACTOR
            elif event_number == 2:
                return MAXIMUM_SCALE_FACTOR
            elif event_number == 1:
                return NORMAL_SCALE_FACTOR

        def b_zoom_mas(event):
            master.scale *= set_zoom_scale_on_event(event.num)
            master.reposition()
            update_scale_display()

        def b_zoom_menos(event):
            master.scale /= set_zoom_scale_on_event(event.num)
            master.reposition()
            update_scale_display()

        def b_standard():
            master.center_x = ancho / 2
            master.center_y = (alto - 40.) / 2
            master.get_scale()
            master.reposition()
            update_scale_display()

        def scale_to_nm(scale):
            """Convierte valor de scale a millas nauticas"""
            if scale == 0:
                return 0.0
            nm_value = (469.7 * 0.84) / scale
            return nm_value

        def update_scale_display():
            """Actualiza el display de escala de zoom en formato NM"""
            nm_value = scale_to_nm(master.scale)
            scale_text = "%.1f NM" % nm_value
            self.distance_var.set(scale_text)

        def b_show_hide_localmaps():
            master.local_maps_shown = []
            for map_name in master.fir.local_maps:
                try:
                    if self.var_ver_localmap[map_name].get() != 0:
                        master.local_maps_shown.append(map_name)
                        self.master.maps[map_name].show()
                    else:
                        self.master.maps[map_name].hide()
                except:
                    logging.debug("Unable to show/hide localmaps", exc_info=True)

        # TODO: To show maps from FIR file at start
        b_show_hide_localmaps()
        self.b_show_hide_localmaps = b_show_hide_localmaps

        def ver_detalles():
            """Show a dialog to view details of the selected flight"""
            sel = self.master.selected_track
            if sel == None:
                RaDialog(w, label='Ver Detalles', text='No hay ningun vuelo seleccionado')
                return
            RaDialog(self.master.c, label=sel.cs + ': Detalles',
                     text='Origen: ' + sel.adep +
                          '\tDestino: ' + sel.ades +
                          '\nTipo:   ' + sel.type.ljust(4) +
                          '\tRFL:     ' + str(int(sel.rfl)) +
                          '\nCallsign: ' + sel.radio_cs)

        # === FUNCIONES PARA MOVIMIENTO DIAGONAL DE ETIQUETAS ===
        def b_arriba_izquierda(event):
            """Mueve etiquetas en diagonal arriba-izquierda"""
            from math import sin, cos, radians
            if master.selected_track is not None:
                track = master.selected_track
                if track.visible:
                    track.auto_separation = False
                    track.label_heading = 225.0
                    track.label_radius = track.l_font_size * 3
                    new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                    new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                    track.reposition_label(new_label_x, new_label_y)
            else:
                for track in master.tracks:
                    if track.visible:
                        track.auto_separation = False
                        track.label_heading = 225.0
                        track.label_radius = track.l_font_size * 3
                        new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                        new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                        track.reposition_label(new_label_x, new_label_y)

        def b_arriba_derecha(event):
            """Mueve etiquetas en diagonal arriba-derecha"""
            from math import sin, cos, radians
            if master.selected_track is not None:
                track = master.selected_track
                if track.visible:
                    track.auto_separation = False
                    track.label_heading = 135.0
                    track.label_radius = track.l_font_size * 3
                    new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                    new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                    track.reposition_label(new_label_x, new_label_y)
            else:
                for track in master.tracks:
                    if track.visible:
                        track.auto_separation = False
                        track.label_heading = 135.0
                        track.label_radius = track.l_font_size * 3
                        new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                        new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                        track.reposition_label(new_label_x, new_label_y)

        def b_abajo_izquierda(event):
            """Mueve etiquetas en diagonal abajo-izquierda"""
            from math import sin, cos, radians
            if master.selected_track is not None:
                track = master.selected_track
                if track.visible:
                    track.auto_separation = False
                    track.label_heading = 315.0
                    track.label_radius = track.l_font_size * 3
                    new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                    new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                    track.reposition_label(new_label_x, new_label_y)
            else:
                for track in master.tracks:
                    if track.visible:
                        track.auto_separation = False
                        track.label_heading = 315.0
                        track.label_radius = track.l_font_size * 3
                        new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                        new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                        track.reposition_label(new_label_x, new_label_y)

        def b_abajo_derecha(event):
            """Mueve etiquetas en diagonal abajo-derecha"""
            from math import sin, cos, radians
            if master.selected_track is not None:
                track = master.selected_track
                if track.visible:
                    track.auto_separation = False
                    track.label_heading = 45.0
                    track.label_radius = track.l_font_size * 3
                    new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                    new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                    track.reposition_label(new_label_x, new_label_y)
            else:
                for track in master.tracks:
                    if track.visible:
                        track.auto_separation = False
                        track.label_heading = 45.0
                        track.label_radius = track.l_font_size * 3
                        new_label_x = track.x + track.label_radius * sin(radians(track.label_heading))
                        new_label_y = track.y + track.label_radius * cos(radians(track.label_heading))
                        track.reposition_label(new_label_x, new_label_y)

        """===== Nueva botonera tipo SACTA (4 filas) ====="""
        ventana = tix.Frame(w, bg="#534d4d", width=ancho)

        # ===== GRID UNIFICADO: 42 columnas globales =====
        NUM_COLUMNAS = 42
        for col in range(NUM_COLUMNAS):
            ventana.grid_columnconfigure(col, weight=1, uniform='unified')
        for row in range(4):
            ventana.grid_rowconfigure(row, weight=1)

        """===== FILA 1 (Abajo - row 3) ====="""
        current_col = 0

        self.but_menu = self.create_toggle_button(ventana, {'text': 'MENU', 'height': BUTTON_HEIGHT}, None)
        self.but_menu.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        def mapas_buttons():
            if self._mapas_window_open:
                self.close_windows()
                return
            self.close_windows()
            ventana_mapas = tix.Frame(w)
            myrow = 0
            map_name_list = master.fir.local_maps.keys()
            map_name_list.sort()
            mycolumn = 0
            for map_name in self.master.fir.local_maps_order:
                self.but_ver_local_map = tix.Checkbutton(ventana_mapas, text=map_name,
                                                         variable=self.var_ver_localmap[map_name],
                                                         command=b_show_hide_localmaps)
                self.but_ver_local_map.grid(column=mycolumn, row=myrow, sticky=tix.W)
                if myrow > 10:
                    mycolumn += 1
                    myrow = 0
                else:
                    myrow += 1
            i = w.create_window(ventana.winfo_x() + self.but_ver_maps.winfo_x(), alto - ventana.winfo_height(),
                                window=ventana_mapas, anchor='sw')
            self._mapas_window_id = i
            self.opened_windows.append(i)
            self._mapas_window_open = True

        self.but_ver_maps = tix.Button(ventana, text='MAPAS', height=BUTTON_HEIGHT)
        self.wrap_button_with_toggle(self.but_ver_maps)
        self.but_ver_maps.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2
        self.but_ver_maps['command'] = mapas_buttons

        self.but_dates = self.create_toggle_button(ventana, {'text': 'DAT AES', 'height': BUTTON_HEIGHT}, None)
        self.but_dates.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # GEOSTANDAR (orientacion)
        self.but_orient = tix.Button(ventana, text="GEOSTANDAR", height=BUTTON_HEIGHT, font=SMALL_FONT)
        self.wrap_button_with_toggle(self.but_orient)
        self.but_orient.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        if master.fir.name == 'LEMD':
            orientations = ['FIELD', 'NORTH', 'EAST', 'SOUTH', 'WEST']
        else:
            orientations = ['NORTH', 'FIELD']

        def orient_buttons():
            if self._orient_window_open:
                self.close_windows()
                return
            self.close_windows()
            ventana_orient = tix.Frame(w, bg='gray')
            irow = 0
            for orientation in orientations:
                command = lambda x=orientation: select(x)
                self.but_north = tix.Button(ventana_orient, text=orientation, command=command)
                self.but_north.grid(column=0, row=irow, sticky=tix.E + tix.W)
                irow += 1
            i = w.create_window(ventana.winfo_x() + self.but_orient.winfo_x(), alto - ventana.winfo_height(),
                                window=ventana_orient, anchor='sw')
            self._orient_window_id = i
            self.opened_windows.append(i)
            self._orient_window_open = True

        self.but_orient['command'] = orient_buttons

        def select(value):
            self.close_windows()
            master.orient = value
            self.but_orient['text'] = value
            if value == 'EAST':
                master.refresco = 1.
                master.field_up = 90.
            elif value == 'SOUTH':
                master.refresco = 1.
                master.field_up = 180.
            elif value == 'WEST':
                master.refresco = 1.
                master.field_up = 270.
            elif value == 'FIELD':
                master.refresco = 1.
            elif value == 'NORTH':
                master.refresco = 1.
            master.reposition()

        # Zoom in/out pequenos (fino)
        self.but_zoom_in_small = tix.Button(ventana, bitmap='@' + IMGDIR + 'zoom_small.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_zoom_in_small.bind("<Button-1>", lambda e: b_zoom_mas(type('obj', (object,), {'num': 3})()))
        self.but_zoom_in_small.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_zoom_out_small = tix.Button(ventana, bitmap='@' + IMGDIR + 'unzoom_small.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_zoom_out_small.bind("<Button-1>", lambda e: b_zoom_menos(type('obj', (object,), {'num': 3})()))
        self.but_zoom_out_small.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_descent = self.create_toggle_button(ventana, {'text': 'DESC', 'height': BUTTON_HEIGHT}, None)
        self.but_descent.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # CENT (centrar vista - funcionalidad b_standard)
        self.but_standard = self.create_toggle_button(ventana, {'text': 'CENT', 'height': BUTTON_HEIGHT}, b_standard)
        self.but_standard.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Zoom in/out grandes
        self.but_zoom_in_big = tix.Button(ventana, bitmap='@' + IMGDIR + 'zoom.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_zoom_in_big.bind("<Button-1>", b_zoom_mas)
        self.but_zoom_in_big.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_zoom_out_big = tix.Button(ventana, bitmap='@' + IMGDIR + 'unzoom.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_zoom_out_big.bind("<Button-1>", b_zoom_menos)
        self.but_zoom_out_big.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Flechas de navegacion (pan)
        self.but_izq = tix.Button(ventana, bitmap='@' + IMGDIR + 'left.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_izq.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2
        self.but_izq.bind("<Button-1>", b_izquierda)
        self.but_izq.bind("<Button-2>", b_izquierda)
        self.but_izq.bind("<Button-3>", b_izquierda)

        self.but_derecha = tix.Button(ventana, bitmap='@' + IMGDIR + 'right.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_derecha.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2
        self.but_derecha.bind("<Button-1>", b_derecha)
        self.but_derecha.bind("<Button-2>", b_derecha)
        self.but_derecha.bind("<Button-3>", b_derecha)

        self.but_abajo = tix.Button(ventana, bitmap='@' + IMGDIR + 'down.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_abajo.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2
        self.but_abajo.bind("<Button-1>", b_abajo)
        self.but_abajo.bind("<Button-2>", b_abajo)
        self.but_abajo.bind("<Button-3>", b_abajo)

        self.but_arriba = tix.Button(ventana, bitmap='@' + IMGDIR + 'up.xbm', height=BUTTON_HEIGHT_PX, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_arriba.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2
        self.but_arriba.bind("<Button-1>", b_arriba)
        self.but_arriba.bind("<Button-2>", b_arriba)
        self.but_arriba.bind("<Button-3>", b_arriba)

        self.but_desccon = self.create_toggle_button(ventana, {'text': 'DESC\nCON', 'height': BUTTON_HEIGHT}, None)
        self.but_desccon.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # FGND (placeholder toggle visual)
        def toggle_filterFGND():
            self.filterFGND = not self.filterFGND

        but_filterFGND = self.create_toggle_button(ventana, {'text': 'FGND', 'height': BUTTON_HEIGHT}, toggle_filterFGND)
        but_filterFGND.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        if self.filterFGND:
            but_filterFGND.toggle_state['active'] = True
            but_filterFGND.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
            if but_filterFGND not in self.active_buttons:
                self.active_buttons.append(but_filterFGND)
        current_col += 2

        self.but_sombra = self.create_toggle_button(ventana, {'text': 'SOMBRA', 'height': BUTTON_HEIGHT}, None)
        self.but_sombra.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # FALT min/max (funcionalidad original)
        faltmin = tix.Control(ventana, label='FALT:', min=0, max=990, step=10, height=BUTTON_HEIGHT, variable=self.master.select_FALT_varmin)
        faltmin.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        faltmax = tix.Control(ventana, label='', min=0, max=990, step=10, height=BUTTON_HEIGHT, variable=self.master.select_FALT_varmax)
        faltmax.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_000250 = self.create_toggle_button(ventana, {'text': '000 - 250', 'height': BUTTON_HEIGHT}, None)
        self.but_000250.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Display de distancia/escala en NM
        def show_scale_menu(event=None):
            """Muestra menu con escalas predefinidas"""
            menu = tix.Menu(self.but_distance, tearoff=0, bg='#534d4d', fg='white')
            predefined_scales = [0.84, 4.0, 8.0, 16.0, 24.0, 32.0, 40.0]
            for nm_value in predefined_scales:
                menu.add_command(
                    label="%.2f NM" % nm_value if nm_value < 1.0 else "%.1f NM" % nm_value,
                    command=lambda nm=nm_value: set_predefined_scale(nm)
                )
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        def set_predefined_scale(nm_target):
            """Ajusta master.scale para mostrar un valor especifico en NM"""
            master.scale = (469.7 * 0.84) / nm_target
            master.reposition()
            update_scale_display()

        self.distance_var = tix.StringVar()
        self.distance_var.set("-- NM")
        self.but_distance = tix.Button(ventana, textvariable=self.distance_var, height=BUTTON_HEIGHT, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_distance.grid(row=3, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        self.but_distance.bind("<Button-1>", show_scale_menu)
        current_col += 2
        update_scale_display()

        """===== FILA 2 (row=2) ====="""
        current_col = 0

        self.but_sonidodcl = self.create_toggle_button(ventana, {'text': 'SONIDO\nDCL', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_sonidodcl.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_silenciar_alerta = self.create_toggle_button(ventana, {'text': 'SILENCIAR\nALERTA', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_silenciar_alerta.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_aes_inact = self.create_toggle_button(ventana, {'text': 'AES INACT', 'height': BUTTON_HEIGHT}, None)
        self.but_aes_inact.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_gml = self.create_toggle_button(ventana, {'text': 'GML', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_gml.grid(row=2, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        self.but_defecto = self.create_toggle_button(ventana, {'text': 'DEFECTO', 'height': BUTTON_HEIGHT}, None)
        self.but_defecto.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # BRILL (funcionalidad original: toggle brillo)
        self.but_bri = self.create_toggle_button(ventana, {'text': 'BRILL', 'height': BUTTON_HEIGHT}, master.rabrightness.conmuta)
        self.but_bri.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_or_auto = self.create_toggle_button(ventana, {'text': 'OR\nAUTO', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_or_auto.grid(row=2, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # Flechas diagonales para mover etiquetas
        self.but_upleft = tix.Button(ventana, bitmap='@' + IMGDIR + 'upleft.xbm', height=BUTTON_HEIGHT_PX, width=BUTTON_WIDTH_HALF, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_upleft.bind("<Button-1>", b_arriba_izquierda)
        self.but_upleft.bind("<Button-2>", b_arriba_izquierda)
        self.but_upleft.bind("<Button-3>", b_arriba_izquierda)
        self.but_upleft.grid(row=2, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        self.but_upright = tix.Button(ventana, bitmap='@' + IMGDIR + 'upright.xbm', height=BUTTON_HEIGHT_PX, width=BUTTON_WIDTH_HALF, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_upright.bind("<Button-1>", b_arriba_derecha)
        self.but_upright.bind("<Button-2>", b_arriba_derecha)
        self.but_upright.bind("<Button-3>", b_arriba_derecha)
        self.but_upright.grid(row=2, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        self.but_downleft = tix.Button(ventana, bitmap='@' + IMGDIR + 'downleft.xbm', height=BUTTON_HEIGHT_PX, width=BUTTON_WIDTH_HALF, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_downleft.bind("<Button-1>", b_abajo_izquierda)
        self.but_downleft.bind("<Button-2>", b_abajo_izquierda)
        self.but_downleft.bind("<Button-3>", b_abajo_izquierda)
        self.but_downleft.grid(row=2, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        self.but_downright = tix.Button(ventana, bitmap='@' + IMGDIR + 'downright.xbm', height=BUTTON_HEIGHT_PX, width=BUTTON_WIDTH_HALF, bg=self.NORMAL_BG, fg=self.NORMAL_FG)
        self.but_downright.bind("<Button-1>", b_abajo_derecha)
        self.but_downright.bind("<Button-2>", b_abajo_derecha)
        self.but_downright.bind("<Button-3>", b_abajo_derecha)
        self.but_downright.grid(row=2, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        self.but_rac = self.create_toggle_button(ventana, {'text': 'RAC', 'height': BUTTON_HEIGHT}, None)
        self.but_rac.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_metais = self.create_toggle_button(ventana, {'text': 'METAIS', 'height': BUTTON_HEIGHT}, None)
        self.but_metais.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_vrsup = self.create_toggle_button(ventana, {'text': 'VRSUP', 'height': BUTTON_HEIGHT}, None)
        self.but_vrsup.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_vaux = self.create_toggle_button(ventana, {'text': 'VAUX', 'height': BUTTON_HEIGHT}, None)
        self.but_vaux.grid(row=2, column=current_col, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # MENU TABS (funcionalidad original: popup tabs)
        def tabs_buttons():
            if self._tabs_window_open:
                self.close_windows()
                return
            self.close_windows()
            ventana_tabs = tix.Frame(w)

            self.var_ver_coor_tab.set(master.coor_tabular.showed)
            self.var_ver_preact_tab.set(master.preact_tabular.showed)
            self.var_ver_act_tab.set(master.act_tabular.showed)
            self.var_ver_windrose.set(master.windrose.showed)
            if master.fir.sacta_mode[master.sector.split(",")[0]] == 'OSF':
                if self.master.disp_number == 1:
                    self.var_ver_fichas_tab.set(master.fichas_tabular.showed)
                    self.var_ver_predesp_tab.set(master.predesp_tabular.showed)
            else:
                self.var_ver_bahia_tab.set(master.atc_bahia.showed)

            self.but_coordinated = tix.Checkbutton(ventana_tabs, text='Coordinados', variable=self.var_ver_coor_tab,
                                                   command=master.coor_tabular.conmuta)
            self.but_coordinated.grid(column=0, row=1, sticky=tix.W)
            self.but_preactive = tix.Checkbutton(ventana_tabs, text='Preactivos', variable=self.var_ver_preact_tab,
                                                 command=master.preact_tabular.conmuta)
            self.but_preactive.grid(column=0, row=2, sticky=tix.W)
            self.but_active = tix.Checkbutton(ventana_tabs, text='Activos', variable=self.var_ver_act_tab,
                                              command=master.act_tabular.conmuta)
            self.but_active.grid(column=0, row=3, sticky=tix.W)
            self.but_windrose = tix.Checkbutton(ventana_tabs, text='Anemometro', variable=self.var_ver_windrose,
                                                     command=master.windrose.conmuta)
            self.but_windrose.grid(column=0, row=4, sticky=tix.W)

            if master.fir.sacta_mode[master.sector] == 'OSF':
                self.but_predesp = tix.Checkbutton(ventana_tabs, text='Previstos', variable=self.var_ver_predesp_tab,
                                                   command=master.predesp_tabular.conmuta)
                self.but_predesp.grid(column=0, row=5, sticky=tix.W)
                self.but_printlist = tix.Checkbutton(ventana_tabs, text='OSF', variable=self.var_ver_fichas_tab,
                                                         command=master.fichas_tabular.conmuta)
                self.but_printlist.grid(column=0, row=6, sticky=tix.W)
            else:
                self.but_printlist = tix.Checkbutton(ventana_tabs, text='Bahia', variable=self.var_ver_bahia_tab,
                                                     command=master.atc_bahia.conmuta)
                self.but_printlist.grid(column=0, row=5, sticky=tix.W)

            i = w.create_window(ventana.winfo_x() + self.but_ver_tabs.winfo_x(), alto - ventana.winfo_height(),
                                window=ventana_tabs, anchor='sw')
            self._tabs_window_id = i
            self.opened_windows.append(i)
            self._tabs_window_open = True

        self.but_ver_tabs = tix.Button(ventana, text='MENU\nTABS', height=BUTTON_HEIGHT, font=SMALL_FONT)
        self.wrap_button_with_toggle(self.but_ver_tabs)
        self.but_ver_tabs.grid(row=2, column=current_col, columnspan=3, padx=0, pady=0, sticky='nsew')
        current_col += 3
        self.but_ver_tabs['command'] = tabs_buttons

        self.but_contador = self.create_toggle_button(ventana, {'text': 'CONTADOR', 'height': BUTTON_HEIGHT}, None)
        self.but_contador.grid(row=2, column=current_col, columnspan=3, padx=0, pady=0, sticky='nsew')
        current_col += 3

        self.but_cam_tv = self.create_toggle_button(ventana, {'text': 'CAM TV', 'height': BUTTON_HEIGHT}, None)
        self.but_cam_tv.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_eliminar_termsusp = self.create_toggle_button(ventana, {'text': 'ELIMINAR\nTERM/SUSP', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_eliminar_termsusp.grid(row=2, column=current_col, columnspan=3, padx=0, pady=0, sticky='nsew')
        current_col += 3

        self.but_asumir = self.create_toggle_button(ventana, {'text': 'ASUMIR', 'height': BUTTON_HEIGHT}, None)
        self.but_asumir.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # BORRAR LADs (funcionalidad original)
        self.but_quitar_lads = self.create_toggle_button(ventana, {'text': 'BORRAR\nLADs', 'fg': 'red', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, self.master.delete_lads)
        self.but_quitar_lads.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_geo = self.create_toggle_button(ventana, {'text': 'GEO', 'height': BUTTON_HEIGHT}, None)
        self.but_geo.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_ojeo = self.create_toggle_button(ventana, {'text': 'OJEOS', 'height': BUTTON_HEIGHT}, None)
        self.but_ojeo.grid(row=2, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        """===== FILA 3 (row=1) ====="""
        current_col = 0

        self.but_corr = self.create_toggle_button(ventana, {'text': 'CORR', 'height': BUTTON_HEIGHT}, None)
        self.but_corr.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_no_corr = self.create_toggle_button(ventana, {'text': 'NO CORR', 'height': BUTTON_HEIGHT}, None)
        self.but_no_corr.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_no_corr_gnd = self.create_toggle_button(ventana, {'text': 'NO CORR GND', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_no_corr_gnd.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # H (control placeholder)
        timpo_en_horas = tix.Control(ventana, label="H", min=1, max=24, integer=1, height=BUTTON_HEIGHT, command=None)
        timpo_en_horas.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # V (control velocidad - funcionalidad original)
        def cambia_vect_vel(e=None):
            master.change_speed_vector(self.speed_vector_var.get() / 60.)

        cnt_vect_vel = tix.Control(ventana, label="V", min=0, max=5, integer=1, height=BUTTON_HEIGHT, command=cambia_vect_vel,
                                   variable=self.speed_vector_var)
        cnt_vect_vel.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_t = self.create_toggle_button(ventana, {'text': 'T', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_t.grid(row=1, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # P (tamano etiquetas - funcionalidad original via ventana desplegable)
        def tamano_etiq_window():
            """Abre ventana desplegable para seleccionar tamano de etiquetas"""
            if self._tamano_window_open:
                self.close_windows()
                return
            self.close_windows()
            ventana_tamano = tix.Frame(w, bg='gray')
            irow = 0
            tamanos = range(LABEL_MIN_FONT_SIZE, LABEL_MAX_FONT_SIZE + 1)
            for size in tamanos:
                def select_size(tamano=size):
                    master.label_font_size = tamano
                    for vt in master.tracks:
                        vt.l_font_size = tamano
                    master.label_font.configure(size=master.label_font_size)
                    self.close_windows()
                btn_size = tix.Button(ventana_tamano, text=str(size), command=select_size)
                btn_size.grid(column=0, row=irow, sticky=tix.E + tix.W)
                irow += 1
            i = w.create_window(ventana.winfo_x() + self.but_tamano_etiq.winfo_x(), alto - ventana.winfo_height(),
                                window=ventana_tamano, anchor='sw')
            self._tamano_window_id = i
            self.opened_windows.append(i)
            self._tamano_window_open = True

        self.but_tamano_etiq = tix.Button(ventana, text='P', height=BUTTON_HEIGHT, width=BUTTON_WIDTH_HALF)
        self.wrap_button_with_toggle(self.but_tamano_etiq)
        self.but_tamano_etiq.grid(row=1, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        self.but_tamano_etiq['command'] = tamano_etiq_window
        current_col += 1

        self.but_meteo = self.create_toggle_button(ventana, {'text': 'METEO', 'height': BUTTON_HEIGHT}, None)
        self.but_meteo.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_prim = self.create_toggle_button(ventana, {'text': 'PRIM', 'height': BUTTON_HEIGHT}, None)
        self.but_prim.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_plt_app = self.create_toggle_button(ventana, {'text': 'PLT\nAPP', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_plt_app.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_cancelar_ficticio = self.create_toggle_button(ventana, {'text': 'CANCELAR\nFICTICIO', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_cancelar_ficticio.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_fictio = self.create_toggle_button(ventana, {'text': 'FICTICIO', 'height': BUTTON_HEIGHT}, None)
        self.but_fictio.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_vgpv = self.create_toggle_button(ventana, {'text': 'VGPV', 'height': BUTTON_HEIGHT}, None)
        self.but_vgpv.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_vfve = self.create_toggle_button(ventana, {'text': 'VFVE', 'height': BUTTON_HEIGHT}, None)
        self.but_vfve.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Relleno negro
        relleno = tix.Frame(ventana, height=BUTTON_HEIGHT_PX, bg='black')
        relleno.grid(row=1, column=current_col, columnspan=6, padx=0, pady=0, sticky='nsew')
        current_col += 6

        self.but_pv_operacion = self.create_toggle_button(ventana, {'text': 'PV\nOPERACION', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_pv_operacion.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_crear_pva = self.create_toggle_button(ventana, {'text': 'CREAR\nPVA', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_crear_pva.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Pedir TRF (placeholder - sin funcionalidad)
        self.but_pedir_trf = self.create_toggle_button(ventana, {'text': 'Pedir TRF', 'height': BUTTON_HEIGHT}, None)
        self.but_pedir_trf.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # BORRAR RUTAS (funcionalidad original)
        self.but_quitar_fpr = self.create_toggle_button(ventana, {'text': 'BORRAR\nRUTAS', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, self.master.delete_routes)
        self.but_quitar_fpr.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_dat_ruta = self.create_toggle_button(ventana, {'text': 'DAT\nRUTA', 'height': BUTTON_HEIGHT, 'font': SMALL_FONT}, None)
        self.but_dat_ruta.grid(row=1, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        """===== FILA 4 (Arriba - row 0) ====="""
        current_col = 0

        self.obs = self.create_toggle_button(ventana, {'text': 'OBS', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.obs.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # L1 (placeholder)
        self.but_l1_onoff = self.create_toggle_button(ventana, {'text': 'L1', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_l1_onoff.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # L2 (funcionalidad original: toggle linea 2 etiquetas)
        def toggle_l2():
            self.master.l2_onoff_var.set(0 if self.master.l2_onoff_var.get() else 1)
            self.master.reformat_labels()

        self.but_l2_onoff = self.create_toggle_button(ventana, {'text': 'L2', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, toggle_l2)
        self.but_l2_onoff.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        if self.master.l2_onoff_var.get():
            self.but_l2_onoff.toggle_state['active'] = True
            self.but_l2_onoff.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
        current_col += 1

        # L3 (funcionalidad original: toggle linea 3 etiquetas)
        def toggle_l3():
            self.master.l3_onoff_var.set(0 if self.master.l3_onoff_var.get() else 1)
            self.master.reformat_labels()

        self.but_l3_onoff = self.create_toggle_button(ventana, {'text': 'L3', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, toggle_l3)
        self.but_l3_onoff.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        if self.master.l3_onoff_var.get():
            self.but_l3_onoff.toggle_state['active'] = True
            self.but_l3_onoff.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
        current_col += 1

        # CFL (placeholder)
        self.but_cfl = self.create_toggle_button(ventana, {'text': 'CFL', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_cfl.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # L4 (funcionalidad original: toggle linea 4 etiquetas)
        def toggle_l4():
            self.master.l4_onoff_var.set(0 if self.master.l4_onoff_var.get() else 1)
            self.master.reformat_labels()

        self.but_l4_onoff = self.create_toggle_button(ventana, {'text': 'L4', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, toggle_l4)
        self.but_l4_onoff.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        if self.master.l4_onoff_var.get():
            self.but_l4_onoff.toggle_state['active'] = True
            self.but_l4_onoff.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
        current_col += 1

        # VRUT (placeholder)
        self.but_vrut = self.create_toggle_button(ventana, {'text': 'VRUT', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_vrut.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # SEP (funcionalidad original: toggle auto separacion)
        def toggle_sep():
            master.toggle_auto_separation()
            self.auto_sep.set(master.auto_separation)

        self.but_sep = self.create_toggle_button(ventana, {'text': 'SEP', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, toggle_sep)
        self.but_sep.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        if self.auto_sep.get():
            self.but_sep.toggle_state['active'] = True
            self.but_sep.configure(bg=self.ACTIVE_BG, fg=self.ACTIVE_FG)
        current_col += 1

        # LAD (placeholder)
        self.but_lad = self.create_toggle_button(ventana, {'text': 'LAD', 'height': BUTTON_HEIGHT, 'width': BUTTON_WIDTH_HALF}, None)
        self.but_lad.grid(row=0, column=current_col, columnspan=1, padx=0, pady=0, sticky='nsew')
        current_col += 1

        # E.OACI (placeholder)
        self.but_e_oaci = self.create_toggle_button(ventana, {'text': 'E.OACI', 'height': BUTTON_HEIGHT}, None)
        self.but_e_oaci.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # E.RECAT (placeholder)
        self.but_e_recat = self.create_toggle_button(ventana, {'text': 'E.RECAT', 'height': BUTTON_HEIGHT}, None)
        self.but_e_recat.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # SMR (funcionalidad original - solo activa para LEST)
        def smr():
            if not self.master.smrOn:
                self.master.orient = 'FIELD'
                self.master.scale = 700
                self.master.center_x = ancho / 2
                self.master.center_y = (alto - 40.) / 2
                self.master.select_FALT_varmin.set(0)
                self.master.select_FALT_varmax.set(25)
                self.master.reposition()
                for vt in self.master.tracks:
                    if vt.adep == "LEST":
                        vt.plot_only = True
                    else:
                        pass
                        vt.plot_only = False
                self.master.smrOn = True
                self.but_smr.configure(text='SMR ON', fg="red")
            else:
                for vt in self.master.tracks:
                    vt.plot_only = False
                self.but_smr.configure(text='SMR OFF', fg="black")
                self.master.smrOn = False

        self.but_smr = self.create_toggle_button(ventana, {'text': 'SMR OFF', 'fg': 'black', 'height': BUTTON_HEIGHT}, smr)
        self.but_smr.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Boton "SMR" solo activo para LEST
        if 'LEST' in master.fir.aerodromes.keys():
            self.but_smr['state'] = tix.NORMAL
        else:
            self.but_smr['state'] = tix.DISABLED

        # Datos (funcionalidad original: ver detalles del vuelo seleccionado)
        self.but_datos = self.create_toggle_button(ventana, {'text': 'Datos', 'height': BUTTON_HEIGHT}, ver_detalles)
        self.but_datos.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # Separador horizontal negro (como en LEBL despues de SMR, aqui despues de Datos)
        separador_fila4 = tix.Frame(ventana, height=BUTTON_HEIGHT_PX, bg='black')
        separador_fila4.grid(row=0, column=current_col, columnspan=20, padx=0, pady=0, sticky='nsew')
        current_col += 17

        # REVOCAR - NO SE TOCO: se deja con la funcionalidad original tal cual estaba en GAMMA
        def revocar():
            sel = self.master.selected_track
            if sel == None:
                RaDialog(w, label='Revocar', text='No hay ningun vuelo seleccionado')
                return
            # Iniciar la funcion revocar generada en RaElements
            self.master.fichas_tabular.revocar(sel.cs)

        self.but_revocar = self.create_toggle_button(ventana, {'text': 'REVOCAR', 'height': BUTTON_HEIGHT}, revocar)
        self.but_revocar.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # USO PISTAS (placeholder - sin ventana de configuracion)
        self.but_uso_pistas = self.create_toggle_button(ventana, {'text': 'USO PISTAS', 'height': BUTTON_HEIGHT}, None)
        self.but_uso_pistas.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_aerod = self.create_toggle_button(ventana, {'text': 'AEROD', 'height': BUTTON_HEIGHT}, None)
        self.but_aerod.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        self.but_usuario = self.create_toggle_button(ventana, {'text': 'USUARIO', 'height': BUTTON_HEIGHT}, None)
        self.but_usuario.grid(row=0, column=current_col, columnspan=2, padx=0, pady=0, sticky='nsew')
        current_col += 2

        # ===== Colocar toolbar en el canvas =====
        self.toolbar_id = w.create_window(0, alto, width=ancho, window=ventana, anchor='sw')
        ventana.update_idletasks()
