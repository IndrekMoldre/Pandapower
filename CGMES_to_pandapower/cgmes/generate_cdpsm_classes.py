"""
generate_cdpsm_classes.py
=========================
Run cimgen on the EquipmentPhaseExtensionRDFS and post-process the output
into cdpsm_classes_generated/ so it is compatible with cimpy 1.x.

\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501
HOW TO ADD A NEW EXTENSION CLASS
\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501

Step 1 \u2014 Add the class to the RDFS file:
    EquipmentPhaseExtensionRDFS/EquipmentPhaseExtensionRDFS.rdf

    Concrete class (will be exported):
        <rdf:Description rdf:about="#MyNewClass">
          <rdfs:label xml:lang="en">MyNewClass</rdfs:label>
          <rdfs:subClassOf rdf:resource="#SomeParent"/>
          <rdfs:comment ...>Description here.</rdfs:comment>
          <cims:belongsToCategory rdf:resource="#Package_PhaseExtension"/>
          <cims:stereotype rdf:resource="http://iec.ch/TC57/NonStandard/UML#concrete"/>
          <rdf:type rdf:resource="http://www.w3.org/2000/01/rdf-schema#Class"/>
        </rdf:Description>

    Abstract intermediate class (kept but not exported):
        Same as above but use stereotype:
          <cims:stereotype rdf:resource="http://langdale.com.au/2005/UML#abstract"/>

    Attribute on an existing cimpy class (e.g. EnergyConsumer.newAttr):
        <rdf:Description rdf:about="#EnergyConsumer.newAttr">
          ...
          <rdfs:domain rdf:resource="#EnergyConsumer"/>
          <rdf:type rdf:resource="http://www.w3.org/1999/02/22-rdf-syntax-ns#Property"/>
        </rdf:Description>
        Then add a stub for EnergyConsumer (no stereotype) if one is not already
        present, so cimgen can resolve the domain reference.

    Add attributes/associations in the same file following the existing pattern.

Step 2 \u2014 Re-run this script:
    python cgmes/generate_cdpsm_classes.py

That's it. KEEP_CLASSES, KEEP_SUPPORT, and KEEP_OVERRIDES are all read
automatically from the RDFS stereotypes and property definitions.
Parent class imports are fixed up automatically \u2014 no manual mapping needed.
Runtime monkey patches are also driven entirely from the RDFS.
\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501

COMBINED RUN (recommended)
\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501
When STANDARD_SCHEMA_DIR (below) points to a valid CGMES 2.4.15 RDFS
directory, this script merges the standard and extension RDFS files and
runs cimgen once on the combined set.  This causes cimgen to emit
EnergyConsumer.py and ACLineSegment.py that include the extension
attributes (phaseConnection and PerLengthImpedance).

Note: cimpy eagerly imports all ~490 classes at package load time, so the
__path__ extension mechanism cannot replace already-cached class objects.
The runtime patches in cgmes/__init__.py (_patch_phase_connection_attribute) are
therefore always applied regardless of which run mode is used.  The
combined-run override files serve as accurate generated documentation of
the extended class definitions.

If STANDARD_SCHEMA_DIR does not exist the script falls back to an
extension-only run.

Usage:
    python cgmes/generate_cdpsm_classes.py

Output:
    cdpsm_classes_generated/   (ready to use with rdfs_path in CGMES_to_VeraGrid)
"""

import sys
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

THIS_DIR   = Path(__file__).parent
RDFS_DIR   = THIS_DIR / "EquipmentPhaseExtensionRDFS"
OUTPUT_DIR = THIS_DIR / "cdpsm_classes_generated"
VERSION    = "cgmes_v2_4_15"

# \u2500\u2500 STANDARD_SCHEMA_DIR \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
# Point this at the CGMES 2.4.15 RDFS directory to enable the combined run.
# When the directory exists, cimgen processes both the standard RDFS files and
# the extension RDFS together, generating EnergyConsumer.py and ACLineSegment.py
# with the extra extension attributes included.
#
# Set via environment variable:
#   Windows : set CGMES2415_RDFS_DIR=C:\path\to\CGMES2415_Components_2020\RDFS
#   Linux   : export CGMES2415_RDFS_DIR=/path/to/CGMES2415_Components_2020/RDFS
import os as _os
_cgmes_rdfs_env = _os.environ.get("CGMES2415_RDFS_DIR", "")
STANDARD_SCHEMA_DIR = Path(_cgmes_rdfs_env) if _cgmes_rdfs_env else Path("__unset__")
del _os, _cgmes_rdfs_env


# \u2500\u2500 Class and property discovery from RDFS \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

_RDF_NS  = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
_RDFS_NS = "http://www.w3.org/2000/01/rdf-schema#"
_CIMS_NS = "http://iec.ch/TC57/1999/rdf-schema-extensions-19990926#"

_CONCRETE_STEREOTYPE = "http://iec.ch/TC57/NonStandard/UML#concrete"
_ABSTRACT_STEREOTYPE = "http://langdale.com.au/2005/UML#abstract"


def _read_rdfs_classes():
    """
    Parse all .rdf files in RDFS_DIR and classify classes and properties.

    Returns
    -------
    keep_classes : set[str]
        Concrete classes (exported in __init__.py).
    keep_support : set[str]
        Abstract classes (kept in package but not exported).
    override_attrs : dict[str, list[str]]
        Attributes defined in the RDFS on classes that already exist in cimpy
        (i.e. not a new extension class).  Key = class name, value = list of
        attribute names.  Drives KEEP_OVERRIDES and the runtime monkey patches
        in cgmes/__init__.py.  No manual maintenance needed.
    """
    keep_classes = set()
    keep_support = set()
    properties   = []   # (domain_class_name, attr_name) for every rdf:Property

    _PROP_TYPE = f"{_RDF_NS}Property"
    _CLS_TYPE  = f"{_RDFS_NS}Class"

    for rdfs_file in sorted(RDFS_DIR.glob("*.rdf")):
        tree = ET.parse(rdfs_file)
        root = tree.getroot()

        for desc in root.findall(f"{{{_RDF_NS}}}Description"):
            type_el = desc.find(f"{{{_RDF_NS}}}type")
            if type_el is None:
                continue
            rdf_type = type_el.get(f"{{{_RDF_NS}}}resource", "")
            about    = desc.get(f"{{{_RDF_NS}}}about", "")

            if rdf_type == _CLS_TYPE:
                if not about.startswith("#"):
                    continue
                class_name = about[1:]
                for stereo in desc.findall(f"{{{_CIMS_NS}}}stereotype"):
                    val = stereo.get(f"{{{_RDF_NS}}}resource") or (stereo.text or "").strip()
                    if val == _CONCRETE_STEREOTYPE:
                        keep_classes.add(class_name)
                    elif val == _ABSTRACT_STEREOTYPE:
                        keep_support.add(class_name)

            elif rdf_type == _PROP_TYPE:
                if not about.startswith("#") or "." not in about:
                    continue
                attr_name  = about.lstrip("#").split(".")[-1]
                domain_el  = desc.find(f"{{{_RDFS_NS}}}domain")
                if domain_el is None:
                    continue
                domain_ref = domain_el.get(f"{{{_RDF_NS}}}resource", "")
                if domain_ref.startswith("#"):
                    properties.append((domain_ref[1:], attr_name))

    # Properties whose domain is NOT a new extension class may be attributes on
    # existing cimpy classes.  Filter to those that actually exist in cimpy.
    extension_classes = keep_classes | keep_support
    import cimpy.cgmes_v2_4_15 as _cgmes_mod
    override_attrs: dict = {}
    for class_name, attr_name in properties:
        if class_name not in extension_classes and hasattr(_cgmes_mod, class_name):
            override_attrs.setdefault(class_name, []).append(attr_name)

    return keep_classes, keep_support, override_attrs


# Derived at import time from the RDFS \u2014 no manual maintenance needed.
try:
    KEEP_CLASSES, KEEP_SUPPORT, _OVERRIDE_ATTRS = _read_rdfs_classes()
except Exception as _e:
    raise RuntimeError(
        f"Failed to read RDFS classes from {RDFS_DIR}: {_e}\n"
        "Check that EquipmentPhaseExtensionRDFS/*.rdf exists and is valid XML."
    ) from _e

# Classes from the *standard* CGMES 2.4.15 schema that gain extension
# attributes and are re-generated from the combined (standard + extension) RDFS.
# Auto-computed from rdf:Property definitions in the RDFS \u2014 no manual maintenance.
KEEP_OVERRIDES = set(_OVERRIDE_ATTRS.keys())


def run_cimgen():
    """Call cimgen on the RDFS directory (or combined dir) and write to OUTPUT_DIR.

    When STANDARD_SCHEMA_DIR exists (combined run):
      - Copies all standard CGMES 2.4.15 RDFS files and the extension RDFS
        into a temporary merge directory.
      - Runs cimgen on the merged directory so that EnergyConsumer.py and
        ACLineSegment.py are generated with the extra extension attributes.

    When STANDARD_SCHEMA_DIR does not exist (extension-only run):
      - Runs cimgen on RDFS_DIR only (original behaviour).

    Generates into a temporary directory first; replaces OUTPUT_DIR atomically
    only if cimgen succeeds.
    """
    from cimgen import cimgen as cg
    from cimgen.languages.python import lang_pack as python_lang

    combined = STANDARD_SCHEMA_DIR.is_dir()

    tmp_dir = OUTPUT_DIR.parent / (OUTPUT_DIR.name + "_tmp")
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True)

    try:
        if combined:
            merge_dir = Path(tempfile.mkdtemp(prefix="cgmes_combined_"))
            try:
                # Copy standard RDFS files first
                std_files = list(STANDARD_SCHEMA_DIR.glob("*.rdf"))
                for f in std_files:
                    shutil.copy2(f, merge_dir / f.name)

                # Copy extension RDFS; use "ext_" prefix if a standard file
                # has the same name (unlikely but safe).
                ext_files = list(RDFS_DIR.glob("*.rdf"))
                for f in ext_files:
                    dest = merge_dir / f.name
                    dest_name = f.name if not dest.exists() else ("ext_" + f.name)
                    shutil.copy2(f, merge_dir / dest_name)

                print(
                    f"Running combined cimgen "
                    f"({len(std_files)} standard + {len(ext_files)} extension files) ..."
                )
                print(f"  Classes to export  : {sorted(KEEP_CLASSES)}")
                print(f"  Classes to override: {sorted(KEEP_OVERRIDES)}")
                print(f"  Classes to keep    : {sorted(KEEP_SUPPORT)}")

                cg.cim_generate(
                    directory=merge_dir,
                    output_path=str(tmp_dir),
                    version=VERSION,
                    lang_pack=python_lang,
                )
            finally:
                shutil.rmtree(merge_dir, ignore_errors=True)

        else:
            print(f"STANDARD_SCHEMA_DIR not found at:\n  {STANDARD_SCHEMA_DIR}")
            print(f"Falling back to extension-only cimgen on {RDFS_DIR} ...")
            print(f"  Classes to export: {sorted(KEEP_CLASSES)}")
            print(f"  Classes to keep  : {sorted(KEEP_SUPPORT)}")

            cg.cim_generate(
                directory=RDFS_DIR,
                output_path=str(tmp_dir),
                version=VERSION,
                lang_pack=python_lang,
            )

    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    # Replace OUTPUT_DIR with the freshly generated tmp_dir.
    # Use shutil.move (not Path.rename) for Windows compatibility \u2014 rename()
    # can fail on Windows when OneDrive or AV holds a handle on the directory.
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    shutil.move(str(tmp_dir), str(OUTPUT_DIR))

    print(f"\ncimgen done.  Generated files in {OUTPUT_DIR.name}/:")
    for f in sorted(OUTPUT_DIR.glob("*.py")):
        print(f"  {f.name}")


def postprocess():
    """
    1. Delete pure stub/infrastructure files not needed in the final package.
    2. Fix imports: any 'from .X import X' where X.py was deleted is redirected
       to 'from cimpy.VERSION.X import X' automatically.
    3. Write __init__.py (exports all concrete extension classes only;
       KEEP_OVERRIDES are loaded automatically via __path__ extension).
    """
    combined = STANDARD_SCHEMA_DIR.is_dir()
    generated = list(OUTPUT_DIR.glob("*.py"))

    # \u2500\u2500 Step 1: remove stub / infrastructure files we don't want \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
    keep_names = KEEP_CLASSES | KEEP_SUPPORT | {"CGMESProfile", "__init__"}
    if combined:
        keep_names |= KEEP_OVERRIDES

    removed = []
    for f in generated:
        if f.stem not in keep_names:
            f.unlink()
            removed.append(f.name)
    if removed:
        print(f"\nRemoved {len(removed)} stub/infrastructure file(s):")
        for name in sorted(removed):
            print(f"  {name}")

    # \u2500\u2500 Step 2: fix imports \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
    # After stub cleanup, any 'from .X import X' where X.py no longer exists in
    # OUTPUT_DIR references a deleted standard cimpy class.  Detect this via the
    # filesystem and redirect to cimpy automatically \u2014 no manual mapping needed.
    import_pat = re.compile(r'^from \.(\w+) import (\w+)$', re.MULTILINE)

    def fix_import(m):
        module_local = m.group(1)
        class_name_  = m.group(2)
        if (OUTPUT_DIR / f"{module_local}.py").exists():
            return m.group(0)   # local file kept \u2014 leave relative import as-is
        return f"from cimpy.{VERSION}.{module_local} import {class_name_}"

    fix_targets = KEEP_CLASSES | KEEP_SUPPORT
    if combined:
        fix_targets |= KEEP_OVERRIDES

    fixed_files = []
    for cls_name in fix_targets:
        py_file = OUTPUT_DIR / f"{cls_name}.py"
        if not py_file.exists():
            print(f"WARNING: expected {py_file.name} not found \u2014 skipping")
            continue

        src = py_file.read_text(encoding="utf-8")
        new_src = import_pat.sub(fix_import, src)
        if new_src != src:
            py_file.write_text(new_src, encoding="utf-8")
            fixed_files.append(cls_name)

    if fixed_files:
        print(f"\nFixed imports in: {', '.join(sorted(fixed_files))}")

    # \u2500\u2500 Step 3: write __init__.py \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
    # Exports only KEEP_CLASSES (concrete extension classes).
    # KEEP_OVERRIDES are NOT exported here; they shadow cimpy's originals
    # automatically once the extension dir is prepended to cimpy.__path__.
    init_path = OUTPUT_DIR / "__init__.py"
    imports = "\n".join(
        f"from .{cls} import {cls}"
        for cls in sorted(KEEP_CLASSES)
    )
    init_path.write_text(
        f'"""Auto-generated CDPSM extension classes (cimgen + post-processing)."""\n\n{imports}\n',
        encoding="utf-8",
    )
    print(f"\nWrote {init_path.name}  (exports: {', '.join(sorted(KEEP_CLASSES))})")


def verify():
    """
    Import every exported class and run basic sanity checks.
    In combined mode, also verifies that KEEP_OVERRIDES classes have the
    expected extension attributes (derived automatically from the RDFS).
    """
    print("\nVerifying generated classes ...")
    combined = STANDARD_SCHEMA_DIR.is_dir()

    if str(THIS_DIR) not in sys.path:
        sys.path.insert(0, str(THIS_DIR))

    # Force reimport in case cdpsm_classes_generated was already loaded
    for key in list(sys.modules.keys()):
        if "cdpsm_classes_generated" in key:
            del sys.modules[key]

    import importlib
    pkg = importlib.import_module("cdpsm_classes_generated")

    for cls_name in sorted(KEEP_CLASSES):
        cls = getattr(pkg, cls_name)
        obj = cls()
        has_mrid = hasattr(obj, "mRID")
        status = f"mRID={'yes' if has_mrid else 'N/A'}"
        print(f"  {cls_name:<32} OK  ({status})")

    # In combined mode: verify that override classes gained the extension attrs.
    # _OVERRIDE_ATTRS is derived from the RDFS — no hardcoded list needed.
    if combined and _OVERRIDE_ATTRS:
        print("\nVerifying override classes have extension attributes ...")
        for cls_name, attrs in _OVERRIDE_ATTRS.items():
            mod = importlib.import_module(f"cdpsm_classes_generated.{cls_name}")
            cls = getattr(mod, cls_name)
            obj = cls()
            for attr in attrs:
                if not hasattr(obj, attr):
                    raise AssertionError(
                        f"{cls_name} is missing attribute '{attr}' \u2014 "
                        "check that the RDFS attribute definition has the correct "
                        "rdfs:domain and was included in the combined run."
                    )
                print(f"  {cls_name}.{attr:<24} OK")

    print("\nAll checks passed.")


if __name__ == "__main__":
    run_cimgen()
    postprocess()
    verify()
    combined = STANDARD_SCHEMA_DIR.is_dir()
    print(f"\nGenerated classes are in: {OUTPUT_DIR}")
    if combined:
        print(
            "Combined run: EnergyConsumer.py and ACLineSegment.py include extension\n"
            "attributes.  Runtime patches in cgmes/__init__.py are still applied (cimpy eager import)."
        )
    else:
        print(
            "Extension-only run: runtime patches in cgmes/__init__.py are applied.\n"
            f"To do a combined run, set CGMES2415_RDFS_DIR or point STANDARD_SCHEMA_DIR at:\n  {STANDARD_SCHEMA_DIR}"
        )
    print("To use the generated classes, pass rdfs_path= to CGMES_to_VeraGrid().")
