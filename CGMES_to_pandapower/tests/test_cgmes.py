"""
Tests for the cgmes package (parse_cgmes_files).

These tests require only cimpy — no pandapower dependency.
"""
import pytest
from pathlib import Path


# ── Return structure ──────────────────────────────────────────────────────────

def test_result_has_topology_key(eq_file, tp_file):
    from cgmes import parse_cgmes_files
    result = parse_cgmes_files(eq_file, tp_file)
    assert "topology" in result


def test_result_has_meta_key(eq_file, tp_file):
    """cimpy uses 'meta_info' (not 'meta_information') as the metadata key."""
    from cgmes import parse_cgmes_files
    result = parse_cgmes_files(eq_file, tp_file)
    assert "meta_info" in result  # cimpy key (not 'meta_information')


def test_topology_is_dict(eq_file, tp_file):
    from cgmes import parse_cgmes_files
    result = parse_cgmes_files(eq_file, tp_file)
    assert isinstance(result["topology"], dict)


def test_topology_is_nonempty(eq_file, tp_file):
    from cgmes import parse_cgmes_files
    result = parse_cgmes_files(eq_file, tp_file)
    assert len(result["topology"]) > 0


# ── Object counts ─────────────────────────────────────────────────────────────

def _count(topology, class_name: str) -> int:
    return sum(1 for obj in topology.values() if type(obj).__name__ == class_name)


def test_line_count(topology):
    assert _count(topology, "ACLineSegment") == 10


def test_load_count(topology):
    assert _count(topology, "EnergyConsumer") == 10


def test_transformer_count(topology):
    assert _count(topology, "PowerTransformer") == 1


def test_substation_count(topology):
    assert _count(topology, "Substation") == 1


# ── Phase extension classes present when EQ_ext provided ─────────────────────

def test_aclinesegmentphase_present(topology):
    assert _count(topology, "ACLineSegmentPhase") == 23


def test_perlengthphaseimpedance_present(topology):
    assert _count(topology, "PerLengthPhaseImpedance") == 10


def test_phaseimpedancedata_present(topology):
    assert _count(topology, "PhaseImpedanceData") == 59


# ── Extension attributes patched onto existing cimpy classes ─────────────────

def test_phase_connection_attribute_patched():
    """phaseConnection must exist on EnergyConsumer class after injection."""
    from cgmes import inject_cdpsm_classes
    import cimpy.cgmes_v2_4_15 as cgmes
    inject_cdpsm_classes()
    assert hasattr(cgmes.EnergyConsumer, "phaseConnection")


def test_per_length_impedance_attribute_patched():
    """PerLengthImpedance must exist on ACLineSegment class after injection."""
    from cgmes import inject_cdpsm_classes
    import cimpy.cgmes_v2_4_15 as cgmes
    inject_cdpsm_classes()
    assert hasattr(cgmes.ACLineSegment, "PerLengthImpedance")


def test_phase_connection_parsed_on_loads(topology):
    """At least one EnergyConsumer should have phaseConnection set from test data."""
    loads = [obj for obj in topology.values() if type(obj).__name__ == "EnergyConsumer"]
    with_conn = [obj for obj in loads if getattr(obj, "phaseConnection", None) is not None]
    assert len(with_conn) > 0


# ── CGMES 3.0 namespace normalisation ────────────────────────────────────────

def test_cgmes30_parses_same_line_count(topology, topology_30):
    assert _count(topology_30, "ACLineSegment") == _count(topology, "ACLineSegment")


def test_cgmes30_parses_same_load_count(topology, topology_30):
    assert _count(topology_30, "EnergyConsumer") == _count(topology, "EnergyConsumer")


def test_cgmes30_extension_classes_present(topology_30):
    assert _count(topology_30, "ACLineSegmentPhase") == 23
    assert _count(topology_30, "PerLengthPhaseImpedance") == 10


# ── rdfs_path= auto-generation path ──────────────────────────────────────────

def test_rdfs_path_extension_classes_present(eq_file, tp_file):
    """Passing rdfs_path= uses cimgen-generated classes and still parses all extension objects."""
    from cgmes import parse_cgmes_files
    rdfs = Path(__file__).parent.parent / "cgmes" / "EquipmentPhaseExtensionRDFS" / "EquipmentPhaseExtensionRDFS.rdf"
    result = parse_cgmes_files(eq_file, tp_file, rdfs_path=rdfs)
    topology = result["topology"]
    assert _count(topology, "ACLineSegmentPhase") == 23
    assert _count(topology, "PerLengthPhaseImpedance") == 10
    assert _count(topology, "PhaseImpedanceData") == 59


def test_rdfs_path_attributes_patched(eq_file, tp_file):
    """Attributes from the RDFS are patched onto existing cimpy classes when using rdfs_path=."""
    from cgmes import parse_cgmes_files
    import cimpy.cgmes_v2_4_15 as cgmes
    rdfs = Path(__file__).parent.parent / "cgmes" / "EquipmentPhaseExtensionRDFS" / "EquipmentPhaseExtensionRDFS.rdf"
    parse_cgmes_files(eq_file, tp_file, rdfs_path=rdfs)
    assert hasattr(cgmes.EnergyConsumer, "phaseConnection")
    assert hasattr(cgmes.ACLineSegment, "PerLengthImpedance")


# ── Error handling ────────────────────────────────────────────────────────────

def test_missing_eq_raises(tp_file):
    from cgmes import parse_cgmes_files
    with pytest.raises(FileNotFoundError, match="EQ"):
        parse_cgmes_files("nonexistent_EQ.xml", tp_file)


def test_missing_tp_raises(eq_file):
    from cgmes import parse_cgmes_files
    with pytest.raises(FileNotFoundError, match="TP"):
        parse_cgmes_files(eq_file, "nonexistent_TP.xml")


def test_missing_rdfs_raises(eq_file, tp_file):
    from cgmes import parse_cgmes_files
    with pytest.raises(FileNotFoundError, match="RDFS"):
        parse_cgmes_files(eq_file, tp_file, rdfs_path="nonexistent.rdf")
