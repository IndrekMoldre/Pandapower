"""
cgmes/
======
Pure CGMES parsing package — no VeraGrid or other grid-software dependency.

Parses CGMES XML files using cimpy (with optional cimgen-generated CDPSM
extension classes) and returns the same object structure cimpy does, with
three extra capabilities:

- **CGMES 3.0 support** — files using the CIM100 namespace are normalised to CIM16 automatically.
- **Phase extension classes** — ``ACLineSegmentPhase``, ``PerLengthPhaseImpedance``,
  ``PhaseImpedanceData``, ``EnergyConsumerPhase`` are injected into cimpy at runtime.
- **Namespace normalisation** — CIM100 (CGMES 3.0) is transparently re-mapped to
  CIM16 (2.4.15) so cimpy can parse both versions.

Public API
----------
    from cgmes import parse_cgmes_files

    result = parse_cgmes_files('EQ.xml', 'TP.xml')

    # result is identical in structure to cimpy.cim_import():
    topology = result['topology']   # {mRID: CIM_object}
    meta     = result['meta_info']  # profile metadata

    # Walk the topology for any object type:
    for mrid, obj in result['topology'].items():
        if type(obj).__name__ == 'ACLineSegment':
            print(obj.name, obj.length)
        elif type(obj).__name__ == 'EnergyConsumer':
            print(obj.name, obj.p, obj.phaseConnection)

To plug into a different grid software, call ``parse_cgmes_files()`` and walk
the returned topology dict directly — no further imports from this package needed.
"""

import sys
import logging
import tempfile
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional, Union

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())


# ── CDPSM class injection ─────────────────────────────────────────────────────

# Guard against re-injecting in the same process (e.g. in tests).
_cdpsm_injected: Optional[bool] = None  # None = not yet, True/False = use_generated value


def inject_cdpsm_classes(use_generated: bool = False, rdfs_path: Optional[Path] = None):
    """
    Register CDPSM extension classes with cimpy.

    Extends cimpy.cgmes_v2_4_15.__path__ so that importlib finds our extension
    classes (ACLineSegmentPhase, PerLengthPhaseImpedance, PhaseImpedanceData,
    EnergyConsumerPhase) as if they were part of the cimpy package.

    Parameters
    ----------
    use_generated : bool
        False (default) — use hand-written classes from cdpsm_classes/
        True            — use cimgen-generated classes from cdpsm_classes_generated/
                          (run generate_cdpsm_classes.py first to produce them)
    rdfs_path : Path or None
        Path to the RDFS file or directory to use for attribute patching.
        None → falls back to the default EquipmentPhaseExtensionRDFS/ directory.
    """
    global _cdpsm_injected
    if _cdpsm_injected == use_generated:
        return  # already registered with the same class source — skip

    this_dir = Path(__file__).parent

    if use_generated:
        ext_dir = this_dir / "cdpsm_classes_generated"
        logger.info("Using cimgen-generated CDPSM classes (cdpsm_classes_generated/)")
    else:
        ext_dir = this_dir / "cdpsm_classes"

    import cimpy.cgmes_v2_4_15 as cgmes_module

    # Prepend our extension directory to cimpy's package path.
    # importlib checks __path__ entries in order, so our classes take precedence
    # for any name that exists in both directories.
    ext_str = str(ext_dir.resolve())
    if ext_str not in cgmes_module.__path__:
        cgmes_module.__path__ = [ext_str] + list(cgmes_module.__path__)

    # Patch existing cimpy classes to recognise CDPSM extension attributes.
    # cimpy's __init__.py eagerly imports all ~490 classes, so EnergyConsumer
    # and ACLineSegment are already in sys.modules before we extend __path__.
    # The __path__ extension therefore only helps for NEW classes (ACLineSegmentPhase
    # etc.) that cimpy doesn't know about yet.  For the two override classes we
    # must patch the already-cached class objects in-place.
    _patch_extension_attributes(rdfs_path=rdfs_path)

    _cdpsm_injected = use_generated
    logger.info("CDPSM classes registered with cimpy via __path__ extension")


def _patch_extension_attributes(rdfs_path: Optional[Path] = None):
    """
    Add CDPSM extension attributes to already-imported cimpy classes.

    cimpy imports all classes eagerly, so __path__ extension cannot replace
    them at runtime.  Instead we add the attributes directly to the class objects.
    Adding them as class attributes makes hasattr() return True on all instances,
    which is the gate cimpy's parser uses before calling setattr().

    The set of attributes to patch is derived entirely from the RDFS file —
    any rdf:Property whose rdfs:domain points to a class that exists in cimpy
    (but is not a new extension class defined in the RDFS) is patched here.
    No hardcoded attribute lists are needed.

    Parameters
    ----------
    rdfs_path : Path or None
        Path to the RDFS file or directory to read.  None → falls back to the
        default EquipmentPhaseExtensionRDFS/ subdirectory next to this file.
    """
    import xml.etree.ElementTree as ET
    import cimpy.cgmes_v2_4_15 as _cgmes

    _RDF_NS       = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    _RDFS_NS      = "http://www.w3.org/2000/01/rdf-schema#"
    _CIMS_NS      = "http://iec.ch/TC57/1999/rdf-schema-extensions-19990926#"
    _CONCRETE     = "http://iec.ch/TC57/NonStandard/UML#concrete"
    _ABSTRACT     = "http://langdale.com.au/2005/UML#abstract"
    _PROP_TYPE    = f"{_RDF_NS}Property"
    _CLS_TYPE     = f"{_RDFS_NS}Class"

    this_dir = Path(__file__).parent
    if rdfs_path is None:
        rdfs_dir = this_dir / "EquipmentPhaseExtensionRDFS"
    elif rdfs_path.is_file():
        rdfs_dir = rdfs_path.parent
    else:
        rdfs_dir = rdfs_path

    if not rdfs_dir.is_dir():
        logger.warning("RDFS directory not found (%s) — extension attributes will not be patched", rdfs_dir)
        return

    # Parse RDFS: collect extension class names and all property (domain, attr) pairs
    extension_classes: set = set()
    properties: list = []  # (domain_class_name, attr_name)

    for rdfs_file in sorted(rdfs_dir.glob("*.rdf")):
        try:
            root = ET.parse(rdfs_file).getroot()
        except ET.ParseError:
            continue

        for desc in root.findall(f"{{{_RDF_NS}}}Description"):
            type_el  = desc.find(f"{{{_RDF_NS}}}type")
            if type_el is None:
                continue
            rdf_type = type_el.get(f"{{{_RDF_NS}}}resource", "")
            about    = desc.get(f"{{{_RDF_NS}}}about", "")

            if rdf_type == _CLS_TYPE and about.startswith("#"):
                cls_name = about[1:]
                for stereo in desc.findall(f"{{{_CIMS_NS}}}stereotype"):
                    val = stereo.get(f"{{{_RDF_NS}}}resource") or (stereo.text or "").strip()
                    if val in (_CONCRETE, _ABSTRACT):
                        extension_classes.add(cls_name)

            elif rdf_type == _PROP_TYPE and about.startswith("#") and "." in about:
                attr_name  = about.lstrip("#").split(".")[-1]
                domain_el  = desc.find(f"{{{_RDFS_NS}}}domain")
                if domain_el is not None:
                    domain_ref = domain_el.get(f"{{{_RDF_NS}}}resource", "")
                    if domain_ref.startswith("#"):
                        properties.append((domain_ref[1:], attr_name))

    # Get the EQ profile value (same for all cimpy classes in cgmes_v2_4_15)
    try:
        from cimpy.cgmes_v2_4_15.EnergyConsumer import EnergyConsumer as _EC
        eq_profile = [_EC.cgmesProfile.EQ.value]
    except Exception:
        eq_profile = [0]

    # Patch any property whose domain is NOT a new extension class but IS in cimpy
    for class_name, attr_name in properties:
        if class_name in extension_classes:
            continue
        cls = getattr(_cgmes, class_name, None)
        if cls is None:
            continue
        if not hasattr(cls, attr_name):
            setattr(cls, attr_name, None)
        if hasattr(cls, 'possibleProfileList') and attr_name not in cls.possibleProfileList:
            cls.possibleProfileList[attr_name] = eq_profile


def _ensure_extension_classes(rdfs_path: Optional[Path] = None) -> None:
    """
    Ensure cdpsm_classes_generated/ is up-to-date relative to the RDFS source.

    Regenerates the Python classes by running generate_cdpsm_classes if the
    package is missing or older than the given RDFS file(s).

    Parameters
    ----------
    rdfs_path : Path or None
        Path to an RDFS .rdf file or a directory containing .rdf files to watch.
        None → uses the default EquipmentPhaseExtensionRDFS/ directory.
    """
    this_dir = Path(__file__).parent
    marker = this_dir / "cdpsm_classes_generated" / "__init__.py"

    if rdfs_path is None:
        watch_dir = this_dir / "EquipmentPhaseExtensionRDFS"
        rdfs_files = list(watch_dir.glob("*.rdf")) if watch_dir.exists() else []
    elif rdfs_path.is_dir():
        rdfs_files = list(rdfs_path.glob("*.rdf"))
    else:
        rdfs_files = [rdfs_path] if rdfs_path.exists() else []

    generator_script = this_dir / "generate_cdpsm_classes.py"
    watch_files = rdfs_files + ([generator_script] if generator_script.exists() else [])

    needs_regen = not marker.exists()
    if not needs_regen and watch_files:
        marker_mtime = marker.stat().st_mtime
        needs_regen = any(f.stat().st_mtime > marker_mtime for f in watch_files)

    if not needs_regen:
        return

    logger.info("Regenerating CDPSM extension classes from RDFS (changed or missing)...")
    if str(this_dir) not in sys.path:
        sys.path.insert(0, str(this_dir))

    import importlib
    import generate_cdpsm_classes as gcg
    importlib.reload(gcg)   # pick up any edits since last import

    gcg.run_cimgen()
    gcg.postprocess()
    gcg.verify()
    logger.info("CDPSM extension classes regenerated.")


# ── Namespace normalisation ───────────────────────────────────────────────────

_CGMES30_NS    = "http://iec.ch/TC57/CIM100#"
_CGMES2415_NS  = "http://iec.ch/TC57/2013/CIM-schema-cim16#"
_CGMES30_EU_NS = "http://iec.ch/TC57/CIM100-European#"


def _normalize_cgmes30_files(xml_files: List[Path]) -> tuple:
    """
    If any input file uses the CGMES 3.0 namespace (CIM100#), write namespace-normalised
    copies to a temp directory so cimpy (which only knows cgmes_v2_4_15) can parse them.

    CGMES 3.0 uses the same class and attribute names as 2.4.15 for all equipment we use;
    only the namespace URI changed.  A simple string substitution is sufficient.

    Returns (normalised_paths, tmpdir_or_None).  The caller must delete tmpdir when done.
    """
    needs_norm = False
    for f in xml_files:
        try:
            head = f.read_bytes()[:2000].decode("utf-8", errors="ignore")
        except Exception:
            continue
        if _CGMES30_NS in head:
            needs_norm = True
            break

    if not needs_norm:
        return list(xml_files), None

    tmpdir = Path(tempfile.mkdtemp(prefix="cgmes30_norm_"))
    normalised = []
    for f in xml_files:
        text = f.read_text(encoding="utf-8")
        text = text.replace(_CGMES30_NS, _CGMES2415_NS)
        # European extension namespace — drop the EU-specific prefix so cimpy ignores it cleanly
        text = text.replace(_CGMES30_EU_NS, _CGMES2415_NS)
        out = tmpdir / f.name
        out.write_text(text, encoding="utf-8")
        normalised.append(out)
        if _CGMES30_NS in f.read_bytes()[:500].decode("utf-8", errors="ignore"):
            logger.info("Normalised CGMES 3.0 → 2.4.15 namespace: %s", f.name)

    return normalised, tmpdir


def parse_cgmes(xml_files: List[Path], use_generated: bool = False, rdfs_path: Optional[Path] = None) -> Dict[str, Any]:
    """Parse CGMES files using cimpy with injected CDPSM classes.

    Accepts CGMES 2.4.15 *or* CGMES 3.0 files.  3.0 files are normalised to the 2.4.15
    namespace in a temporary copy before being handed to cimpy, which only ships 2.4.15
    classes.  This works because the class/attribute names we use are identical in both
    versions; only the namespace URI changed.
    """
    inject_cdpsm_classes(use_generated=use_generated, rdfs_path=rdfs_path)

    import cimpy

    normalised_files, tmpdir = _normalize_cgmes30_files(xml_files)
    try:
        xml_paths = [str(f) for f in normalised_files]
        result = cimpy.cim_import(xml_paths, 'cgmes_v2_4_15')
    finally:
        if tmpdir is not None:
            shutil.rmtree(tmpdir, ignore_errors=True)

    if not result or 'topology' not in result:
        raise ValueError("Failed to parse CGMES: no topology data")

    return result


# ── Public high-level API ─────────────────────────────────────────────────────

def parse_cgmes_files(
    EQ:        Union[str, Path],
    TP:        Union[str, Path],
    rdfs_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Parse CGMES XML files and return a cimpy-compatible result dict.

    This is the only entry point for the cgmes package.  The return value
    is identical in structure to what ``cimpy.cim_import()`` returns directly,
    with all rdf:resource cross-references already resolved into live Python
    object references.

    The EQ file should be a single self-contained file — extension classes
    (ACLineSegmentPhase, PerLengthPhaseImpedance, …) should be included in
    EQ alongside the standard equipment, all using the ``cim:`` namespace prefix.

    Parameters
    ----------
    EQ : str or Path
        Equipment (EQ) profile XML file (may include CIM extension classes).
    TP : str or Path
        Topology (TP) profile XML file.
    rdfs_path : str or Path or None
        Path to the extension RDFS file or directory.  When provided, cimgen-generated
        classes are used and regenerated if the RDFS is newer than the last build.

    Returns
    -------
    Dict[str, Any]
        Same structure as ``cimpy.cim_import()``:

        - ``result['topology']`` — ``{mRID: CIM_object}`` for every object parsed.
        - ``result['meta_info']`` — profile metadata from the XML headers.

        Walk the topology directly::

            result = parse_cgmes_files('EQ.xml', 'TP.xml')
            for mrid, obj in result['topology'].items():
                if type(obj).__name__ == 'ACLineSegment':
                    print(obj.name, obj.length)
                elif type(obj).__name__ == 'Substation':
                    print(obj.name)
    """
    eq_path = Path(EQ)
    tp_path = Path(TP)

    for label, p in [('EQ', eq_path), ('TP', tp_path)]:
        if not p.exists():
            raise FileNotFoundError(f"CGMES {label} file not found: {p}")

    use_generated = rdfs_path is not None
    rdfs_p: Optional[Path] = None
    if use_generated:
        rdfs_p = Path(rdfs_path)
        if not rdfs_p.exists():
            raise FileNotFoundError(f"RDFS path not found: {rdfs_p}")
        _ensure_extension_classes(rdfs_p)

    xml_paths = [eq_path, tp_path]
    file_names = ', '.join(p.name for p in xml_paths)
    logger.info(f"Parsing CGMES files: [{file_names}]")

    cgmes_result = parse_cgmes(xml_paths, use_generated=use_generated, rdfs_path=rdfs_p)
    logger.info(f"Parsed {len(cgmes_result['topology'])} CIM objects")
    return cgmes_result
