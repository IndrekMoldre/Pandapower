from cimpy.cgmes_v2_4_15.Base import Base
from .CGMESProfile import Profile


class PhaseImpedanceData(Base):
    """
    One element of the per-phase impedance/admittance matrix. Row and column indices are 1-based. Only the lower triangle is required for symmetric matrices.

    :PerLengthPhaseImpedance: The impedance matrix this element belongs to. Default: None
    :b: Susceptance per unit length for this matrix element (S/km). Default: 0.0
    :column: Column number for this matrix element. 1-based. Default: 0
    :g: Conductance per unit length for this matrix element (S/km). Default: 0.0
    :r: Resistance per unit length for this matrix element (Ω/km). Default: 0.0
    :row: Row number for this matrix element. 1-based. Default: 0
    :x: Reactance per unit length for this matrix element (Ω/km). Default: 0.0
    """

    possibleProfileList = {
        "class": [Profile.EQ.value, ],
        "PerLengthPhaseImpedance": [Profile.EQ.value, ],
        "b": [Profile.EQ.value, ],
        "column": [Profile.EQ.value, ],
        "g": [Profile.EQ.value, ],
        "r": [Profile.EQ.value, ],
        "row": [Profile.EQ.value, ],
        "x": [Profile.EQ.value, ],
    }

    serializationProfile = {}

    recommendedClassProfile = Profile.EQ.value


    def __init__(self, PerLengthPhaseImpedance = None, b = 0.0, column = 0, g = 0.0, r = 0.0, row = 0, x = 0.0):

        self.PerLengthPhaseImpedance = PerLengthPhaseImpedance
        self.b = b
        self.column = column
        self.g = g
        self.r = r
        self.row = row
        self.x = x

    def __str__(self):
        str = "class=PhaseImpedanceData\n"
        attributes = self.__dict__
        for key in attributes.keys():
            str = str + key + "={}\n".format(repr(attributes[key]))
        return str
