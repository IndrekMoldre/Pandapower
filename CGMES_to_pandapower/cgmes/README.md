# cgmes

Pure CGMES parsing package — no grid-software dependency.

Wraps [cimpy](https://github.com/sogno-platform/cimpy) to parse CGMES XML files and returns
the same object structure cimpy does, with three extra capabilities:

- **CGMES 3.0 support** — files using the CIM100 namespace are normalised to CIM16 automatically.
- **Phase extension classes** — `ACLineSegmentPhase`, `PerLengthPhaseImpedance`, `PhaseImpedanceData`,
  `EnergyConsumerPhase` (IEC 61968-13 / CDPSM) are injected into cimpy at runtime.
- **RDFS-driven attribute patching** — attributes on existing cimpy classes (`phaseConnection`,
  `PerLengthImpedance`) are added automatically by reading the RDFS at startup — no hardcoded lists.

---

## Quick start

```python
from cgmes import parse_cgmes_files

# Extension classes should be in the EQ file using the cim: prefix (standard-conformant)
result = parse_cgmes_files(
    EQ="EQ.xml",
    TP="TP.xml",
)

# Pass rdfs_path= to auto-generate Python classes from the RDFS with cimgen
# (required when adding a new extension class; triggers regeneration when RDFS changes)
result = parse_cgmes_files(
    EQ="EQ.xml",
    TP="TP.xml",
    rdfs_path="cgmes/EquipmentPhaseExtensionRDFS/EquipmentPhaseExtensionRDFS.rdf",
)

# result is identical in structure to cimpy.cim_import():
topology = result["topology"]   # {mRID: CIM_object}
meta     = result["meta_info"]  # profile metadata

# Walk the topology for any object type:
for mrid, obj in topology.items():
    cls = type(obj).__name__
    if cls == "ACLineSegment":
        print(obj.name, obj.length)
    elif cls == "EnergyConsumer":
        print(obj.name, obj.p, obj.phaseConnection)
    elif cls == "Substation":
        print(obj.name)
```

---

## API reference

### `parse_cgmes_files(EQ, TP, rdfs_path=None)`

| Parameter | Type | Description |
|-----------|------|-------------|
| `EQ` | `str \| Path` | Equipment profile XML file. Extension classes (`ACLineSegmentPhase`, …) should be included here using the `cim:` prefix. Required. |
| `TP` | `str \| Path` | Topology profile XML file. Required. |
| `rdfs_path` | `str \| Path \| None` | Path to the extension RDFS file or directory. When given, cimgen-generated classes are used and regenerated automatically if the RDFS is newer than the last build. |

**Returns** `dict` — same structure as `cimpy.cim_import()`:
- `result["topology"]` — `{mRID: CIM_object}` for every object in the files
- `result["meta_info"]` — profile metadata from XML headers

---

## Directory structure

```
cgmes/
├── __init__.py                      # Public API — parse_cgmes_files()
├── README.md
├── generate_cdpsm_classes.py        # Runs cimgen and post-processes output
├── EquipmentPhaseExtensionRDFS/
│   └── EquipmentPhaseExtensionRDFS.rdf   # RDFS schema for the phase extension
├── cdpsm_classes/                   # Hand-written extension classes (default)
│   ├── ACLineSegmentPhase.py
│   ├── PerLengthPhaseImpedance.py
│   ├── PhaseImpedanceData.py
│   └── EnergyConsumerPhase.py
└── cdpsm_classes_generated/         # cimgen output (auto-created when rdfs_path= is used)
    └── ...
```

---

## Extension classes

The CGMES 2.4.15 EQ profile omits several phase-modelling classes that exist in the full
CIM standard. This package adds them back via cimpy's `__path__` extension mechanism.
They should be present in the EQ file using the `cim:` namespace prefix:

| Class | Standard |
|-------|----------|
| `ACLineSegmentPhase` | IEC 61970-301 |
| `PerLengthPhaseImpedance` | IEC 61970-301 |
| `PhaseImpedanceData` | IEC 61970-301 |
| `EnergyConsumerPhase` | IEC 61968-13 |

Two attributes on existing cimpy classes are also patched at runtime:

| Attribute | Class |
|-----------|-------|
| `phaseConnection` | `EnergyConsumer` |
| `PerLengthImpedance` | `ACLineSegment` |

Both the class list and the patched attributes are derived automatically from
`EquipmentPhaseExtensionRDFS.rdf` — no hardcoded lists.

---

## Adding a new extension class

1. Add the class to `EquipmentPhaseExtensionRDFS/EquipmentPhaseExtensionRDFS.rdf`
   (see the HOW-TO comments at the top of `generate_cdpsm_classes.py` for the exact XML patterns).
2. Add the new elements to your EQ XML file using the `cim:` prefix.
3. Pass `rdfs_path=` when calling `parse_cgmes_files()` — cimgen runs automatically.

For new **attributes on existing cimpy classes** (no new class), only step 1 is needed.
The RDFS is read at startup and the attribute is patched onto the existing class automatically.

To regenerate manually:

```bash
python cgmes/generate_cdpsm_classes.py
```

---

## Using cgmes with a different grid software

`cgmes` has no dependency on VeraGrid or any other grid software.
To build a backend for another tool, parse the files and walk the topology yourself:

```python
from cgmes import parse_cgmes_files

result   = parse_cgmes_files("EQ.xml", "TP.xml")
topology = result["topology"]  # {mRID: CIM_object}

for mrid, obj in topology.items():
    match type(obj).__name__:
        case "ACLineSegment":
            # obj.name, obj.length, obj.PerLengthImpedance, ...
        case "EnergyConsumer":
            # obj.name, obj.p, obj.q, obj.phaseConnection, ...
        case "PowerTransformer":
            # obj.name, ...
```

The VeraGrid backend lives entirely in `convert.py` and can be replaced without touching
anything in the `cgmes/` package.
