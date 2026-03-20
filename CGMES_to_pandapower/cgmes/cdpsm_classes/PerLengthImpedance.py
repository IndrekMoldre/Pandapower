"""
PerLengthImpedance - CIM Base Class for CDPSM Extension
IEC 61970 Common Information Model
"""

from .PerLengthLineParameter import PerLengthLineParameter


class PerLengthImpedance(PerLengthLineParameter):
    '''
    Common type for per-length impedance of AC line segments.
    This is the base class for PerLengthSequenceImpedance and PerLengthPhaseImpedance.

    Per IEC 61970, this class inherits from PerLengthLineParameter and serves as
    the parent for both sequence and phase impedance specifications.

    Utilities often call this a "line code", and other ACLineSegment instances
    can share the same PerLengthImpedance.
    '''

    cgmesProfile = PerLengthLineParameter.cgmesProfile

    possibleProfileList = {
        'class': [cgmesProfile.EQ.value, ],
    }

    serializationProfile = {}

    def __init__(self, *args, **kw_args):
        super().__init__(*args, **kw_args)

    def __str__(self):
        str_out = 'class=PerLengthImpedance\n'
        attributes = self.__dict__
        for key in attributes.keys():
            str_out = str_out + key + '={}\n'.format(attributes[key])
        return str_out
