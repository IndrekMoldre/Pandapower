"""
PerLengthPhaseImpedance - CDPSM Distribution Extension for CGMES
IEC 61968-13 Common Distribution Power System Model
"""

from .PerLengthImpedance import PerLengthImpedance


class PerLengthPhaseImpedance(PerLengthImpedance):
    '''
    Impedance and admittance parameters per unit length for n-wire AC line segment.
    Used for detailed per-phase modeling in unbalanced distribution systems.

    Applicable to both overhead and underground lines. Only conductorCount from 1 to 3
    is supported, resulting in 1, 3 or 6 reverse-associated PhaseImpedanceData instances.
    The impedance matrix is built from these instances, forming the lower triangle elements.

    :conductorCount: Number of conductors (including the neutral). Supported values: 1, 2, 3. Default: 0
    :PhaseImpedanceData: All phase impedance data for this per-length impedance. Default: "list"
    '''

    cgmesProfile = PerLengthImpedance.cgmesProfile

    possibleProfileList = {
        'class': [cgmesProfile.EQ.value, ],
        'conductorCount': [cgmesProfile.EQ.value, ],
        'PhaseImpedanceData': [cgmesProfile.EQ.value, ],
    }

    serializationProfile = {}

    def __init__(self, conductorCount=0, PhaseImpedanceData="list", *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.conductorCount = conductorCount
        self.PhaseImpedanceData = PhaseImpedanceData

    def __str__(self):
        str_out = 'class=PerLengthPhaseImpedance\n'
        attributes = self.__dict__
        for key in attributes.keys():
            str_out = str_out + key + '={}\n'.format(attributes[key])
        return str_out