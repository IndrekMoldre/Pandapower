"""
CDPSM (Common Distribution Power System Model) Extension Classes

These classes extend CGMES 2.4.15 with distribution modeling capabilities
from IEC 61968-13 for unbalanced 3-phase network modeling.

Classes:
- PerLengthLineParameter: Base class for per-length line parameters (IEC 61970)
- PerLengthImpedance: Base class for per-length impedance (IEC 61970)
- ACLineSegmentPhase: Per-phase line modeling
- PerLengthPhaseImpedance: Phase impedance matrix container
- PhaseImpedanceData: Individual matrix element data
- EnergyConsumerPhase: Per-phase load modeling
"""

from .PerLengthLineParameter import PerLengthLineParameter
from .PerLengthImpedance import PerLengthImpedance
from .ACLineSegmentPhase import ACLineSegmentPhase
from .PerLengthPhaseImpedance import PerLengthPhaseImpedance
from .PhaseImpedanceData import PhaseImpedanceData
from .EnergyConsumerPhase import EnergyConsumerPhase

__all__ = [
    'PerLengthLineParameter',
    'PerLengthImpedance',
    'ACLineSegmentPhase',
    'PerLengthPhaseImpedance',
    'PhaseImpedanceData',
    'EnergyConsumerPhase',
]