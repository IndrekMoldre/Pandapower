from .PerLengthImpedance import PerLengthImpedance
from .CGMESProfile import Profile


class PerLengthPhaseImpedance(PerLengthImpedance):
    """
    Impedance and admittance parameters per unit length for an n-wire unbalanced line segment. The matrix elements are given by PhaseImpedanceData objects.

    :conductorCount: Number of conductors (including the neutral). Gives the dimension of the square impedance matrix. Default: 0
    """

    possibleProfileList = {
        "class": [Profile.EQ.value, ],
        "conductorCount": [Profile.EQ.value, ],
    }

    serializationProfile = {}

    recommendedClassProfile = Profile.EQ.value

    __doc__ += "\nDocumentation of parent class PerLengthImpedance:\n" + PerLengthImpedance.__doc__

    def __init__(self, conductorCount = 0, *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.conductorCount = conductorCount

    def __str__(self):
        str = "class=PerLengthPhaseImpedance\n"
        attributes = self.__dict__
        for key in attributes.keys():
            str = str + key + "={}\n".format(repr(attributes[key]))
        return str
