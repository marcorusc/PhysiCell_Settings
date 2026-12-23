# PhysiCell Settings

Python tools for constructing and editing PhysiCell and PhysiBoSS settings,
with SBML/LibRoadRunner integration in development. The base package uses only
Python's standard library and supports Python 3.8 and later.

[Documentation](https://marcorusc.github.io/PhysiCell_Settings/) ·
[PyPI](https://pypi.org/project/physicell-settings/) ·
[Implementation plan](docs/implementation-plan.md)

## Installation

```bash
pip install physicell-settings
```

The latest published version is **0.6.3**. RoadRunner features below are part of
the unreleased development version; install this checkout to use them:

```bash
pip install -e .
# Optional solver and Python SBML authoring:
pip install -e '.[sbml]'
```

The optional `libroadrunner` dependency has its own Python/platform support
requirements. Core configuration generation does not require it.

## Quick start

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig()
config.domain.set_bounds(x_min=-500, x_max=500, y_min=-500, y_max=500)
config.substrates.add_substrate("oxygen", diffusion_coefficient=100000.0, decay_rate=0.1)
config.cell_types.add_cell_type("cancer_cell")
config.cell_types.set_cycle_model("cancer_cell", "Ki67_basic")
config.save_xml("PhysiCell_settings.xml")
```

## Edit existing settings

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig.from_xml("PhysiCell_settings.xml")
config.cell_types.set_motility("cancer_cell", speed=0.5, enabled=True)
issues = config.validate()
config.save_xml("edited_settings.xml")
```

Imports are transactional: failure leaves the existing configuration intact.
`copy()` retains in-memory rules, and XML generation leaves the source model
unchanged. Imported cell IDs stay stable; inherited phenotypes are materialized
on export. Complete imports follow PhysiCell's implicit-default resets and
clear omitted intracellular blocks; explicit parent inheritance and
`legacy_cell_defaults_copy` follow native semantics. `merge=True` overlays incoming named cell/substrate entries while
preserving entries absent from the import.

## PhysiBoSS

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig()
config.substrates.add_substrate("oxygen")
config.cell_types.add_cell_type("tumor")
config.physiboss.add_intracellular_model(
    "tumor", bnd_filename="./config/model.bnd", cfg_filename="./config/model.cfg"
)
config.physiboss.set_intracellular_settings("tumor", intracellular_dt=12.0)
config.physiboss.add_intracellular_initial_value("tumor", "p53", 1)
config.physiboss.add_intracellular_input("tumor", "oxygen", "Oxygen")
config.physiboss.add_intracellular_output("tumor", "apoptosis", "Apoptosis", value=0.01)
```

## RoadRunner settings and SBML

Attach an existing SBML asset without importing a solver:

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig()
config.substrates.add_substrate("oxygen")
config.cell_types.add_cell_type("tumor")
config.cell_types.set_custom_data("tumor", "energy", 1.0)
config.roadrunner.add_intracellular_model("tumor", "./config/metabolism.xml", intracellular_dt=0.01)
config.roadrunner.add_substrate_mapping("tumor", "oxygen", "Oxygen")
config.roadrunner.add_custom_data_mapping("tumor", "energy", "Energy")
config.roadrunner.add_phenotype_mapping("tumor", "mms", "MigrationSpeed")
config.save_xml("PhysiCell_settings.xml")

# Explicit file/solver checks, resolving paths against the project directory:
# issues = config.roadrunner.validate(project_dir=".", check_files=True)
# issues = config.roadrunner.validate(project_dir=".", check_solver=True)
warnings = config.roadrunner.compatibility_warnings()
```

Each cell type has one intracellular backend. Different cell types may use
MaBoSS and RoadRunner in the same settings file. Replacing an existing backend
requires `replace=True`, including MaBoSS-to-MaBoSS replacement. For mixed
backends, use a model-free default cell: native cross-backend inheritance is
unsafe in the pinned reader and generates compatibility warnings.

The XML format targets **PhysiCell 1.14.2 / Studio 2.48.0**. In the inspected
PhysiCell addon, the XML intracellular timestep is ignored and integration uses
0.01; substrate/custom-data coupling requires project-specific C++ code.
Configuration support does not certify native simulation compatibility.

See [SBML usage and runtime limitations](docs/SBML.md) and the runnable
[Python authoring example](examples/generate_sbml.py).

## Cell rules and initial conditions

Rules are saved separately from settings XML:

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig()
config.substrates.add_substrate("oxygen")
config.cell_types.add_cell_type("tumor")
config.cell_rules.add_rule("tumor", "oxygen", "increases", "apoptosis", 0.01, 0.5, 4, 0)
config.cell_rules.generate_csv("config/rules.csv")
config.cell_rules.add_ruleset("tumor_rules", folder="./config", filename="rules.csv")
config.initial_conditions.add_csv_file("cells.csv", folder="./config", enabled=True)
config.set_number_of_cells(0)
config.save_xml("PhysiCell_settings.xml")
```

Provide `cells.csv` using the format expected by your PhysiCell project. The
cluster, single-cell, and rectangular-region helpers serialize custom XML;
stock PhysiCell does not read those geometry elements without custom code.

## Validation and development

```bash
physicell-config-test
physicell-config-test PhysiCell_settings.xml
physicell-config-test PhysiCell_settings.xml --sbml-files --project-dir .
python -m pytest -q tests
python audit/reproduce_findings.py
```

`validate()` returns configuration errors and rule-name warnings. SBML file
inspection is explicit. Standard-library SBML checks inspect structure and
species references; full solver loading requires the optional extra.

The [upstream ODE energy regression](docs/ode-energy-equivalence.md) reconstructs
the complete released example through Python and provides an opt-in native
runner and manual CI workflow to compare its full simulation trajectory.

See [contribution guidance](CONTRIBUTING.md), the
[audit](docs/audit-2026-12-23.md), and [API reference](docs/api_reference.md).
Published distribution and runtime metadata currently identify the license as
GPLv3. The short [LICENSE](LICENSE) notice includes additional terms; reconciling
those terms and the full license text requires a maintainer decision before release.
No release version has been assigned to these changes (0.7.0 remains a proposal).
The [review resolution](docs/review-resolution-2026-12-23.md) distinguishes local
verification, PR CI, historical simulation evidence and pending Studio checks.
