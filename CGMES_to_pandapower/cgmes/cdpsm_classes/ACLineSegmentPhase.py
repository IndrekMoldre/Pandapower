"""
ACLineSegmentPhase - CDPSM Distribution Extension for CGMES
IEC 61968-13 Common Distribution Power System Model
"""

from cimpy.cgmes_v2_4_15.PowerSystemResource import PowerSystemResource


class ACLineSegmentPhase(PowerSystemResource):
    '''
    Represents a single wire of an alternating current line segment.
    Used for per-phase modeling in unbalanced distribution systems.

    :ACLineSegment: The line segment to which the phase belongs. Default: None
    :phase: The phase connection of the wire at both ends (A, B, C, N, s1, s2). Default: None
    :sequenceNumber: Number designation for this line segment phase. Used for index into PhaseImpedanceData matrix rows and columns. Default: 0
    '''

    cgmesProfile = PowerSystemResource.cgmesProfile

    possibleProfileList = {
        'class': [cgmesProfile.EQ.value, ],
        'ACLineSegment': [cgmesProfile.EQ.value, ],
        'phase': [cgmesProfile.EQ.value, ],
        'sequenceNumber': [cgmesProfile.EQ.value, ],
    }

    serializationProfile = {}

    def __init__(self, ACLineSegment=None, phase=None, sequenceNumber=0, *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.ACLineSegment = ACLineSegment
        self.phase = phase
        self.sequenceNumber = sequenceNumber

    def __str__(self):
        str_out = 'class=ACLineSegmentPhase\n'
        attributes = self.__dict__
        for key in attributes.keys():
            str_out = str_out + key + '={}\n'.format(attributes[key])
        return str_out