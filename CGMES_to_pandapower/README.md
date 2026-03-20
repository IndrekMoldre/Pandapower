# CGMES_to_pandapower

Converts CGMES XML network files (Equipment + Topology profiles) to a
[pandapower](https://www.pandapower.org/) network and runs an asymmetric
3-phase unbalanced power flow (`runpp_3ph`).

The converter builds a fresh pandapower network directly from the parsed CGMES
objects — no `from_cim()` dependency — so all standard pandapower tools work
on the result without post-processing.

---

## Getting started

### 1 — Clone (with submodule)

```bash
git clone --recurse-submodules https://github.com/microgrids-rg-taltech/CGMES_to_pandapower.git
cd CGMES_to_pandapower
```

If you already cloned without `--recurse-submodules`:

```bash
git submodule update --init --recursive
```

### 2 — Install dependencies

```bash
pip install pandapower>=2.14.0 cimpy>=1.1.0 lxml>=5.4.0 numpy>=2.2.0
```

### 3 — Run the conversion

```bash
python convert.py --EQ test_data/EQ_combined.xml --TP test_data/TP.xml output.json
```

Add `--run-pf` to also run the 3-phase power flow:

```bash
python convert.py --EQ test_data/EQ_combined.xml --TP test_data/TP.xml --run-pf output.json
```

---

## Python API

```python
from convert import CGMES_to_pandapower

# Convert and run power flow
net = CGMES_to_pandapower(EQ="EQ.xml", TP="TP.xml")
print(net.converged)          # True
print(net.res_bus_3ph[["vm_a_pu", "vm_b_pu", "vm_c_pu"]])

# Convert only (no power flow)
net = CGMES_to_pandapower(EQ="EQ.xml", TP="TP.xml", run_power_flow=False)

# Save to JSON
net = CGMES_to_pandapower(EQ="EQ.xml", TP="TP.xml", output="network.json")
```

### `CGMES_to_pandapower` parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `EQ` | `str \| Path` | required | Equipment profile XML |
| `TP` | `str \| Path` | required | Topology profile XML |
| `output` | `str \| Path \| None` | `None` | Save network to JSON if given |
| `rdfs_path` | `str \| Path \| None` | `None` | RDFS for CDPSM class generation |
| `run_power_flow` | `bool` | `True` | Run `runpp_3ph` after building |
| `freq_hz` | `float` | `50.0` | System frequency in Hz |

---

## How it works

```
EQ.xml ──┐
          ├─► cgmes.parse_cgmes_files() ──► CGMES objects
TP.xml ──┘                                       │
                                                 ▼
                                    build_pp_from_cgmes()
                                         │
                              ┌──────────┼──────────┐
                              ▼          ▼           ▼
                           buses       lines     transformers
                        (ConnectivityNode)  (ACLineSegment)  (PowerTransformer)
                                                 │
                              ┌──────────────────┘
                              ▼
                     asymmetric_load + ext_grid
                              │
                              ▼
                    pp.runpp_3ph(init='flat')
```

Phase-impedance matrices from `PhaseImpedanceData` are converted to
positive- and zero-sequence parameters (r/x/r0/x0) using the
Clarke/symmetrical-components transformation.

---

## Project structure

```
CGMES_to_pandapower/
├── convert.py              # Main conversion (CGMES → pandapower)
├── example.py              # Usage example / quick demo
├── test_data/
│   ├── EQ_combined.xml     # IEEE 13-bus CDPSM equipment profile
│   └── TP.xml              # IEEE 13-bus topology profile
├── tests/
│   ├── conftest.py         # pytest fixtures
│   └── test_convert.py     # 13 automated tests
└── cgmes/                  # CGMES parsing submodule
    ├── __init__.py         # parse_cgmes_files()
    └── ...
```

---

## Running the tests

```bash
python -m pytest tests/ -v
```

All 13 tests should pass, including a full 3-phase unbalanced power flow on
the IEEE 13-bus feeder.

---

## Requirements

| Package | Version |
|---------|---------|
| Python | ≥ 3.10 |
| pandapower | ≥ 2.14.0 |
| cimpy | ≥ 1.1.0 |
| lxml | ≥ 5.4.0 |
| numpy | ≥ 2.2.0 |

---

## cgmes submodule

The `cgmes/` directory is a submodule providing CGMES parsing with CDPSM
phase-extension support (ACLineSegmentPhase, PerLengthPhaseImpedance,
PhaseImpedanceData, EnergyConsumerPhase). See [cgmes/README.md](cgmes/README.md)
for details.
