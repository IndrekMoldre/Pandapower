"""
pandapower backend for CGMES conversion

Parses CGMES XML files with the cgmes submodule, then builds a fresh
pandapower network directly from the parsed objects — no from_cim() used.

Usage:
    python convert.py --EQ EQ.xml --TP TP.xml output.json [--run-pf] [--freq 50]

    or in Python:
        from convert import CGMES_to_pandapower
        net = CGMES_to_pandapower('EQ.xml', 'TP.xml')
"""

import math
import re
import sys
import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from cgmes import parse_cgmes_files

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())


# ── Section 1: CGMES extraction helpers ──────────────────────────────────────
# Framework-agnostic helpers that walk the topology dict returned by
# parse_cgmes_files() and extract the data we need.

def norm_ref(ref) -> Optional[str]:
    """Normalise a CIM reference to a bare mRID string."""
    if ref is None:
        return None
    if hasattr(ref, "mRID"):
        return ref.mRID
    if isinstance(ref, str):
        return ref.split("#")[-1]
    return str(ref)


def norm_key(value: Any) -> str:
    """Normalise an ID/name to a stable, case-insensitive hex-like key."""
    if value is None:
        return ""
    s = str(value).strip()
    m = re.search(r"\.\:\:([0-9A-Fa-f\-]+)\:\:", s)
    if m:
        s = m.group(1)
    s = s.lstrip("_")
    s = re.sub(r"[^0-9A-Fa-f]", "", s)
    return s.lower()


def _find_object_by_id(cgmes_objects: Dict, target_id: str) -> Optional[Any]:
    """Find an object by ID, trying common mRID formats."""
    if not target_id:
        return None
    for k in (target_id, f"_{target_id}", target_id.lstrip("_")):
        if k in cgmes_objects:
            return cgmes_objects[k]
    return None


def build_plpi_to_data(cgmes_objects: Dict) -> Dict[str, List[Any]]:
    """Map PerLengthPhaseImpedance.mRID → list[PhaseImpedanceData]."""
    mapping: Dict[str, List] = defaultdict(list)
    for obj in cgmes_objects.values():
        if type(obj).__name__ != "PhaseImpedanceData":
            continue
        owner = norm_ref(
            getattr(obj, "PerLengthPhaseImpedance", None)
            or getattr(obj, "perLengthPhaseImpedance", None)
        )
        if owner:
            mapping[owner].append(obj)
    return dict(mapping)


def build_ZY_matrices(line_obj: Any, plpi_to_data: Dict) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
    """Build series-Z and shunt-Y matrices for an ACLineSegment."""
    pli = norm_ref(
        getattr(line_obj, "PerLengthImpedance", None)
        or getattr(line_obj, "perLengthImpedance", None)
    )
    data = plpi_to_data.get(pli, [])
    if not data:
        return None, None

    n = max(int(getattr(d, "row", 0)) for d in data)
    n = max(n, max(int(getattr(d, "column", 0)) for d in data))

    R, X, G, B = (np.zeros((n, n)) for _ in range(4))
    for d in data:
        r, c = int(getattr(d, "row")) - 1, int(getattr(d, "column")) - 1
        R[r, c] = float(getattr(d, "r", 0.0) or 0.0)
        X[r, c] = float(getattr(d, "x", 0.0) or 0.0)
        G[r, c] = float(getattr(d, "g", 0.0) or 0.0)
        B[r, c] = float(getattr(d, "b", 0.0) or 0.0)
    return R + 1j * X, G + 1j * B


def build_line_to_phases(cgmes_objects: Dict) -> Dict[str, List[Tuple[int, str]]]:
    """Map ACLineSegment.mRID → list[(sequenceNumber, phaseLetter)]."""
    mapping: Dict[str, List] = defaultdict(list)
    for obj in cgmes_objects.values():
        if type(obj).__name__ != "ACLineSegmentPhase":
            continue
        lid = norm_ref(getattr(obj, "ACLineSegment", None) or getattr(obj, "acLineSegment", None))
        if not lid:
            continue
        seq = int(getattr(obj, "sequenceNumber", 0) or 0)
        phase = str(getattr(obj, "phase", "") or "")
        if "." in phase:
            phase = phase.split(".")[-1]
        mapping[lid].append((seq, phase.upper().strip()))
    return dict(mapping)


def select_phases_and_slice_matrices(
    line_id: str, Z: np.ndarray, Y: np.ndarray, line_to_phases: Dict
) -> Tuple[List[str], np.ndarray, np.ndarray]:
    """Return (phases, Z_sliced, Y_sliced) for a line."""
    phases = [p for _, p in sorted(line_to_phases.get(line_id, []), key=lambda t: t[0])
              if p in ("A", "B", "C")]
    n = Z.shape[0]
    if phases and n == len(phases):
        return phases, Z, Y
    if phases and n == 3 and len(phases) in (1, 2):
        idx_map = {"A": 0, "B": 1, "C": 2}
        pick = [idx_map[p] for p in phases]
        return phases, Z[np.ix_(pick, pick)], Y[np.ix_(pick, pick)]
    return ["A", "B", "C"][:n], Z, Y


def build_ce_to_terminals(cgmes_objects: Dict) -> Dict[str, List[Any]]:
    """Map ConductingEquipment.mRID (stripped) → list[Terminal]."""
    mapping: Dict[str, List] = defaultdict(list)
    for obj in cgmes_objects.values():
        if type(obj).__name__ != "Terminal":
            continue
        ce = norm_ref(
            getattr(obj, "ConductingEquipment", None)
            or getattr(obj, "conductingEquipment", None)
        )
        if ce:
            mapping[ce.lstrip("_").lstrip("#")].append(obj)
    return dict(mapping)


def build_cn_name_index(cgmes_objects: Dict) -> Dict[str, str]:
    """Map ConnectivityNode.mRID → human-readable name."""
    index: Dict[str, str] = {}
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ == "ConnectivityNode":
            cid = getattr(obj, "mRID", obj_id)
            index[cid] = getattr(obj, "name", None) or cid
    return index


def extract_line_data(cgmes_objects: Dict) -> List[Dict]:
    """Extract ACLineSegment records with Z/Y matrices and bus connectivity."""
    plpi_to_data   = build_plpi_to_data(cgmes_objects)
    line_to_phases = build_line_to_phases(cgmes_objects)
    ce_to_terms    = build_ce_to_terminals(cgmes_objects)
    cn_name_idx    = build_cn_name_index(cgmes_objects)

    lines = []
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ != "ACLineSegment":
            continue
        line_id = getattr(obj, "mRID", obj_id)
        rec: Dict[str, Any] = {
            "id":     line_id,
            "name":   getattr(obj, "name", line_id),
            "length": float(getattr(obj, "length", 1.0) or 1.0),
        }

        bv = norm_ref(getattr(obj, "BaseVoltage", None) or getattr(obj, "baseVoltage", None))
        if bv:
            bv_obj = _find_object_by_id(cgmes_objects, bv)
            if bv_obj:
                rec["Vnom"] = float(getattr(bv_obj, "nominalVoltage", 1.0) or 1.0)

        Z, Y = build_ZY_matrices(obj, plpi_to_data)
        if Z is not None:
            Y = Y if Y is not None else np.zeros_like(Z)
            phases, Z_use, Y_use = select_phases_and_slice_matrices(line_id, Z, Y, line_to_phases)
            rec["Z_matrix"] = Z_use
            rec["Y_matrix"] = Y_use
            rec["phases"]   = phases

        ts = sorted(ce_to_terms.get(line_id.lstrip("_").lstrip("#"), []),
                    key=lambda t: int(getattr(t, "sequenceNumber", 0)))
        cn_names = [
            cn_name_idx.get(norm_ref(
                getattr(t, "ConnectivityNode", None) or getattr(t, "connectivityNode", None)
            ) or "", "")
            for t in ts
        ]
        rec["bus_from_name"] = cn_names[0] if len(cn_names) > 0 else None
        rec["bus_to_name"]   = cn_names[1] if len(cn_names) > 1 else None
        lines.append(rec)

    return lines


def extract_load_data(cgmes_objects: Dict) -> List[Dict]:
    """Extract EnergyConsumer records, including per-phase data."""
    phase_by_consumer: Dict[str, List] = defaultdict(list)
    for obj in cgmes_objects.values():
        if type(obj).__name__ != "EnergyConsumerPhase":
            continue
        parent = getattr(obj, "EnergyConsumer", None)
        if parent and hasattr(parent, "mRID"):
            phase_by_consumer[parent.mRID].append({
                "phase":  getattr(obj, "phase", None),
                "p":      float(getattr(obj, "p",      0.0) or 0.0),
                "q":      float(getattr(obj, "q",      0.0) or 0.0),
                "pfixed": float(getattr(obj, "pfixed", 0.0) or 0.0),
                "qfixed": float(getattr(obj, "qfixed", 0.0) or 0.0),
            })

    loads = []
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ not in ("EnergyConsumer", "ConformLoad"):
            continue
        p = float(getattr(obj, "p", 0.0) or 0.0)
        q = float(getattr(obj, "q", 0.0) or 0.0)
        if abs(p) > 1e6: p /= 1e6
        if abs(q) > 1e6: q /= 1e6

        phase_conn = getattr(obj, "phaseConnection", None)
        if phase_conn:
            phase_conn = str(phase_conn).split(".")[-1]

        rec: Dict[str, Any] = {
            "id":              obj_id,
            "name":            getattr(obj, "name", obj_id),
            "p":               p,
            "q":               q,
            "phaseConnection": phase_conn,
        }

        if obj_id in phase_by_consumer:
            phase_p, phase_q = {}, {}
            for ph in phase_by_consumer[obj_id]:
                key = str(ph["phase"]) if ph["phase"] else "unknown"
                ph_p = ph["p"] if ph["p"] != 0.0 else ph["pfixed"]
                ph_q = ph["q"] if ph["q"] != 0.0 else ph["qfixed"]
                if abs(ph_p) > 1e6: ph_p /= 1e6
                if abs(ph_q) > 1e6: ph_q /= 1e6
                phase_p[key] = ph_p
                phase_q[key] = ph_q
            rec["phase_p"] = phase_p
            rec["phase_q"] = phase_q

        loads.append(rec)
    return loads


def extract_transformer_data(cgmes_objects: Dict) -> List[Dict]:
    """Extract PowerTransformer winding-connection records."""
    trafo_ends = _collect_trafo_ends(cgmes_objects)
    result = []
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ != "PowerTransformer":
            continue
        mid  = getattr(obj, "mRID", obj_id)
        name = getattr(obj, "name", mid)
        ends = trafo_ends.get(mid.lstrip("_"), [])
        if len(ends) < 2:
            continue
        ck1 = getattr(ends[0], "connectionKind", None)
        ck2 = getattr(ends[1], "connectionKind", None)
        result.append({
            "id":     mid,
            "name":   name,
            "conn_f": str(ck1) if ck1 else None,
            "conn_t": str(ck2) if ck2 else None,
        })
    return result


# ── Section 2: Line parameter conversion ─────────────────────────────────────

def z_matrix_to_sequence_params(
    Z: np.ndarray, Y: np.ndarray, freq_hz: float = 50.0
) -> Dict[str, float]:
    """
    Convert phase-domain Z/Y matrices (Ω/km, S/km) to positive- and
    zero-sequence parameters for pandapower's line model.
    """
    Z_sym = (Z + Z.T) / 2.0
    Y_sym = (Y + Y.T) / 2.0
    n     = Z_sym.shape[0]
    omega = 2.0 * math.pi * freq_hz

    if n == 1:
        Z1, Z0 = Z_sym[0, 0], Z_sym[0, 0]
        Y1, Y0 = Y_sym[0, 0], Y_sym[0, 0]
    elif n >= 3:
        idx    = list(range(n))
        Z_self = np.mean(Z_sym[idx, idx])
        offs   = [Z_sym[i, j] for i in range(n) for j in range(i + 1, n)]
        Z_mut  = np.mean(offs) if offs else 0j
        Z1     = Z_self - Z_mut
        Z0     = Z_self + 2.0 * Z_mut

        Y_self = np.mean(Y_sym[idx, idx])
        offs_y = [Y_sym[i, j] for i in range(n) for j in range(i + 1, n)]
        Y_mut  = np.mean(offs_y) if offs_y else 0j
        Y1     = Y_self - Y_mut
        Y0     = Y_self + 2.0 * Y_mut
    else:  # 2×2: diagonal average
        Z1 = Z0 = np.mean(np.diag(Z_sym))
        Y1 = Y0 = np.mean(np.diag(Y_sym))

    def _c_nf(Yv: complex) -> float:
        return max(float(-np.imag(Yv) / omega * 1e9), 0.0) if omega > 0 else 0.0

    def _g_us(Yv: complex) -> float:
        return max(float(np.real(Yv) * 1e6), 0.0)

    return {
        "r":  float(np.real(Z1)), "x":  float(np.imag(Z1)),
        "c":  _c_nf(Y1),          "g":  _g_us(Y1),
        "r0": float(np.real(Z0)), "x0": float(np.imag(Z0)),
        "c0": _c_nf(Y0),          "g0": _g_us(Y0),
    }


# ── Section 3: Network builder ────────────────────────────────────────────────

def _build_cn_voltage(cgmes_objects: Dict) -> Dict[str, float]:
    """
    Map ConnectivityNode mRID → nominal voltage in kV.
    Traces the CGMES hierarchy: CN → VoltageLevel/Bay → BaseVoltage.
    """
    # BaseVoltage → kV
    bv_kv: Dict[str, float] = {}
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ == "BaseVoltage":
            mid = getattr(obj, "mRID", obj_id)
            kv  = float(getattr(obj, "nominalVoltage", 1.0) or 1.0)
            bv_kv[mid] = kv
            bv_kv[mid.lstrip("_")] = kv

    # VoltageLevel → kV
    vl_kv: Dict[str, float] = {}
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ == "VoltageLevel":
            mid    = getattr(obj, "mRID", obj_id)
            bv_ref = norm_ref(getattr(obj, "BaseVoltage", None) or getattr(obj, "baseVoltage", None))
            kv     = bv_kv.get(bv_ref, 1.0) if bv_ref else 1.0
            vl_kv[mid] = kv
            vl_kv[mid.lstrip("_")] = kv

    # Bay → kV (via its VoltageLevel)
    bay_kv: Dict[str, float] = {}
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ == "Bay":
            mid    = getattr(obj, "mRID", obj_id)
            vl_ref = norm_ref(getattr(obj, "VoltageLevel", None) or getattr(obj, "voltageLevel", None))
            kv     = vl_kv.get(vl_ref, 1.0) if vl_ref else 1.0
            bay_kv[mid] = kv
            bay_kv[mid.lstrip("_")] = kv

    # ConnectivityNode → kV (via its container)
    cn_kv: Dict[str, float] = {}
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ != "ConnectivityNode":
            continue
        mid  = getattr(obj, "mRID", obj_id)
        cref = norm_ref(
            getattr(obj, "ConnectivityNodeContainer", None)
            or getattr(obj, "connectivityNodeContainer", None)
        )
        kv = 1.0
        if cref:
            kv = vl_kv.get(cref) or bay_kv.get(cref) or 1.0
        cn_kv[mid] = kv
        cn_kv[mid.lstrip("_")] = kv

    return cn_kv


def _collect_trafo_ends(cgmes_objects: Dict) -> Dict[str, List[Any]]:
    """Map PowerTransformer mRID (stripped) → sorted list[PowerTransformerEnd]."""
    raw: Dict[str, List] = defaultdict(list)
    for obj in cgmes_objects.values():
        if type(obj).__name__ != "PowerTransformerEnd":
            continue
        pt_ref = norm_ref(
            getattr(obj, "PowerTransformer", None)
            or getattr(obj, "powerTransformer", None)
        )
        if pt_ref:
            raw[pt_ref.lstrip("_")].append(obj)

    return {
        k: sorted(ends, key=lambda e: int(getattr(e, "endNumber", 0) or 0))
        for k, ends in raw.items()
    }


def _ce_bus_indices(ce_id: str, ce_to_terms: Dict, cn_to_bus: Dict[str, int]) -> List[int]:
    """Return ordered bus indices for a conducting equipment's terminals."""
    ce_clean = str(ce_id).lstrip("_").lstrip("#")
    terminals = sorted(
        ce_to_terms.get(ce_clean, []),
        key=lambda t: int(getattr(t, "sequenceNumber", 0)),
    )
    result = []
    for t in terminals:
        cn_ref = norm_ref(
            getattr(t, "ConnectivityNode", None)
            or getattr(t, "connectivityNode", None)
        )
        if cn_ref:
            bus_idx = cn_to_bus.get(cn_ref) or cn_to_bus.get(cn_ref.lstrip("_"))
            if bus_idx is not None:
                result.append(int(bus_idx))
    return result


def _normalize_phase_key(phase_name: str) -> Optional[str]:
    """Normalise 'SinglePhaseKind.A' or 'A' to 'A', 'B', or 'C'."""
    s = str(phase_name).split(".")[-1].upper().strip()
    return s if s in ("A", "B", "C") else None


def _map_winding_conn(conn_kind: Optional[str]) -> Optional[str]:
    """Map WindingConnection string to a pandapower vector-group component."""
    if not conn_kind:
        return None
    s = str(conn_kind).split(".")[-1].strip()
    return {"Yn": "YN", "Y": "Y", "D": "D", "Z": "Z", "Zn": "ZN"}.get(s)


# (hv_conn, lv_conn) → (vector_group_str, clock_position)
_VECTOR_GROUP_TABLE: Dict[Tuple[str, str], Tuple[str, int]] = {
    ("YN", "YN"): ("YNyn",  0),
    ("YN", "Y"):  ("YNy",   0),
    ("YN", "D"):  ("YNd",   1),
    ("YN", "ZN"): ("YNzn", 11),
    ("Y",  "YN"): ("Yyn",   0),
    ("Y",  "Y"):  ("Yy",    0),
    ("Y",  "D"):  ("Yd",    1),
    ("D",  "YN"): ("Dyn",  11),
    ("D",  "Y"):  ("Dy",   11),
    ("D",  "D"):  ("Dd",    0),
    ("D",  "ZN"): ("Dzn",  11),
}


def build_pp_from_cgmes(cgmes_objects: Dict, freq_hz: float = 50.0) -> Any:
    """
    Build a fresh pandapower network from parsed CGMES objects.

    Creates buses, lines, transformers, asymmetric loads, and an external grid
    directly from the topology dict — no from_cim() dependency.

    Parameters
    ----------
    cgmes_objects : dict
        Parsed CGMES topology dict as returned by parse_cgmes_files()['topology'].
    freq_hz : float
        System frequency in Hz (default 50).

    Returns
    -------
    pandapowerNet
    """
    import pandapower as pp

    net = pp.create_empty_network(f_hz=freq_hz)

    # Pre-build indexes
    ce_to_terms    = build_ce_to_terminals(cgmes_objects)
    plpi_to_data   = build_plpi_to_data(cgmes_objects)
    line_to_phases = build_line_to_phases(cgmes_objects)
    cn_voltage     = _build_cn_voltage(cgmes_objects)
    trafo_ends     = _collect_trafo_ends(cgmes_objects)

    # ── Buses (one per ConnectivityNode) ──────────────────────────────────────
    cn_to_bus: Dict[str, int] = {}
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ != "ConnectivityNode":
            continue
        cn_id = getattr(obj, "mRID", obj_id)
        name  = getattr(obj, "name", cn_id)
        vn_kv = cn_voltage.get(cn_id) or cn_voltage.get(cn_id.lstrip("_"), 1.0)
        bus_idx = pp.create_bus(net, vn_kv=vn_kv, name=name)
        cn_to_bus[cn_id] = bus_idx
        cn_to_bus[cn_id.lstrip("_")] = bus_idx   # also without underscore prefix

    logger.info(f"Created {len(net.bus)} buses")

    # Shorthand: resolve bus indices for a piece of conducting equipment
    def ce_buses(ce_id: str) -> List[int]:
        return _ce_bus_indices(ce_id, ce_to_terms, cn_to_bus)

    # ── Lines ─────────────────────────────────────────────────────────────────
    for rec in extract_line_data(cgmes_objects):
        buses = ce_buses(rec["id"])
        if len(buses) < 2:
            logger.warning(f"Line '{rec['name']}': cannot resolve bus indices — skipping")
            continue

        if "Z_matrix" in rec:
            p = z_matrix_to_sequence_params(rec["Z_matrix"], rec["Y_matrix"], freq_hz)
        else:
            # Sensible defaults when no phase-impedance data is available
            p = {"r": 0.1, "x": 0.3, "c": 0.0, "g": 0.0,
                 "r0": 0.3, "x0": 0.9, "c0": 0.0, "g0": 0.0}
            logger.debug(f"Line '{rec['name']}': no phase-impedance data, using defaults")

        pp.create_line_from_parameters(
            net,
            from_bus=buses[0], to_bus=buses[1],
            length_km=rec["length"],
            r_ohm_per_km=max(p["r"],  1e-6),
            x_ohm_per_km=max(p["x"],  1e-6),
            c_nf_per_km=p["c"],
            g_us_per_km=p["g"],
            max_i_ka=1.0,
            r0_ohm_per_km=max(p["r0"], 1e-6),
            x0_ohm_per_km=max(p["x0"], 1e-6),
            c0_nf_per_km=p["c0"],
            g0_us_per_km=p["g0"],
            name=rec["name"],
        )

    logger.info(f"Created {len(net.line)} lines")

    # ── Transformers ──────────────────────────────────────────────────────────
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ != "PowerTransformer":
            continue
        pt_id = getattr(obj, "mRID", obj_id)
        name  = getattr(obj, "name", pt_id)
        ends  = trafo_ends.get(pt_id.lstrip("_"), [])

        if len(ends) < 2:
            logger.warning(f"Transformer '{name}': fewer than 2 ends — skipping")
            continue
        buses = ce_buses(pt_id)
        if len(buses) < 2:
            logger.warning(f"Transformer '{name}': cannot resolve bus indices — skipping")
            continue

        hv_bus, lv_bus = buses[0], buses[1]
        vn_hv  = float(getattr(ends[0], "ratedU", 20.0) or 20.0)
        vn_lv  = float(getattr(ends[1], "ratedU",  0.4) or  0.4)
        # cimpy returns ratedS in MVA (the CGMES profile normalises to MVA,
        # not SI volt-amperes), so use the value directly.
        sn_raw = float(getattr(ends[0], "ratedS", 0.0) or 0.0)
        sn_mva = sn_raw if sn_raw > 0 else 1.0

        r_hv = float(getattr(ends[0], "r", 0.0) or 0.0)
        x_hv = float(getattr(ends[0], "x", 0.0) or 0.0)

        # Convert absolute Ω → % using winding base impedance
        z_base      = vn_hv ** 2 / sn_mva if sn_mva > 0 else 1.0  # Ω
        vk_percent  = abs(complex(r_hv, x_hv)) / z_base * 100.0
        vkr_percent = r_hv / z_base * 100.0

        # Guard against un-physical values (CGMES unit inconsistencies)
        if vk_percent < 0.5:
            logger.warning(
                f"Transformer '{name}': computed vk={vk_percent:.3f}% is unrealistically small "
                f"(likely CGMES unit issue); using 4 %"
            )
            vk_percent, vkr_percent = 4.0, 1.0

        # Vector group from winding connection types
        ck1 = getattr(ends[0], "connectionKind", None)
        ck2 = getattr(ends[1], "connectionKind", None)
        hv_conn = _map_winding_conn(str(ck1) if ck1 else None)
        lv_conn = _map_winding_conn(str(ck2) if ck2 else None)
        entry   = _VECTOR_GROUP_TABLE.get((hv_conn, lv_conn)) if hv_conn and lv_conn else None
        vector_group = entry[0] if entry else "YNyn"
        shift_degree = float(entry[1]) * 30.0 if entry else 0.0

        pp.create_transformer_from_parameters(
            net,
            hv_bus=hv_bus, lv_bus=lv_bus,
            sn_mva=sn_mva, vn_hv_kv=vn_hv, vn_lv_kv=vn_lv,
            vkr_percent=vkr_percent, vk_percent=vk_percent,
            pfe_kw=0, i0_percent=0,
            vk0_percent=vk_percent, vkr0_percent=vkr_percent,
            mag0_percent=100, mag0_rx=0, si0_hv_partial=0.9,
            vector_group=vector_group, shift_degree=shift_degree,
            name=name,
        )

    logger.info(f"Created {len(net.trafo)} transformers")

    # ── Asymmetric loads ──────────────────────────────────────────────────────
    for rec in extract_load_data(cgmes_objects):
        buses = ce_buses(rec["id"])
        if not buses:
            logger.debug(f"Load '{rec['name']}': cannot resolve bus — skipping")
            continue

        pa = pb = pc = qa = qb = qc = 0.0
        for ph, val in rec.get("phase_p", {}).items():
            letter = _normalize_phase_key(ph)
            if   letter == "A": pa = float(val)
            elif letter == "B": pb = float(val)
            elif letter == "C": pc = float(val)
        for ph, val in rec.get("phase_q", {}).items():
            letter = _normalize_phase_key(ph)
            if   letter == "A": qa = float(val)
            elif letter == "B": qb = float(val)
            elif letter == "C": qc = float(val)

        pp.create_asymmetric_load(
            net, bus=buses[0],
            p_a_mw=pa, p_b_mw=pb, p_c_mw=pc,
            q_a_mvar=qa, q_b_mvar=qb, q_c_mvar=qc,
            name=rec["name"],
        )

    logger.info(f"Created {len(net.asymmetric_load)} asymmetric loads")

    # ── External grid (slack) ─────────────────────────────────────────────────
    # Prefer EquivalentInjection bus; fall back to highest-voltage bus.
    slack_bus = None
    for obj_id, obj in cgmes_objects.items():
        if type(obj).__name__ == "EquivalentInjection":
            ei_buses = ce_buses(getattr(obj, "mRID", obj_id))
            if ei_buses:
                slack_bus = ei_buses[0]
                break

    if slack_bus is None:
        slack_bus = int(net.bus["vn_kv"].idxmax())
        logger.warning(f"No EquivalentInjection found; using highest-voltage bus {slack_bus} as slack")

    pp.create_ext_grid(net, bus=slack_bus, s_sc_max_mva=10000, rx_max=0.1, r0x0_max=0.1, x0x_max=1.0)
    logger.info(f"Created ext_grid at bus {slack_bus}")

    logger.info(
        f"Network built: {len(net.bus)} buses, {len(net.line)} lines, "
        f"{len(net.trafo)} transformers, {len(net.asymmetric_load)} asymmetric loads"
    )
    return net


# ── Section 4: Public API ─────────────────────────────────────────────────────

def CGMES_to_pandapower(
    EQ: Union[str, Path],
    TP: Union[str, Path],
    output: Optional[Union[str, Path]] = None,
    rdfs_path: Optional[Union[str, Path]] = None,
    run_power_flow: bool = True,
    freq_hz: float = 50.0,
) -> Any:
    """
    Convert CGMES XML files to a pandapower network.

    Parameters
    ----------
    EQ : str or Path
        Equipment (EQ) profile XML.  CDPSM extension classes should be included.
    TP : str or Path
        Topology (TP) profile XML.
    output : str or Path or None
        If given, saves the network via ``pp.to_json()``.
    rdfs_path : str or Path or None
        RDFS file for CDPSM class generation (optional).
    run_power_flow : bool
        Run ``pp.runpp_3ph`` after building the network (default True).
    freq_hz : float
        System frequency in Hz (default 50).

    Returns
    -------
    pandapowerNet
    """
    import pandapower as pp

    eq_path = Path(EQ)
    tp_path = Path(TP)
    for label, p in [("EQ", eq_path), ("TP", tp_path)]:
        if not p.exists():
            raise FileNotFoundError(f"CGMES {label} file not found: {p}")

    logger.info(f"Converting [{eq_path.name}, {tp_path.name}]")

    cgmes_result  = parse_cgmes_files(EQ=eq_path, TP=tp_path, rdfs_path=rdfs_path)
    cgmes_objects = cgmes_result["topology"]

    net = build_pp_from_cgmes(cgmes_objects, freq_hz)

    if run_power_flow:
        logger.info("Running asymmetric 3-phase power flow (runpp_3ph)...")
        try:
            pp.runpp_3ph(net, init="flat")
            logger.info(f"Power flow {'converged' if net.converged else 'did not converge'}")
        except Exception as e:
            logger.warning(f"Power flow failed: {e}")

    if output:
        out_path = Path(output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pp.to_json(net, str(out_path))
        logger.info(f"Saved pandapower network to {out_path}")

    logger.info("Conversion complete!")
    return net


def main():
    """Command-line interface."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Convert CGMES XML files to pandapower JSON format.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python convert.py --EQ EQ.xml --TP TP.xml output.json\n"
            "  python convert.py --EQ EQ.xml --TP TP.xml --run-pf output.json\n"
        ),
    )
    parser.add_argument("--EQ",     required=True, metavar="FILE", help="Equipment (EQ) profile XML")
    parser.add_argument("--TP",     required=True, metavar="FILE", help="Topology (TP) profile XML")
    parser.add_argument("--run-pf", action="store_true", help="Run asymmetric 3-phase power flow")
    parser.add_argument("--rdfs",   default=None, metavar="FILE",
                        help="RDFS file for CDPSM class generation (optional)")
    parser.add_argument("--freq",   type=float, default=50.0, metavar="HZ",
                        help="System frequency in Hz (default: 50)")
    parser.add_argument("output", metavar="OUTPUT.json", help="Output pandapower JSON file")
    args = parser.parse_args()

    try:
        net = CGMES_to_pandapower(
            EQ=args.EQ,
            TP=args.TP,
            output=args.output,
            rdfs_path=args.rdfs,
            run_power_flow=args.run_pf,
            freq_hz=args.freq,
        )
        print(f"\n[OK] Converted -> {args.output}")
        print(
            f"     Buses: {len(net.bus)}, Lines: {len(net.line)}, "
            f"Asymmetric loads: {len(net.asymmetric_load)}, "
            f"Transformers: {len(net.trafo)}"
        )
        if args.run_pf:
            print(f"     Power flow: {'converged' if net.converged else 'did not converge'}")
    except Exception as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
