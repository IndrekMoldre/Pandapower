"""
Tests for the pandapower backend (CGMES_to_pandapower).

These tests require pandapower to be installed.
They are automatically skipped if pandapower is not available.
"""
import pytest


def _pandapower_available() -> bool:
    try:
        import pandapower  # noqa: F401
        return True
    except ImportError:
        return False


requires_pandapower = pytest.mark.skipif(
    not _pandapower_available(),
    reason="pandapower not installed",
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def net(eq_file, tp_file):
    """pandapower network from the conversion, parsed once per session."""
    from convert import CGMES_to_pandapower
    return CGMES_to_pandapower(EQ=eq_file, TP=tp_file, run_power_flow=False)


# ── Basic result structure ─────────────────────────────────────────────────────

@requires_pandapower
def test_net_is_not_none(net):
    assert net is not None


# ── Network element counts ─────────────────────────────────────────────────────

@requires_pandapower
def test_net_has_buses(net):
    assert len(net.bus) > 0


@requires_pandapower
def test_net_has_lines(net):
    assert len(net.line) == 10


@requires_pandapower
def test_net_has_asymmetric_loads(net):
    """All 10 EnergyConsumers should be converted to asymmetric loads."""
    assert len(net.asymmetric_load) == 10


@requires_pandapower
def test_symmetric_loads_removed(net):
    """net.load should be empty — all loads are created as asymmetric."""
    assert net.load.empty


@requires_pandapower
def test_transformer_vector_group(net):
    """The transformer should have a recognised vector group."""
    assert not net.trafo.empty
    vg = net.trafo["vector_group"].iloc[0]
    assert vg in ("YNyn", "Dyn", "Yzn", "YNy", "Yd", "Yyn")


# ── Line impedance values sanity check ────────────────────────────────────────

@requires_pandapower
def test_line_r_is_positive(net):
    assert (net.line["r_ohm_per_km"] >= 0).all()


@requires_pandapower
def test_line_x_is_positive(net):
    assert (net.line["x_ohm_per_km"] >= 0).all()


@requires_pandapower
def test_zero_sequence_params_present(net):
    """r0/x0 columns should be populated after CDPSM updates."""
    assert "r0_ohm_per_km" in net.line.columns
    assert "x0_ohm_per_km" in net.line.columns
    assert net.line["r0_ohm_per_km"].notna().any()


# ── Power flow ─────────────────────────────────────────────────────────────────

@requires_pandapower
def test_power_flow_converges(eq_file, tp_file):
    import pandapower as pp
    from convert import CGMES_to_pandapower
    net = CGMES_to_pandapower(EQ=eq_file, TP=tp_file, run_power_flow=False)
    pp.runpp_3ph(net, init="flat")
    assert net.converged is True


# ── Populated loads + power flow ───────────────────────────────────────────────

# Per-phase P [MW] and Q [Mvar] keyed by load name, based on the IEEE 13-bus
# feeder scaled to the 20 kV network in the test data.
_LOAD_PROFILE = {
    # name          p_a    p_b    p_c    q_a    q_b    q_c
    "B634MMXU1": (0.053, 0.053, 0.053, 0.035, 0.035, 0.035),
    "B645MMXU1": (0.000, 0.057, 0.000, 0.000, 0.042, 0.000),
    "B646MMXU1": (0.000, 0.068, 0.000, 0.000, 0.044, 0.000),
    "B652MMXU1": (0.043, 0.000, 0.000, 0.029, 0.000, 0.000),
    "B611MMXU1": (0.000, 0.000, 0.057, 0.000, 0.000, 0.027),
    "B671MMXU4": (0.128, 0.128, 0.128, 0.073, 0.073, 0.073),
    "B671MMXU2": (0.000, 0.000, 0.000, 0.000, 0.000, 0.000),
    "B675MMXU1": (0.162, 0.162, 0.162, 0.063, 0.063, 0.063),
    "B692MMXU1": (0.000, 0.000, 0.057, 0.000, 0.000, 0.050),
    "B632MMXU3": (0.000, 0.000, 0.000, 0.000, 0.000, 0.000),
}


@requires_pandapower
def test_power_flow_with_populated_loads(eq_file, tp_file):
    """
    Convert CGMES → pandapower, assign realistic per-phase loads, run a
    3-phase unbalanced power flow, and verify that the solution is physically
    reasonable.
    """
    import pandapower as pp
    from convert import CGMES_to_pandapower

    net = CGMES_to_pandapower(EQ=eq_file, TP=tp_file, run_power_flow=False)

    # Populate per-phase loads from the profile table
    for idx, row in net.asymmetric_load.iterrows():
        profile = _LOAD_PROFILE.get(row["name"])
        if profile is None:
            continue
        pa, pb, pc, qa, qb, qc = profile
        net.asymmetric_load.at[idx, "p_a_mw"]   = pa
        net.asymmetric_load.at[idx, "p_b_mw"]   = pb
        net.asymmetric_load.at[idx, "p_c_mw"]   = pc
        net.asymmetric_load.at[idx, "q_a_mvar"] = qa
        net.asymmetric_load.at[idx, "q_b_mvar"] = qb
        net.asymmetric_load.at[idx, "q_c_mvar"] = qc

    pp.runpp_3ph(net, init="flat")

    assert net.converged, "Power flow did not converge with populated loads"

    # Total active power drawn from the slack should be positive
    eg      = net.res_ext_grid_3ph
    total_p = float(eg["p_a_mw"].sum() + eg["p_b_mw"].sum() + eg["p_c_mw"].sum())
    assert total_p > 0, f"Expected positive slack power, got {total_p}"

    # All bus voltages should be within ±15 % of nominal (0.85–1.15 pu)
    res = net.res_bus_3ph
    for col in ["vm_a_pu", "vm_b_pu", "vm_c_pu"]:
        valid = res[col].dropna()
        assert (valid >= 0.85).all(), f"Under-voltage on {col}: {valid.min():.4f} pu"
        assert (valid <= 1.15).all(), f"Over-voltage on {col}: {valid.max():.4f} pu"

    # At least one line must carry non-zero loading
    loading = net.res_line_3ph[["loading_a_percent", "loading_b_percent", "loading_c_percent"]]
    assert loading.max(axis=None).max() > 0, "All line loadings are zero"


# ── Error handling ─────────────────────────────────────────────────────────────

@requires_pandapower
def test_missing_eq_raises(tp_file):
    from convert import CGMES_to_pandapower
    with pytest.raises(FileNotFoundError, match="EQ"):
        CGMES_to_pandapower(EQ="nonexistent_EQ.xml", TP=tp_file)


@requires_pandapower
def test_missing_tp_raises(eq_file):
    from convert import CGMES_to_pandapower
    with pytest.raises(FileNotFoundError, match="TP"):
        CGMES_to_pandapower(EQ=eq_file, TP="nonexistent_TP.xml")
