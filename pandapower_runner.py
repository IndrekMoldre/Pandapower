"""
For each unique timestamp in readings:
  - Inject p/q values into net.asymmetric_load
  - Run runpp_3ph
  - Collect res_bus_3ph and asymmetric_load results
"""
from __future__ import annotations

from datetime import datetime
from collections import defaultdict
from typing import Dict, List, Tuple

import pandas as pd
import pandapower as pp

from reading_dto import ReadingDTO
from pandapower_mapper import MappedDataPoint, W_TO_MW, VAR_TO_MVAR

UNIT_SCALE = {
    "p_a_mw":   W_TO_MW,
    "p_b_mw":   W_TO_MW,
    "p_c_mw":   W_TO_MW,
    "q_a_mvar": VAR_TO_MVAR,
    "q_b_mvar": VAR_TO_MVAR,
    "q_c_mvar": VAR_TO_MVAR,
}


def run_timeseries(
    net: pp.pandapowerNet,
    readings: List[ReadingDTO],
    mapping: List[MappedDataPoint],
) -> Tuple[pd.DataFrame, pd.DataFrame, List[str]]:
    """
    Run power flow for each unique timestamp in readings.

    Returns:
        results_df — bus voltage results with timestamp column
        loads_df   — load P/Q values with timestamp column
        log        — list of log/warning strings
    """
    log: List[str] = []

    # Build dpid -> MappedDataPoint lookup
    dp_lookup: Dict[int, MappedDataPoint] = {m.dp_id: m for m in mapping}

    # Group readings by timestamp
    by_time: Dict[datetime, Dict[int, float]] = defaultdict(dict)
    skipped = 0
    for r in readings:
        if r.time is None or r.value is None or r.datapointId is None:
            skipped += 1
            continue
        if r.datapointId not in dp_lookup:
            skipped += 1
            continue
        by_time[r.time][r.datapointId] = float(r.value)

    log.append(f"Unique timestamps: {len(by_time)}")
    log.append(f"Skipped readings (unmapped/null): {skipped}")

    if not by_time:
        raise ValueError("No valid readings to process after mapping.")

    timestamps = sorted(by_time.keys())
    all_bus_results:  List[pd.DataFrame] = []
    all_load_results: List[pd.DataFrame] = []

    for ts in timestamps:
        dpid_values = by_time[ts]

        # Inject values into net
        for dpid, value in dpid_values.items():
            m = dp_lookup[dpid]
            scaled = value * UNIT_SCALE.get(m.field, 1.0)
            net[m.element].at[m.net_index, m.field] = scaled

        # Run power flow
        try:
            pp.runpp_3ph(net, init="flat", calculate_voltage_angles=True)

            bus_res = net.res_bus_3ph.copy()
            bus_res = bus_res.merge(net.bus[["name"]], left_index=True, right_index=True)
            bus_res["timestamp"] = ts
            all_bus_results.append(bus_res)

            load_snap = net.asymmetric_load[["name", "p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"]].copy()
            load_snap["timestamp"] = ts
            all_load_results.append(load_snap)

        except Exception as e:
            log.append(f"Power flow failed at {ts}: {e}")
            continue

    if not all_bus_results:
        raise ValueError("All power flow runs failed.")

    log.append(f"Successful power flow runs: {len(all_bus_results)} / {len(timestamps)}")

    results_df = pd.concat(all_bus_results)
    loads_df   = pd.concat(all_load_results)

    return results_df, loads_df, log