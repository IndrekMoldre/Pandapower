from cimpy.cgmes_v2_4_15.IdentifiedObject import IdentifiedObject
from .CGMESProfile import Profile


class PerLengthImpedance(IdentifiedObject):
    """
    Abstract per-length impedance. Parent of PerLengthPhaseImpedance.

    """

    possibleProfileList = {
        "class": [Profile.EQ.value, ],
    }

    serializationProfile = {}

    recommendedClassProfile = Profile.EQ.value

    __doc__ += "\nDocumentation of parent class IdentifiedObject:\n" + IdentifiedObject.__doc__

    def __init__(self, *args, **kw_args):
        super().__init__(*args, **kw_args)

        pass

    def __str__(self):
        str = "class=PerLengthImpedance\n"
        attributes = self.__dict__
        for key in attributes.keys():
            str = str + key + "={}\n".format(repr(attributes[key]))
        return str
