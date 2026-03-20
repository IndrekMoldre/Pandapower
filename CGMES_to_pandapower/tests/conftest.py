"""Shared pytest fixtures for CGMES_to_pandapower tests."""
import pytest
from pathlib import Path

# Test data: try a local test_data/ first, then fall back to the sibling
# CGMES_to_VeraGrid project which has the IEEE 13-bus reference data.
_local    = Path(__file__).parent.parent / "test_data"
_sibling  = Path(__file__).parent.parent.parent / "CGMES_to_VeraGrid" / "test_data"
TEST_DATA = _local if _local.exists() else _sibling


@pytest.fixture(scope="session")
def eq_file():
    """Standard CGMES 2.4.15 EQ file (combined: equipment + phase extension classes)."""
    return TEST_DATA / "EQ_combined.xml"


@pytest.fixture(scope="session")
def tp_file():
    return TEST_DATA / "TP.xml"


@pytest.fixture(scope="session")
def eq_30_file():
    """CGMES 3.0 EQ file (combined: equipment + phase extension classes)."""
    return TEST_DATA / "EQ_combined_30.xml"


@pytest.fixture(scope="session")
def tp_30_file():
    return TEST_DATA / "TP_30.xml"


@pytest.fixture(scope="session")
def topology(eq_file, tp_file):
    """Parsed topology from the standard 2.4.15 test files (parsed once per session)."""
    from cgmes import parse_cgmes_files
    result = parse_cgmes_files(eq_file, tp_file)
    return result["topology"]


@pytest.fixture(scope="session")
def topology_30(eq_30_file, tp_30_file):
    """Parsed topology from CGMES 3.0 test files (parsed once per session)."""
    from cgmes import parse_cgmes_files
    result = parse_cgmes_files(eq_30_file, tp_30_file)
    return result["topology"]


# ── pandapower availability ────────────────────────────────────────────────────

def _pandapower_available() -> bool:
    try:
        import pandapower  # noqa: F401
        from pandapower.converter.cim.cim2pp.from_cim import from_cim  # noqa: F401
        return True
    except ImportError:
        return False


requires_pandapower = pytest.mark.skipif(
    not _pandapower_available(),
    reason="pandapower (with CIM converter) not installed",
)
