"""
Generated from the CGMES files via cimgen: https://github.com/sogno-platform/cimgen
"""

from enum import Enum


# Mapping between the profiles and their short names
short_profile_name = {
    "EquipmentPhaseExtension": "EQ",
}
long_profile_name = {
    "EQ": "EquipmentPhaseExtension",
}
profile_uris = {  # Those are strings, not real addresses, hence the NOSONAR.
    "EQ": [
        "http://www.ree.es/CIM/EquipmentPhaseExtension/1/0",  # NOSONAR
    ],
}


class Profile(Enum):
    """Enum containing all CGMES profiles and their export priority."""

    EQ = 0

    def long_name(self):
        return long_profile_name[self.name]

    def uris(self):
        return profile_uris[self.name]

    @classmethod
    def from_long_name(cls, long_name):
        return cls[short_profile_name[long_name]]
