"""
EnergyConsumerPhase - CDPSM Distribution Extension for CGMES
IEC 61968-13 Common Distribution Power System Model
"""

from cimpy.cgmes_v2_4_15.PowerSystemResource import PowerSystemResource


class EnergyConsumerPhase(PowerSystemResource):
    '''
    A single phase of an energy consumer (load).
    Used for per-phase load modeling in unbalanced distribution systems.

    :EnergyConsumer: The energy consumer to which this phase belongs. Default: None
    :phase: Phase of this energy consumer (A, B, C, N, s1, s2). Default: None
    :p: Active power of the load on this phase. Load sign convention is used. Default: 0.0
    :q: Reactive power of the load on this phase. Load sign convention is used. Default: 0.0
    :pfixed: Active power of the load that is a fixed quantity on this phase. Load sign convention is used. Default: 0.0
    :qfixed: Reactive power of the load that is a fixed quantity on this phase. Load sign convention is used. Default: 0.0
    '''

    cgmesProfile = PowerSystemResource.cgmesProfile

    possibleProfileList = {
        'class': [cgmesProfile.EQ.value, cgmesProfile.SSH.value, ],
        'EnergyConsumer': [cgmesProfile.EQ.value, ],
        'phase': [cgmesProfile.EQ.value, ],
        'p': [cgmesProfile.SSH.value, ],
        'q': [cgmesProfile.SSH.value, ],
        'pfixed': [cgmesProfile.EQ.value, ],
        'qfixed': [cgmesProfile.EQ.value, ],
    }

    serializationProfile = {}

    def __init__(self, EnergyConsumer=None, phase=None, p=0.0, q=0.0, pfixed=0.0, qfixed=0.0, *args, **kw_args):
        super().__init__(*args, **kw_args)

        self.EnergyConsumer = EnergyConsumer
        self.phase = phase
        self.p = p
        self.q = q
        self.pfixed = pfixed
        self.qfixed = qfixed

    def __str__(self):
        str_out = 'class=EnergyConsumerPhase\n'
        attributes = self.__dict__
        for key in attributes.keys():
            str_out = str_out + key + '={}\n'.format(attributes[key])
        return str_out