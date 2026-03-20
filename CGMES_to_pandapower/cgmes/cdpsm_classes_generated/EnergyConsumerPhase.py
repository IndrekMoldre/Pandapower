from cimpy.cgmes_v2_4_15.PowerSystemResource import PowerSystemResource
from .CGMESProfile import Profile


class EnergyConsumerPhase(PowerSystemResource):
    """
    A single phase of an energy consumer. Used for per-phase load modelling in unbalanced distribution systems.

    :EnergyConsumer: The energy consumer to which this phase belongs. Default: None
    :p: Active power of the load on this phase (MW). Load sign convention is used. Default: 0.0
    :pfixed: Active power of the fixed portion of the load on this phase (MW). Default: 0.0
    :phase: Phase of this energy consumer phase (A, B, C, N, s1, s2). Default: None
    :q: Reactive power of the load on this phase (MVAr). Load sign convention is used. Default: 0.0
    :qfixed: Reactive power of the fixed portion of the load on this phase (MVAr). Default: 0.0
    """

    possibleProfileList = {
        "class": [Profile.EQ.value, ],
        "EnergyConsumer": [Profile.EQ.value, ],
        "p": [Profile.EQ.value, ],
        "pfixed": [Profile.EQ.value, ],
        "phase": [Profile.EQ.value, ],
        "q": [Profile.EQ.value, ],
        "qfixed": [Profile.EQ.value, ],
    }

    serializationProfile = {}

    recommendedClassProfile = Profile.EQ.value

    __doc__ += "\nDocumentation of parent class PowerSystemResource:\n" + PowerSystemResource.__doc__

    def __init__(self, EnergyConsumer = None, p = 0.0, pfixed = 0.0, phase = None, q = 0.0, qfixed = 0.0, *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.EnergyConsumer = EnergyConsumer
        self.p = p
        self.pfixed = pfixed
        self.phase = phase
        self.q = q
        self.qfixed = qfixed

    def __str__(self):
        str = "class=EnergyConsumerPhase\n"
        attributes = self.__dict__
        for key in attributes.keys():
            str = str + key + "={}\n".format(repr(attributes[key]))
        return str
