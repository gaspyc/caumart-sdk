# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
# companymanager/adapters/permissions.py

from enum import Enum


class AdapterPermission(str, Enum):
    READ_FILES = "read_files"
    WRITE_FILES = "write_files"
    NETWORK = "network"
    DATABASE = "database"
