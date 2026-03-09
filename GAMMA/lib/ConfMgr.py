#!/usr/bin/python
# -*- coding:iso8859-15 -*-
# $Id: $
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
"""Management of user preferences stored in app. configuration file"""

import ConfigParser
import logging

_config_file_name = "GAMMA.ini"  # Local machine
_new_config_file = "//nacl0400/INTERREGIONAL/GAMMA/08 GAMMA PRODUCCION/GAMMA/GAMMA.ini"  # "/PRODUCION/GAMMA" directory


class GammaConfNew(object):
    def __init__(self):
        self.newcp = ConfigParser.ConfigParser()
        try:
            config_fp = open(_new_config_file, "r")
            self.newcp.readfp(config_fp)  # New config for version value
            config_fp.close()

        except:
            logging.warning("Failed to read file system server.")
            config_fp = open(_config_file_name, "r")
            self.newcp.readfp(config_fp)  # New config for version value
            config_fp.close()
            logging.warning("Continue with local version...")

        self.ver = self.read_option('Global', 'ver')

    def read_option(self, section, name):
        try:
            value = self.newcp.get(section, name)
        except:
            self.cp = ConfigParser.ConfigParser()
            config_fp = open(_config_file_name, "r")
            self.cp.readfp(config_fp)  # Current config values
            config_fp.close()
            value = self.cp.get('Global', 'ver')
            print(" ")
            print(" WARNING!!")
            print(" Failed to read remote version")
            print(" Continue with local version..")
            print("-------------------------------")
            print(" ")
            logging.debug("Failed to read remote version. Continue with local version..")
        return value


class GammaConfig(object):
    """Class containing all of the configuration options for GAMMA"""

    def __init__(self):
        self.cp = ConfigParser.ConfigParser()
        try:
            config_fp = open(_config_file_name, "r")
            self.cp.readfp(config_fp)  # Current config values
            config_fp.close()

        except:
            logging.warning("Trying to read config values, application configuration file missing...")

        # Start reading options

        mru = self.read_option('Global', 'connect_mru', "", "string")
        self.connect_mru = []
        for l in mru.split(","): self.connect_mru.append(l)
        self.server_port = self.read_option('Global', 'server_port', 20123, "int")
        self.cesium_dir = self.read_option('Global', 'cesium_dir', "C:\GAMMA", "string")
        self.common_dir = self.read_option('Global', 'common_dir', ".", "string")
        self.type = self.read_option('Global', 'type', "pseudopilot", "string")
        self.n_disp = self.read_option('Global', 'n_disp', 2, "int")
        self.printer_sound = self.read_option('Global', 'printer_sound', True, "bool")
        self.fir_option = self.read_option('Global', 'fir_option', "FIR MADRID", "string")
        self.sector_option = self.read_option('Global', 'sector_option', "---", "string")
        self.course_option = self.read_option('Global', 'course_option', "23", "string")
        self.phase_option = self.read_option('Global', 'phase_option', "---", "string")
        self.ver = self.read_option('Global', 'ver', "", "string")

    def save(self):
        config_fp = open(_config_file_name, "r")
        self.cp.readfp(config_fp)
        config_fp.close()
        try:
            self.cp.add_section('Global')
        except:
            pass
        for name, value in self.__dict__.items():
            if name == 'connect_mru':
                mru = ""
                for l in value: mru += l + ","
                mru = mru[0:-1]
                self.cp.set('Global', name, mru)
            elif name in (
                    'type', 'n_disp', 'fir_option', 'sector_option', 'course_option', 'phase_option', 'server_port',
                    'cesium_dir', 'common_dir'):
                self.cp.set('Global', name, value)
        config_fp = open(_config_file_name, "w+")
        self.cp.write(config_fp)
        config_fp.close()

    def read_option(self, section, name, default_value=None, type="string"):
        """Returns current value for the specified option in the specified section.
        If there is no current value for this option (either the configuration file,
        the section or the option do not exist), return the value indicated in default_value.
        """
        try:
            if type == "int":
                value = self.cp.getint(section, name)
            elif type == "float":
                value = self.cp.getfloat(section, name)
            elif type == "bool":
                value = self.cp.getboolean(section, name)
            else:
                value = self.cp.get(section, name)
        except:
            logging.debug("Failed to read option: " + str(name))
            value = default_value

        return value

    def write_option(self, section, name, value):
        """Set new value for the specified option in the specified section.
        If the section or the option were not present before this call, create
        them. If the configuration file is missing, create it.
        """
        try:
            config_fp = open(_config_file_name, "r")
            self.cp.readfp(config_fp)
            config_fp.close()
        except:
            logging.warning("Application configuration file missing. Creating it.")
        if not (self.cp.has_section(section)):
            self.cp.add_section(section)
        self.cp.set(section, name, value)
        config_fp = open(_config_file_name, "w+")
        self.cp.write(config_fp)
        config_fp.close()

