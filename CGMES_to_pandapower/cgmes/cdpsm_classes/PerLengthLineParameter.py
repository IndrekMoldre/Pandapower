"""
PerLengthLineParameter - CIM Base Class for CDPSM Extension
IEC 61970 Common Information Model
"""

from cimpy.cgmes_v2_4_15.IdentifiedObject import IdentifiedObject


class PerLengthLineParameter(IdentifiedObject):
    '''
    Common type for per-length electrical parameters of AC line segments.
    This is an abstract class from which PerLengthImpedance and other
    per-length parameter classes inherit.

    Per IEC 61970, this class inherits from IdentifiedObject and provides
    the base for all per-unit-length line parameters.
    '''

    cgmesProfile = IdentifiedObject.cgmesProfile

    possibleProfileList = {
        'class': [cgmesProfile.EQ.value, ],
    }

    serializationProfile = {}

    def __init__(self, *args, **kw_args):
        super().__init__(*args, **kw_args)

    def __str__(self):
        str_out = 'class=PerLengthLineParameter\n'
        attributes = self.__dict__
        for key in attributes.keys():
            str_out = str_out + key + '={}\n'.format(attributes[key])
        return str_out
