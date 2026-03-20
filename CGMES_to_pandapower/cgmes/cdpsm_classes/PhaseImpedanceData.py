"""
PhaseImpedanceData - CDPSM Distribution Extension for CGMES
IEC 61968-13 Common Distribution Power System Model
"""

from cimpy.cgmes_v2_4_15.Base import Base


class PhaseImpedanceData(Base):
    '''
    Impedance and admittance matrix element values.
    The diagonal elements are described by the r, x, b, and g values.
    The off-diagonal elements are described by the mutual r, x, b, and g values.

    The matrix is symmetric, so only the lower triangle values are stored.
    Phase identification is supplied by either the ACLineSegmentPhase class
    or the WirePosition class, referenced via the row and column attributes.

    :PerLengthPhaseImpedance: The per-length phase impedance this data belongs to. Default: None
    :row: Row number for the matrix element. Indexed from 1. Default: 0
    :column: Column number for the matrix element. Indexed from 1. Default: 0
    :r: Resistance per unit length, in ohms per meter. Default: 0.0
    :x: Reactance per unit length, in ohms per meter. Default: 0.0
    :b: Susceptance per unit length, in siemens per meter. Default: 0.0
    :g: Conductance per unit length, in siemens per meter. Default: 0.0
    '''

    cgmesProfile = Base.cgmesProfile

    possibleProfileList = {
        'class': [cgmesProfile.EQ.value, ],
        'PerLengthPhaseImpedance': [cgmesProfile.EQ.value, ],
        'row': [cgmesProfile.EQ.value, ],
        'column': [cgmesProfile.EQ.value, ],
        'r': [cgmesProfile.EQ.value, ],
        'x': [cgmesProfile.EQ.value, ],
        'b': [cgmesProfile.EQ.value, ],
        'g': [cgmesProfile.EQ.value, ],
    }

    serializationProfile = {}

    def __init__(self, PerLengthPhaseImpedance=None, row=0, column=0, r=0.0, x=0.0, b=0.0, g=0.0, *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.PerLengthPhaseImpedance = PerLengthPhaseImpedance
        self.row = row
        self.column = column
        self.r = r
        self.x = x
        self.b = b
        self.g = g

    def __str__(self):
        str_out = 'class=PhaseImpedanceData\n'
        attributes = self.__dict__
        for key in attributes.keys():
            str_out = str_out + key + '={}\n'.format(attributes[key])
        return str_out