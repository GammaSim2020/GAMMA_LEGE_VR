#!/usr/bin/python
# -*- coding:iso8859-15 -*-
# $Id: GTA.py 2381 2007-05-30 19:32:42Z rodrigo $

#


"""GTA (Generador de Tráfico Aéreo - Air Traffic Generator)
This is the main simulation engine to which clients connect"""


# System imports

import random
import cPickle
pickle = cPickle
import sys
if not (sys.version_info[0]==2 and sys.version_info[1]<7):
	import dill
import zlib
import os
import datetime
from MathUtil import *
import RaDisplay

# Twisted imports
try:
	from twisted.internet.protocol import Factory
	from twisted.internet import reactor, defer, task
	from twisted.protocols.basic import NetstringReceiver
except:
	logging.exception("Error while importing the Twisted Framefork modules")

# Application imports
import Aircraft
import Route
from RemoteClient import PSEUDOPILOT, ATC
import FIR
from Exercise import Exercise
import TLPV
import socket

# Constants
# QNH standard variation mB per second
QNH_STD_VAR = 0.0005
CLEARANCE_DISTANCE = 35 * 0.000621371  # 35 meters in mile units
CLEARANCE_SQUARED_DISTANCE = 35 * 35 * 0.000621371 * 0.000621371  # 35 meters in mile units
SIM_TIME_STEP = 1.0
COMPUTATION_TIME_STEP = 1.0

class GTA:
	def __init__(self, conf):
		self.conf = conf
		self.startTCP()
		self.send_update_flights = True
	def load(self, exc_file=""):
		self.exercise_file = exc_file

		logging.info("Loading exercise "+exc_file)
		try:
			self.e = e = Exercise(exc_file)
		except:
			logging.critical("Unable to load Exercise file % "+str(exc_file))
			raise
			return

		# Find the FIR mentioned by the exercise file
		logging.info("Loading scenario ")
		# fir_list = FIR.LoadFirs(os.path.dirname(exc_file),e.fir)
		try:
			fir = FIR.LoadFirs(os.path.dirname(exc_file), e.fir)  # os.path.abspath(exc_file),e.fir)
		except:
			logging.critical("Unable to load FIR file for "+str(exc_file))
			raise
			return

		self.fir = fir
		Aircraft.fir = fir  # Rather than passing globals
		Route.fir = fir
		TLPV.fir = fir
		# Initialize rwy in Use
		for i in e.flights:
			for aerodrome in self.fir.aerodromes.keys():
				for rwy in self.fir.aerodromes[aerodrome].rwy_direction_list:
					if e.flights[i].rdep != '' and rwy.txt_desig == e.flights[i].rdep and e.flights[i].adep == aerodrome:
						self.fir.aerodromes[aerodrome].rwy_in_use = rwy
						break
					elif e.flights[i].rdes != '' and rwy.txt_desig == e.flights[i].rdes and e.flights[i].ades == aerodrome:
						self.fir.aerodromes[aerodrome].rwy_in_use = rwy
						break
				else:
					pass
			break

		self.sector = e.sector
		self.sector_list = e.sector_list
		# TODO wind and qnh should be properties of the atmosphere object
		# and should be variables dependent on location and height in the case of wind
		self.wind = [e.wind_knots, (e.wind_azimuth+180.0) % 360.0]
		self.new_wind = [None, None]
		self.windset = self.wind
		self.metar = e.metar
		self.radar_off = False
		self.correlar_off = False
		# We have set somewhere else a fixed seed so that squawks are reproducible
		# but we want the qnh to be different in each exercise, so we use getstate and setstate
		st = random.getstate()
		random.seed()
		self.qnh = float(e.qnh_ini)  # get value from metar field in Exercise
		self.qnh_var = random.gauss(0, QNH_STD_VAR)  # Variation in mB per second.
												# Should not be much more than 1mB per 10minutes
		random.setstate(st)

		# Initializes time
		self.cont = True  # Marks when the main loop should exit
		t = datetime.datetime.today()
		self.t = t.replace(t.year, t.month, t.day, int(e.start_time[0:2]), int(e.start_time[3:5]), 0, 0)
		self.last_wind_update = self.t - datetime.timedelta(seconds=5)

		self.fact_t = 1.0
		self.paused = True

		self.tlpv = tlpv = TLPV.TLPV(exc_file)
		RaDisplay.tlpv = tlpv

		# Create the aircraft for each of the flights in the exercise
		logging.info("Creating flights")
		self.flights = []
		logging.debug("Loading aircraft")
		for ef in e.flights.values():  # Exercise flights

			# TODO Because the current exercise format cannot distiguish between
			# overflights and departures first we create them all as overflights
			if ef.fix[0] == '>':
				aux = str(a.t_toma)[11:19]
				ef.eto = aux[:2]+aux[3:5]+aux[6:]
			a = self.load_flight(ef)
			if a is not None and a.SuccessLoadFlight:
				self.flights.append(a)
			else:
				logging.info('Unable to load flight%s', a.callsign)

	def reload_exercise(self):
		logging.info("Reloading exercise "+self.exercise_file)
		self.e = e = Exercise(self.exercise_file)

		fir = self.fir

		self.sector = e.sector
		self.sector_list = e.sector_list
        # TODO wind and qnh should be properties of the atmosphere object
        # and should be variables dependent on location and height in the case of wind
		self.wind = [e.wind_knots, (e.wind_azimuth + 180.0) % 360.0]
		self.new_wind = [None, None]
		self.windset = self.wind
		self.metar = e.metar
		self.radar_off = False
		self.correlar_off = False
		# We have set somewhere else a fixed seed so that squawks are reproducible
		# but we want the qnh to be different in each exercise, so we use getstate and setstate
		st = random.getstate()
		random.seed()
		self.qnh = float(e.qnh_ini)  # get value from metar field in Exercise
		self.qnh_var = random.gauss(0, QNH_STD_VAR)  # Variation in mB per second.
		# Should not be much more than 1mB per 10minutes
		random.setstate(st)

		# Initializes time
		self.cont = True  # Marks when the main loop should exit
		t = datetime.datetime.today()
		self.t = t.replace(t.year, t.month, t.day, int(e.start_time[0:2]), int(e.start_time[3:5]), 0, 0)
		self.last_wind_update = self.t - datetime.timedelta(seconds=5)

		fact_t = self.fact_t = 1.0

		self.tlpv = tlpv = TLPV.TLPV(self.exercise_file)
		RaDisplay.tlpv = tlpv

		# Create the aircraft for each of the flights in the exercise
		logging.info("Creating flights")
		logging.debug("Loading aircraft")
		self.flights = []
		Aircraft.Aircraft.max_uid = 0

		for ef in e.flights.values():  # Exercise flights
				a = self.load_flight(ef)
				# TODO Because the current exercise format cannot distiguish between
				# overflights and departures first we create them all as overflights
				if a is not None and a.SuccessLoadFlight:
					self.flights.append(a)
					a.send_flight = True
				else:
					logging.info('Unable to load flight%s', a.callsign)


	def load_flight(self, ef):
		fir = self.fir
		tlpv = self.tlpv
		eto = datetime.datetime.today()
		eto = eto.replace(hour=int(ef.eto[:2]), minute=int(ef.eto[2:4]), second=int(ef.eto[4:6]))
		print('load_flight '+ef.callsign)


		# TODO We need to know which of the flights are true departures. We assume that
		# if the aircraft departs from an airfield local to the FIR,
		# the EOBT is the estimate to the first point in the route
		# We substitute the overflight (created using next_wp_eto) with a departure
		# (created using an EOBT)
		if ef.adep in fir.aerodromes.keys():
			a = Aircraft.Aircraft(ef.callsign, ef.type, ef.fr, ef.adep, ef.ades, ef.rdep, ef.rdes, ef.park, ef.sid_desig,
								  ef.star_desig, float(ef.cfl), float(ef.rfl), float(ef.firstlevel), ef.route, ef.model_file,
								  self.t, ef.fix, eobt=eto, ctot=ef.ctot, wake_hint=ef.wtc)
			# if not fir.auto_departures[self.sector] \
			#  and a.adep in fir.release_required_ads[self.sector]:
			if a.adep in fir.release_required_ads[self.sector]:
				if a.auto_depart:
					pass
				else:
					a.auto_depart = False
			else:
				a.auto_depart = True
		else:
			try:
				a = Aircraft.Aircraft(ef.callsign, ef.type, ef.fr, ef.adep, ef.ades, ef.rdep, ef.rdes, ef.park, ef.sid_desig,
									  ef.star_desig, float(ef.cfl), float(ef.rfl), float(ef.firstlevel), ef.route, ef.model_file,
									  self.t, ef.fix, next_wp = ef.fix, next_wp_eto = eto, ctot = ef.ctot, wake_hint = ef.wtc)
				# a.lvl = float(ef.firstlevel)
				# If sector is in AUTO mode, clear for approach all incoming traffic
				if fir.ifr_auto_approach[self.sector] and a.fr == 'IFR':
					if fir.AdHasIfrRwys(a.ades):
						# JRAR: execute app but do not set app route again. Otherwise estimates could be removed
						a.execute_app(a.ades, a.rdes, a.iaf, update_route=False)
			except:
				logging.warning("Unable to load "+ef.callsign, exc_info=True)
				return
		# JRAR: Temporal fix for Santiago
		a.tfl = 150
		if a.adep in fir.local_ads[self.sector]:
			a.tfl = 140
			for i in range(0, len(a.route)):
				if a.route[i].fix == 'PEKOP':
					a.tfl = 130
		else:
			a.tfl = 150
			for i in range(0, len(a.route)):
				if a.route[i].fix == 'PEKOP':
					a.tfl = 140
		# self.flights.append(a)

		# Creates new flight plans from the loaded aircraft
		if a.eobt:
			ecl = tfl = a.rfl  # If it's a departure
		else:
			ecl = tfl = a.cfl
		sid_desig = "       "
		star_desig = "       "
		if a.sid:
			sid_desig = a.sid.txt_desig
		if a.star:
			star_desig = a.star.txt_desig
		if ef.fr != 'VEH':
			# eobt =a.eobt
			fp = tlpv.create_fp(ef.callsign, ef.type, ef.fr, ef.adep, ef.ades,
								float(ef.rfl), ecl, a.route, sid_desig, star_desig, a.park, eobt=a.eobt,
								next_wp=a.next_wp, next_wp_eto=a.next_wp_eto)

			if ef.transp != 'None':
				a.campo_trans = a.squawk = ef.transp
			else:
				a.campo_trans = a.squawk = fp.squawk  # Set the aircraft's transponder to what the flight plan says

			a.fs_print_t = fp.fs_print_t
			a.sector_sequence = fp.sector_sequence
			if len(a.sector_sequence) > 1:
				# a.atc_sector = a.sector_sequence[0]  # ATC sector controlling this flight
				# a.next_atc_sector = a.sector_sequence[1]  # ATC sector about to control this flight
				a.next_atc_sector = a.sector_sequence[0]
			fp.wake = ef.wtc     # Keep the WTC in the exercise file, even if wrong
			fp.filed_tas = int(ef.tas)
		return a

	def modify_time(self, new_t):
		if new_t < self.t:
			self.paused = True
			self.flights = []
			e = self.e
			logging.debug("Loading aircraft")
			for ef in e.flights.values():  # Exercise flights
				# TODO Because the current exercise format cannot distiguish between
				# overflights and departures first we create them all as overflights
				a = self.load_flight(ef)
				if a is not None and a.SuccessLoadFlight:
					self.flights.append(a)
				else:
					logging.info('Unable to load flight%s', a.callsign)

		self.t = new_t

	def startTCP(self, port=-1):
		self.protocol_factory = GTA_Protocol_Factory(self)
		self.pseudopilots = []  # List of connected pseudopilot clients
		self.controllers  = []  # List of connected controller clients
		if port == -1:
			port = self.conf.server_port
		try:
			self.listening_port = reactor.listenTCP(port, self.protocol_factory)
			logging.info("Servidor iniciado y esperando conexiones en el puerto "+str(port))
		except:
			logging.critical("No se ha podido iniciar el servidor. El puerto "+str(port)+" está ocupado. Verifique si ya hay un servidor corriendo y reinicie la aplicación", exc_info=True)


	def start(self, port=-1):
		# Use Twisted reactor instead of sleep. It should be more precise and less blocking
		logging.info('Starting GTA')
		self.gtaLoop = task.LoopingCall(self.timer)
		self.gtaLoop.start(SIM_TIME_STEP)  # call every second
		logging.info("Restarting connected clients")
		for client in self.controllers+self.pseudopilots:
			# Send the client initialization data
			m = {'message': 'init',
				'fir': self.fir,
			    'tlpv': self.tlpv,
				'sector': self.sector,
				'pos_number': client.number,
				'exercise_file': self.exercise_file,
				'flights': self.flights}
			client.protocol.sendMessage(m)

			# Create and send the set of flightstrips to the client
			m = {'message': 'flightstrips',
			   'fs_list': self.tlpv.get_sector_flightstrips(self.sector)}
			client.protocol.sendMessage(m)
		try:
			# Truco para obtener la direccion IP del servidor

			serverIP = ([l for l in ([ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith("127.")][:1], [[(s.connect(('8.8.8.8', 53)), s.getsockname()[0], s.close()) for s in [socket.socket(socket.AF_INET, socket.SOCK_DGRAM)]][0][1]]) if l][0][0])
			logging.info("Ejercicio listo y esperando conexiones en direccion IP(:puerto) = "+serverIP+'(:'+str(self.conf.server_port)+')')
		except:
			logging.info('Ejercicio listo y esperando conexiones')

	def stop(self):
		# Use Twisted reactor instead of sleep. It should be more precise and less blocking
		self.gtaLoop.stop()
		logging.info("Stopping connected clients")
		for client in self.controllers+self.pseudopilots:
			m = {'message':'stop'}
			client.protocol.sendMessage(m)

	def set_vel_reloj(self, k):
		self.fact_t = k

	def timer(self):

		"""Advance the simulation"""
		# Make sure we call this function again later
		if self.paused:
			return
		fir = self.fir
		sector = self.sector
		sector_list = self.sector_list

		refresco = 1.
		# Si el reloj no está pausado avanzamos el tiempo
		# IMPORTANT: Force advance in one second steps, instead of real clock time affected by performance
		# The exercise may run a bit slower than real time, but at constant steps close to one second
		# We advance a number of one second simulation steps during each real time second
		delta = SIM_TIME_STEP
		td = datetime.timedelta(seconds=delta)
		target_t = self.t + datetime.timedelta(seconds=self.fact_t * delta)
		while self.t < target_t:
			self.t += td

			# Calculate new QNH
			self.qnh = self.qnh+self.qnh_var*delta*self.fact_t
			# Update wind every 2 seconds. That's means, change rwy in 5 minutes.
			deltat_wind = self.t-self.last_wind_update
			deltas_wind = deltat_wind.seconds + deltat_wind.microseconds*1.e-6
			if deltas_wind > 2.0:
				if self.new_wind[0] is not None:
					intdad = round(self.wind[0])
					if intdad != self.new_wind[0]:
						if intdad < self.new_wind[0]:
							self.windset[0] = self.wind[0] = self.wind[0] + 1.0
						else:
							self.windset[0] = self.wind[0] = self.wind[0] - 1.0
					else:
						self.new_wind[0] = None

				if self.new_wind[1] is not None:
					dir = round(self.wind[1])
					if dir != self.new_wind[1]:
						if (dir + 180.0) % 360.0 < (self.new_wind[1] + 180.0) % 360.0:
							self.windset[1] = self.wind[1] = self.wind[1] + 2.5
						else:
							self.windset[1] = self.wind[1] = self.wind[1] - 2.5
					else:
						self.new_wind[1] = None

				self.wind = [max(self.windset[0], self.windset[0]+random.gauss(0, 1)), max(self.windset[1], self.windset[1]+random.gauss(0, 2))]
				self.last_wind_update = self.t

			# Update metar str adding new QNH
			self.metar = self.metar

			# Advance flights
			for f in self.flights:
				# logging.debug("Advancing "+f.callsign)
				f.old_pos = f.pos
				if (self.t-f.t).total_seconds() > 2*delta:
					while (self.t-f.t).total_seconds() > 2*delta:
						f.next(f.t+datetime.timedelta(seconds=delta))

				f.next(self.t)
				# JRAR: note the delay, clock time is t while simulation time is last_update#
					# Detect and correct ground collisions

			f_sub = [f_aux for f_aux in self.flights \
					 if (f_aux.pof == Aircraft.GROUND or f_aux.pof == Aircraft.LANDED) \
					 and f_aux.spof != Aircraft.PARKED
					 and f_aux.fr !='VEH' \
					 and f_aux.wake_hint not in Aircraft.HELI_WVC]
					 # and not f_aux.auto_depart]
			for i in range(0, len(f_sub)-1):
				f_this = f_sub[i]
				for j in range(i+1, len(f_sub)):
					f_other = f_sub[j]
					# In auto_depart mode allow crossing if both traffics are moving
					if self.e.auto_taxi and f_this.ias > 0.01 and f_other.ias > 0.01:
						continue
					# Filter first x distance alone and y distance alone for computing speed
					dx = f_this.pos[0]-f_other.pos[0]
					if dx < CLEARANCE_DISTANCE:
						dy = f_this.pos[1]-f_other.pos[1]
						if dy < CLEARANCE_DISTANCE:
							new_d2 = dx*dx+dy*dy
							if new_d2 < CLEARANCE_SQUARED_DISTANCE:
								if f_this.ias >0.01:
									# Stop if the other traffic is ahead of me
									stopthis_d2 = get_squareddistance(f_this.old_pos, f_other.pos)
									if stopthis_d2 > new_d2:
										i_this = self.flights.index(f_this)
										self.flights[i_this].pos = f_this.old_pos
										self.flights[i_this].set_ias(0.)
										self.flights[i_this].ias = 0.
										self.flights[i_this].tas = 0.
								if f_other.ias > 0.01:
									stopother_d2 = get_squareddistance(f_this.pos, f_other.old_pos)
									if stopother_d2 > new_d2:
										i_other = self.flights.index(f_other)
										self.flights[i_other].pos = f_other.old_pos
										self.flights[i_other].set_ias(0.)
										self.flights[i_other].ias = 0.
										self.flights[i_other].tas = 0.

		# Kill flights that have been coasting for 5 minutes or have parked for 5 minutes
		for f in self.flights[:]:  # Since flights will be deleted, we iterate over a copy of the list
			if f.spof == Aircraft.COASTING and f.log[-1].ato+datetime.timedelta(minutes=1) < self.t:
				logging.info('Killing coasting flight ' + f.callsign)
				self.kill_flight(f)
			elif f.pof == Aircraft.LANDED and f.spof == Aircraft.PARKED:
				try:
					if f.log[-1].ato+datetime.timedelta(minutes=1) < self.t:
						logging.info('Killing parked flight' + f.callsign)
						self.kill_flight(f)
				except:
					logging.warning('Unable to retrieve parking time for ' + f.callsign)

		flight_updates = []
		complete_flight_updates = []
		for f in self.flights:
			if f.adep in self.fir.aerodromes:
				f.ad_lvl = self.fir.aerodromes[f.adep].val_elev
			elif f.ades in self.fir.aerodromes:
				f.ad_lvl = self.fir.aerodromes[f.ades].val_elev

			if f.send_flight:
				complete_flight_updates.append(f)
				f.send_flight = False
			else:
				flight_updates.append(Aircraft.Aircraft_update(f))

		# Send formated time to clients
		for client in self.pseudopilots+self.controllers:
			if self.t != client.t:
				m = {'message': 'time', 'data': self.t}
				try:
					client.protocol.sendMessage(m)
				# Test network delay
				# delay = random.uniform(0,5)
				# print(delay)
				# try: reactor.callLater(delay, client.protocol.sendMessage, m)
				except: logging.critical("Unable to send time message to client "+str(client.number))
				client.t = self.t
		# Send updates to clients
		for protocol in self.protocol_factory.protocols:

			protocol.sendMessage({'message': 'update',
								'complete_flight_updates': complete_flight_updates,
								'flight_updates': flight_updates,
								'wind': self.wind,
								'new_wind': self.new_wind,
								'windset': self.windset,
								'metar': (self.metar[:-4]+str(int(self.qnh))),
								'radar_off': self.radar_off,
								'correlar_off': self.correlar_off,
								'qnh': self.qnh})

	def process_message(self, m, p):
		"""Process a command message received through a network link
		m is the message received, p is the protocol that received the message"""

		if m['message'] == 'hello':
			# This is the first message the client sends after our 'hello'
			# He tells us what type of client he is
			client = Client(self)
			if m['client_type'] == ATC:
				client.type = ATC
				try:
					number = max([c.number for c in self.controllers])+1
				except:
					number = 0
				client.number = number
				client.protocol = p
				self.controllers.append(client)
				logging.info("Controller Client Number %d (%s:%d) connected" % (number, p.transport.client[0], p.transport.client[1]))
			else:
				client.type = PSEUDOPILOT
				number = 1
				try: number = max([c.number for c in self.pseudopilots])+1
				except: number = 1
				client.number = number
				client.protocol = p
				self.pseudopilots.append(client)
				logging.info("Pseudopilot Client Number %d (%s:%d) connected" % (number, p.transport.client[0], p.transport.client[1]))

			p.client = client

			# Send the client initialization data
			m = {'message': 'init',
				'fir': self.fir,
			    'tlpv': self.tlpv,
				'sector': self.sector,
				'pos_number': number,
				'exercise_file': self.exercise_file,
				'flights': self.flights}
			p.sendMessage(m)

			# Create and send the set of flightstrips to the client
			m = {'message': 'flightstrips', 'fs_list': self.tlpv.get_sector_flightstrips(self.sector)}
			p.sendMessage(m)

			# If this is the first connection the server receives
			# make it the master connection (the server will close
			# after this connection is lost)
			# TODO we should probably have a master_client and
			# and not a master protocol ?
			if not hasattr(self.protocol_factory, "master_protocol"):
				self.protocol_factory.master_protocol = p
			self.protocol_factory.protocols.append(p)
			return

		if m['message'] == 'modify_time':
			print('Nueva hora '+m['H']+m['M']+m['S'])
			new_t = self.t.replace(self.t.year, self.t.month, self.t.day, int(m['H']), int(m['M']), int(m['S']), 0)
			self.modify_time(new_t)
			return

		if m.has_key("cs"):
			f = [f for f in self.flights if f.callsign == m["cs"]]
			try:
				f = f[0]
			except:
				logging.warning("No flight with callsign "+m["cs"]+" found.")
				del f
				return

		if m['message'] == 'play':
			logging.info("PLAY")
			if self.paused:
				self.paused = False

		elif m['message'] == 'pause':
			logging.info("PAUSE")
			if not self.paused:
				self.paused = True

		elif m['message'] == "restart_exercise":
			logging.info("RESTART")
			self.reload_exercise()

			for c in self.controllers + self.pseudopilots:
				m = {"message": "restart", "flights": (self.flights), 'init_time': self.t}
				c.protocol.sendMessage(m)

				# Create and send the set of flightstrips to the client
				m = {'message': 'flightstrips',
					 'fs_list': self.tlpv.get_sector_flightstrips(self.sector)}
				c.protocol.sendMessage(m)

			self.paused = True

		elif m['message'] == 'clock_speed':
			# logging.info("Clock speed: "+str(m["data"]))
			self.set_vel_reloj(m["data"])

		elif m['message'] == 'radar_off':
			try:
				self.radar_off = m["data"]
			except:
				logging.warning("Error while setting radar_off %s" % (m["data"]), exc_info=True)

		elif m['message'] == 'correlar_off':
			try:
				self.correlar_off = m["data"]
			except:
				logging.warning("Error while setting correlar_off %s" % (m["data"]), exc_info=True)

		elif m['message'] == 'wind':
			wind = m["wind"]
			Aircraft.wind = self.wind = self.windset = wind

		elif m['message'] == "new_wind":
			new_wind = m["new_wind"]
			self.new_wind = new_wind
			logging.info('Viento ahora es (int,rumbo) ' + str(new_wind))

		elif m['message'] == 'metar':
			metar = m["metar"]
			self.metar = metar
			logging.info('METAR ahora es '+metar)

		elif m['message'] == 'rain':
			meteo = m["meteo"]
			self.metar = meteo
			self.qnh = float(meteo.split()[-1][1::])
			logging.info('Visual conditions have changed')

		elif m['message'] == 'fog':
			meteo = m["meteo"]
			self.metar = meteo
			self.qnh = float(meteo.split()[-1][1::])
			logging.info('Visual conditions have changed')

		elif m['message'] == 'qnh':
			self.qnh, dir = m['qnh'], m['dir']
			if not dir:
				self.qnh_var = 0
			else:  # dir is either -1 or 1
				var = 0
				while abs(var) < 1/600.:  # One mB per 10 minutes
					var = dir*abs(random.gauss(0, QNH_STD_VAR))
				self.qnh_var = var
			HoraCambio = self.metar.split()[1]
			HoraActual = str('0%1s' % self.t.day if len(str(self.t.day)) < 2 else self.t.day) + str(
				'0%1s' % self.t.hour if len(str(self.t.hour)) < 2 else self.t.hour) \
						 + str('0%1s' % self.t.minute if len(str(self.t.minute)) < 2 else self.t.minute) + 'Z'

			self.metar = self.metar.replace(HoraCambio, HoraActual)

		elif m['message'] == 'rwy_in_use':
			ad_rwyinuse = m['ad']
			# Change rwy in use for each airport in list
			for ad in ad_rwyinuse.keys():
				rwy_direction = [rwy for rwy in self.fir.aerodromes[ad].rwy_direction_list if rwy.txt_desig == str(ad_rwyinuse[ad])][0]
				self.fir.aerodromes[ad].rwy_in_use = Aircraft.fir.aerodromes[ad].rwy_in_use = rwy_direction
			try:
				complete_flight_updates = self.change_rwy_in_use(ad_rwyinuse)
			except:
				logging.warning("Error while changing rwy", exc_info=True)

			# Send updates to clients
			for protocol in self.protocol_factory.protocols:
				protocol.sendMessage({'message': 'update_complete_flight',
									'complete_flight_updates': complete_flight_updates})

		elif m['message'] == 'kill':
			logging.info("Killing "+str(m))
			try:
				self.kill_flight(f)
			except:
				logging.warning("Error while killing", exc_info=True)
			self.send_flight(f, self.pseudopilots)
			# Same should be done for controllers' positions if the message was generated by a
			# controller's position
			if p.client.type == ATC:
				self.send_flight(f, self.controllers)

		elif m['message'] == 'hold':
			logging.debug("Hold "+str(m))
			try:
				inbd_track = m["inbd_track"]
			except:
				inbd_track = None
			try:
				outbd_time = m["outbd_time"]
			except:
				outbd_time = None
			try:
				std_turns = m["std_turns"]
			except:
				std_turns = None
			try:
				f.hold(m["fix"], inbd_track, outbd_time, std_turns)
			except:
				logging.warning("Error while setting hold", exc_info=True)

		elif m['message'] == 'change_fpr':
			logging.debug("Rerouting "+str(m))
			try:
				f.fly_route(m["route"])
			except:
				logging.warning("Error while changing fpr", exc_info=True)
			logging.debug("Changing destination "+str(m))
			try:
				f.set_dest(m["ades"])
			except:
				logging.warning("Error while changing destination in change_fpr", exc_info=True)

		elif m['message'] == 'hdg_after_fix':
			logging.debug("Heading after fix "+str(m))
			try:
				f.hdg_after_fix(aux=m["fix"], hdg=m["hdg"])
			except:
				logging.warning("Error while setting hdg after fix", exc_info=True)

		elif m['message'] == 'int_rdl':
			logging.debug("Intercept radial "+str(m))
			try:
				f.int_rdl(aux=m["fix"], track=m["track"])
			except:
				logging.warning("Error while setting radial interception", exc_info=True)

		elif m['message'] == 'execute_map':
			logging.debug("Executing MAP"+str(m))
			try:
				f.execute_map()
			except:
				logging.warning("Error while setting execute MAP", exc_info=True)

		elif m['message'] == 'execute_lowpass':
			logging.debug("Executing Low Pass "+str(m))
			try:
				f.execute_lowpass()
			except:
				logging.warning("Error while setting execute Low Pass", exc_info=True)

		elif m['message'] == "int_ils":
			logging.debug("Intercepting ILS "+str(m))
			try:
				f.int_ils()
			except:
				logging.warning("Error while setting ILS interception", exc_info=True)

		elif m['message'] == "dir_fin":
			logging.debug("Intercepting ILS "+str(m))
			try:
				f.dir_fin()
			except:
				logging.warning("Error while setting ILS interception", exc_info=True)

		elif m['message'] == "int_arrv":
			logging.debug("Intercepting ARRV "+str(m))
			try:
				f.int_arrv()
			except:
				logging.warning("Error while setting ARRV interception", exc_info=True)

		elif m['message'] == "orbit":
			logging.debug("Orbit "+str(m))
			try:
				f.orbit(m["direction"])
			except:
				logging.warning("Error while setting orbit", exc_info=True)

		elif m['message'] == "execute_app":
			logging.debug("Execute APP "+str(m))
			try:
				f.execute_app(ades=m["ades"], rdes=m["rdes"], iaf=m["iaf"])
				f.lrwy = f.lrwy_atc = f.desrwy = f.rdes = m["rdes"]
				f.iaf = m["iaf"]
				f.ades = m["ades"]
				if f.fix_exe == '_LLZ':
					f.fix_exe = m["iaf"]
			except:
				logging.warning("Error while setting approach", exc_info=True)

		elif m['message'] == "change_app_rwy":
			logging.debug("Change Landing " + str(m))
			try:
				f.change_lnd(ades=m["ades"], pista=m["rdes"])
			except:
				logging.warning("Error while setting landing rwy", exc_info=True)

		elif m['message'] == "set_ecl":
			logging.debug("Set ECL "+str(m))
			try:
				f.set_ecl(m["ecl"])
			except:
				logging.warning("Error while setting ECL", exc_info=True)

		elif m['message'] == "set_eclfix":
			logging.debug("Set ECLFIX " + str(m))
			try:
				f.set_eclfix(m["eclfix"])
			except:
				logging.warning("Error while setting ECLFIX", exc_info=True)

		elif m['message'] == "set_rfl":
			logging.debug("Set RFL " + str(m))
			try:
				f.set_rfl(m["rfl"])
			except:
				logging.warning("Error while setting RFL", exc_info=True)

		elif m['message'] == "set_tfl":
			logging.debug("Set TFL " + str(m))
			try:
				f.set_tfl(m["tfl"])
			except:
				logging.warning("Error while setting TFL", exc_info=True)

		elif m['message'] == "set_osf_pof":
			logging.debug("Set OSF POF " + str(m))
			try:
				f.set_osf_pof(m["osf_pof"])
				self.send_strip(f, self.controllers)
			except:
				logging.warning("Error while setting OSF POF", exc_info=True)

		elif m['message'] == "set_atc_status":
			logging.debug("Set ATC CLEARANCE STATUS " + str(m))
			try:
				f.set_atc_status(m["atc_status"])
				self.send_strip(f, self.controllers)
			except:
				logging.warning("Error while setting ATC CLEARANCE STATUS", exc_info=True)

		elif m['message'] == "set_cfl":
			logging.debug("Set CFL "+str(m))
			try:
				p.sendReply(f.set_cfl(m["cfl"]))
				f.lvl_blocked = True

			except:
				logging.warning("Error while setting CFL", exc_info=True)

		elif m['message'] == "set_cfl_c":
			logging.debug("Set CFL_C "+str(m))
			try:
				p.sendReply(f.set_cfl_c(m["cfl"]))
			except:
				logging.warning("Error while setting CFL_C", exc_info=True)

		elif m['message'] == "set_rate":
			logging.debug("Set rate "+str(m))
			try:
				if m["rate"] == "std":
					f.set_std_rate()
					p.sendReply(True)
				else:
					p.sendReply(f.set_rate_descend(int(m["rate"]), force=m["force"]))
			except:
				logging.warning("Error while setting rate", exc_info=True)

		elif m['message'] == "set_hdg":
			logging.debug("Set heading "+str(m))
			try:
				f.set_heading(m["hdg"], m["opt"])
				if m["flagLLZ"]:
					f.int_ils()
			except:
				logging.warning("Error while setting heading", exc_info=True)

		elif m['message'] == "set_ias":
			logging.debug("Set IAS "+str(m))
			try:
				if m["ias"] == "std":
					f.set_std_spd()
				else:
					p.sendReply(f.set_ias(int(m["ias"]), force=m["force_speed"]))
				if f.ias < 80.0:  # START UP ON
					if f.action == 0:
						f.action = 1
			except: logging.warning("Error while setting IAS", exc_info=True)

		elif m['message'] == "start":
			if f.action == 0:
				f.action = 1
			else:
				f.action = 0

		elif m['message'] == "fire":
			if f.fire == 0:
				f.fire = 1
			else:
				f.fire = 0

		elif m['message'] == "set_mach":
			logging.debug("Set MACH "+str(m))
			try:
				if m["mach"] == "std":
					f.set_std_mach()
				else:
					p.sendReply(f.set_mach(float(m["mach"]), force=m["force_speed"]))
			except:
				logging.warning("Error while setting MACH", exc_info=True)

		elif m['message'] == "remove_wp":
			logging.debug("remove wp "+str(m))
			try:
				f.remove_wp(m["fix"])
			except:
				logging.warning("Error while removing wp from route", exc_info=True)

		elif m['message'] == "toggle_stop":
			logging.debug("toggle stop "+str(m))
			try:
				f.toggle_stop(m["fix"])
				if f.fix_exe == '_LLZ':
					f.fix_exe = f.iaf
			except:
				logging.warning("Error while toggling stop for wp", exc_info=True)

		elif m['message'] == "push_back":
			logging.debug("push_back"+str(m))
			try:
				f.push_back(m["fix"])
			except:
				logging.warning("Error while push back for wp", exc_info=True)

		elif m['message'] == "final_wp":
			logging.debug("final wp "+str(m))
			try:
				f.final_wp(m["fix"])
			except:
				logging.warning("Error while setting wp as final in route", exc_info=True)

		elif m['message'] == "insert_wp":
			logging.debug("insert wp "+str(m))
			stop = push_back = False
			if m.has_key("stop"):
				stop = m["stop"]
			if m.has_key("push_back"):
				push_back = m["push_back"]
			try:
				f.insert_wp(m["fix"], m["fix_next"], stop=stop,push_back=push_back)
			except: logging.warning("Error while inserting wp in route", exc_info=True)

		elif m['message'] == "route_direct":
			logging.debug("Route direct "+str(m))
			try:
				f.route_direct(m["fix"])
			except:
				logging.warning("Error while setting direct routing", exc_info=True)

		elif m['message'] == "extend_route":
			logging.debug("Extend route "+str(m))
			try:
				f.extend_route(m["fix"])
			except:
				logging.warning("Error while extending route", exc_info=True)

		elif m['message'] == "depart":  # Change SID procedure: without rwy change
			logging.debug("Depart "+str(m))
			try:
				f.depart(m['sid'], m['cfl'], m['rwy'], self.t)
			except:
				logging.warning("Error while departing acft", exc_info=True)

		elif m['message'] == "change_star":  # Change STAR procedure: without rwy change
			logging.debug("Change STAR of "+str(m))
			try:
				f.change_star(m['star'], m['rwy'], self.t)
			except:
				logging.warning("Error while changing STAR", exc_info=True)

		elif m['message'] == "change_atc_sid":
			logging.debug("Depart "+str(m))
			try:
				f.stand_sid_atc = m['sid']
				f.lrwy_atc = m['rwy']
			except:
				logging.warning("Error while departing acft", exc_info=True)

		elif m['message'] == "change_procedure":  # Change SID/STAR procedure: with/without rwy change

			procedure_type = m['procedure_type']
			if procedure_type == 'SID':
				try:
					f.depart(m['procedure'], f.cfl, m['rwy'], self.t)
					f.stand_sid = m['procedure']
					f.rdep = m['rwy']
				except:
					logging.warning("Error while departing SID", exc_info=True)

			elif procedure_type == 'STAR':
				try:
					f.change_star(m['procedure'], m['rwy'], self.t)
					f.lrwy = f.rdes = m['rwy']
				except:
					logging.warning("Error while changing STAR", exc_info=True)

		elif m['message'] == "preact":
			logging.debug("Preact "+str(m))
			try:
				f.preact = m['preact']
			except:
				logging.warning("Error while preactivating acft", exc_info=True)

		elif m['message'] == "act":
			logging.debug("Act "+str(m))
			try: f.act = m['act']
			except:
				logging.warning("Error while activating acft", exc_info=True)

		elif m['message'] == "correlado":
			logging.debug("Correlado "+str(m))
			try: f.correlado = m['correlado']
			except:
				logging.warning("Fallo al correlar acft", exc_info=True)

		elif m['message'] == "assume":
			logging.debug("Assume "+str(m))
			if p.client.type == ATC:  # Traffic was not assumed by this sector
				if f.atc_sector != m['sector']:
				  f.atc_sector = m['sector']
				  i_sector = f.sector_sequence.index(f.atc_sector)
				  if i_sector < len(f.sector_sequence)-1:
					  f.next_atc_sector = f.sector_sequence[i_sector+1]
				  f.trans_atc_pos = False
				  f.release_atc_pos = False
				else:  # Left click on traffic that was already assumed
					# TODO: JRAR temporary fix for silent transfer, we cannot warn next sector now
					# if p.client.number == f.atc_pos: f.atc_pos = -1
					# else: f.atc_pos = None
					f.trans_atc_pos = False
					f.release_atc_pos = not f.release_atc_pos
				try:
					self.send_strip(f, self.controllers)
				except:
					logging.warning("Error while setting assumed state in OSF", exc_info=True)

			else:
				if m['assumed']:
				  f.pp_pos = p.client.number
				  f.trans_pp_pos = False       #If the ACFT is being transferred set to False
				# JRAR: When not assuming, leave as it is instead of leaving unassumed
				# else:
				#	if p.client.number == f.pp_pos: f.pp_pos = -1
				#	else: f.pp_pos = None

		elif m['message'] == "transfer":
			logging.debug("Transfer "+str(m))
			if p.client.type == ATC:
				f.trans_atc_pos = True
				self.send_strip(f, self.controllers)
			if p.client.type == PSEUDOPILOT:
				f.trans_pp_pos = True
			# if p.client.type==ATC: f.atc_pos = None
			# else: f.pp_pos = None
		elif m['message'] == "set_echo":
		  logging.debug("Set ECHO "+str(m))
		  try:
			  f.campo_eco = m["echo"]
		  except:
			  logging.warning("Error while setting ECHO", exc_info=True)

		elif m['message'] == "set_trans":
		  logging.debug("Set TRANS "+str(m))
		  if m["trans"] == 'IDE':
			  self.squawk_ident(f,self.controllers+self.pseudopilots)
		  else:
			  try:
				  f.campo_trans=m["trans"]
			  except:
				  logging.warning("Error while setting TRANS", exc_info=True)

		else:
			logging.critical("Unknown message type in message "+str(m))
		# If any an action has been taken on a flight, update this flight
		# on all of the pseudopilot positions
		if m.has_key("cs") and m['message'] != 'kill':
			self.send_flight(f, self.pseudopilots)
			# Same should be done for controllers' positions if the message was generated by a
			# controller's position
			# if p.client.type == ATC:
			self.send_flight(f, self.controllers)

	def change_rwy_in_use(self, ads):
		"""Modifies the rwy in use in for the given airport, and
		changes the SID and STAR procedures for the relevant aircraft"""

		complete_flight_updates = []
		for flight in self.flights:
			# Cambiamos de pista si no hemos salido del stand y si es pista de salida
			if self.fir.AdHasIfrRwys(flight.adep) and flight.rdep != str(ads[flight.adep]):
				ad = self.fir.aerodromes[flight.adep]
				if len(ad.rwy_in_use.dep_dict) > 0:
					try:
						dep = ad.rwy_in_use.dep_dict[flight.park]
					except:
						dep = ad.rwy_in_use.dep_dict[random.choice(list(ad.rwy_in_use.dep_dict.keys()))]

					if dep.rte[0] == flight.route[0]:  # Sólo modifico automáticamente si sigue en el parking

						if flight.rdep != '':
							flight.rdep = flight.deprwy = str(ads[flight.adep])

						if flight.fr == 'VEH':
							flight.complete_flight_plan(False)
							flight.final_wp(flight.sid_start)
							flight.remove_wp(flight.sid_start)
							flight.stand_sid = ''
							flight.stand_sid_atc = ''
						else:
							flight.complete_flight_plan(True)

						complete_flight_updates.append(flight)
				else:
					pass
			# Cambiamos de pista si no hemos llegado a la STAR y si es pista de llegada
			elif self.fir.AdHasIfrRwys(flight.ades) and flight.rdes != str(ads[flight.ades]):
				ad = self.fir.aerodromes[flight.ades]
				if len(ad.rwy_in_use.lnd_dict) > 0:
					if flight.star is not None and flight.star.start_fix not in flight.log:
						if flight.rdes != '':
							flight.rdes = flight.lrwy = flight.desrwy = str(ads[flight.ades])
						flight.complete_flight_plan(True)
						complete_flight_updates.append(flight)
					else:
						pass
			else:
				pass

		for c in self.pseudopilots:
			m = {"message": "rwy_in_use", "ad": ad.code_id, "rwy": ad.rwy_in_use.txt_desig}
			c.protocol.sendMessage(m)
		return complete_flight_updates

	def kill_flight(self, f):
		print ('killing flight ' + f.callsign)
		self.flights.remove(f)
		for c in self.pseudopilots+self.controllers:
			m = {"message": "kill_flight", "cs": f.callsign}
			c.protocol.sendMessage(m)

	def send_flight(self, f, clients):
		"""Update a specific flight on the given clients"""
		for c in clients:
			m = {"message": "update_flight", "flight": f}
			c.protocol.sendMessage(m)

	def send_strip(self, f, clients):
		"""Update a specific flight on the given clients"""
		for c in clients:
			m = {"message": "update_strip", "flight": f}
			c.protocol.sendMessage(m)

	def squawk_ident(self, f, clients):
		"""Update a specific flight on the given clients"""
		for c in clients:
			m = {"message": "squawk_ident", "flight": f}
			c.protocol.sendMessage(m)


	def exit(self):
		# Close connection with all connected clients
		for p in self.protocol_factory.protocols:
			p.transport.loseConnection()

		try:
			self.listening_port.stopListening()
		except:
			logging.warning("Unable to stop listening to port", exc_info=True)
		self.cont = False
		del self.protocol_factory.gta

		self.tlpv.exit()

	def __del__(self):
		logging.debug("GTA.__del__")

class Client:
	"""Holds data about each of the connected clients"""
	# TODO there is some overlap between information of the protocols
	# and information on these objects. It should probably be rethought and
	# most likely put everything here

	def __init__(self, gta):
		self.gta = gta
		self.number = None  # Identifies the client position number (used to track who controls or pilots a specific flight)
		self.type = None  # ATC or PSEUDOPILOT
		self.sector = None  # Which sector is the client connected to
		self.protocol = None  # The protocol throught which we are talking to this client
		self.t = None  # The last time sent

	def exit(self):
		if self.type == ATC:
			self.gta.controllers.remove(self)
		else:
			self.gta.pseudopilots.remove(self)
		del(self.protocol)
		del(self.gta)

	def __del__(self):
		logging.debug("Client.__del__")


class GTA_Protocol(NetstringReceiver):

	# TODO Pickle is not secure across a network by default
	# I believe it is possible to limit from which modules are classes
	# unpickled. We should implement those limits.

	def __init__(self):
		self._deferred = None
		self.command_no = None  # The current command number. Used in replies

	def connectionMade(self):
		logging.debug("Sending hello")
		self.sendMessage({"message": "hello"})

	def sendMessage(self, m):
		if sys.version_info[0] == 2 and sys.version_info[1] < 7:
			line = pickle.dumps(m, protocol=-1)  # Use the highest protocol version available
		else:
			line = dill.dumps(m)  # Use the highest protocol version available
		zline = zlib.compress(line)
		self.sendString(zline)
		# logging.debug("Sending %d characters"%len(zline))

	def sendReply(self, m):
		m2 = {"message": "reply", "command_no": self.command_no, "data": m}
		self.sendMessage(m2)

	def connectionLost(self, reason):
		if self._deferred is not None:
			self._deferred.cancel()
		logging.info("Connection lost to %s client %d" % (self.client.type, self.client.number))
		logging.debug(reason)
		try:
			self.factory.protocols.remove(self)
		except:
			logging.debug("Protocol "+str(id(self))+" already removed")
		try:
			self.client.exit()
		except:
			logging.debug("Client already removed", exc_info=True)
		del(self.client)
		# if self.factory.master_protocol==self:
		# logging.debug("The master connection has been lost. Cleaning up")
		# self.factory.gta.exit()

	def stringReceived(self, line):
		line = zlib.decompress(line)
		try:
			if sys.version_info[0] == 2 and sys.version_info[1] < 7:
				m = pickle.loads(line)
			else:
				m = dill.loads(line)
		except:
			logging.error("Unable to unpickle client message")
			return

		self.command_no = m["command_no"]
		try:
			self.factory.gta.process_message(m["data"], self)
		except:
			return

	# TODO Protocols don't seem to be garbage collected
	def __del__(self):
		logging.debug("GTA_Protocol.__del__")


class GTA_Protocol_Factory(Factory):

	protocol = GTA_Protocol  # Magic assignment necessary for twisted protocol factories
	protocols = []  # Internal variable used by GTA

	# def __init__(self, gta, fir_file, tlpv, sector, flights):
	def __init__(self, gta):
		self.gta = gta
		# self.fir_file = fir_file
		# self.tlpv = tlpv
		# self.sector = sector
		# self.flights = flights

	# TODO The Protocol Factory doesn't seem to be garbage collected
	def __del__(self):
		logging.debug("GTA_Protocol_Factory.__del__")
