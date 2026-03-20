from cimpy.cgmes_v2_4_15.PowerSystemResource import PowerSystemResource
from .CGMESProfile import Profile


class ACLineSegmentPhase(PowerSystemResource):
    """
    Represents a single conductor of an ACLineSegment for unbalanced per-phase analysis.

    :ACLineSegment: The line segment to which this conductor belongs. Default: None
    :phase: The phase identification of the line conductor (A, B, C, N, etc.). Default: None
    :sequenceNumber: Index into the impedance matrix rows/columns. 1-based. Default: 0
    """

    possibleProfileList = {
        "class": [Profile.EQ.value, ],
        "ACLineSegment": [Profile.EQ.value, ],
        "phase": [Profile.EQ.value, ],
        "sequenceNumber": [Profile.EQ.value, ],
    }

    serializationProfile = {}

    recommendedClassProfile = Profile.EQ.value

    __doc__ += "\nDocumentation of parent class PowerSystemResource:\n" + PowerSystemResource.__doc__

    def __init__(self, ACLineSegment = None, phase = None, sequenceNumber = 0, *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.ACLineSegment = ACLineSegment
        self.phase = phase
        self.sequenceNumber = sequenceNumber

    def __str__(self):
        str = "class=ACLineSegmentPhase\n"
        attributes = self.__dict__
        for key in attributes.keys():
            str = str + key + "={}\n".format(repr(attributes[key]))
        return str
