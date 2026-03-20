"""
Maps DataPoints to pandapower net elements (asymmetric_load / bus)
using the bus code prefix extracted from the identifier.

Identifier pattern: B632_W_phsA_, B632_PhV_phsA_, B632_VAr_phsB_, etc.
Load name pattern:  B632MMXU1
Bus name pattern:   B632
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pandapower as pp

from datapoint import DataPoint

# ── Regex patterns ────────────────────────────────────────────────────────────
BUS_PREFIX_RE = re.compile(r"^(B\d{3})")
SIG_RE = re.compile(r"_(PhV|W|VAr|TotW|TotVAr)(?:_phs([ABC]))?_")

# ── Signal -> pandapower field mapping ────────────────────────────────────────
SIGNAL_TO_PP: Dict[Tuple[str, Optional[str]], Tuple[str, str]] = {
    ("W",   "A"): ("asymmetric_load", "p_a_mw"),
    ("W",   "B"): ("asymmetric_load", "p_b_mw"),
    ("W",   "C"): ("asymmetric_load", "p_c_mw"),
    ("VAr", "A"): ("asymmetric_load", "q_a_mvar"),
    ("VAr", "B"): ("asymmetric_load", "q_b_mvar"),
    ("VAr", "C"): ("asymmetric_load", "q_c_mvar"),
}

W_TO_MW     = 1e-6
VAR_TO_MVAR = 1e-6


@dataclass
class MappedDataPoint:
    dp_id:      int
    identifier: str
    bus_code:   str
    signal:     str
    phase:      Optional[str]
    element:    str
    field:      str
    net_index:  int


def build_mapping(net: pp.pandapowerNet, datapoints: List[DataPoint]) -> List[MappedDataPoint]:
    """Match each DataPoint identifier to a pandapower net element."""

    # bus_code -> asymmetric_load index
    load_map: Dict[str, int] = {}
    for idx, row in net.asymmetric_load.iterrows():
        m = BUS_PREFIX_RE.match(str(row["name"]))
        if m:
            load_map[m.group(1)] = idx

    # bus_code -> bus index
    bus_map: Dict[str, int] = {}
    for idx, row in net.bus.iterrows():
        m = BUS_PREFIX_RE.match(str(row["name"]))
        if m:
            bus_map[m.group(1)] = idx

    mapped: List[MappedDataPoint] = []

    for dp in datapoints:
        ident = str(dp.identifier or "").strip()
        m_bus = BUS_PREFIX_RE.match(ident)
        m_sig = SIG_RE.search(ident)
        if not m_bus or not m_sig:
            continue

        bus_code = m_bus.group(1)
        signal   = m_sig.group(1)
        phase    = m_sig.group(2)

        pp_target = SIGNAL_TO_PP.get((signal, phase))
        if not pp_target:
            continue

        element, field = pp_target
        net_index = load_map.get(bus_code) if element == "asymmetric_load" else bus_map.get(bus_code)
        if net_index is None:
            continue

        mapped.append(MappedDataPoint(
            dp_id=dp.id,
            identifier=ident,
            bus_code=bus_code,
            signal=signal,
            phase=phase,
            element=element,
            field=field,
            net_index=net_index,
        ))

    return mapped