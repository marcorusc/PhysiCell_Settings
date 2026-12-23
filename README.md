# PhysiCell Settings

Python tools for constructing and editing PhysiCell and PhysiBoSS settings,
with SBML/LibRoadRunner integration in development. The base package uses only
Python's standard library and supports Python 3.8 and later.

[Documentation](https://marcorusc.github.io/PhysiCell_Settings/) ·
[PyPI](https://pypi.org/project/physicell-settings/) ·
[Repository audit](docs/audit-2026-12-23.md)

## Installation

```bash
pip install physicell-settings
```

The latest published version is **0.6.3**. This checkout contains unreleased
maintenance fixes; install the development version with:

```bash
pip install -e .
```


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
on export. `merge=True` overlays incoming named cell/substrate entries while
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
python -m pytest -q tests
python audit/reproduce_findings.py
```

`validate()` returns configuration errors and rule-name warnings.


See [contribution guidance](CONTRIBUTING.md), the
[audit](docs/audit-2026-12-23.md), and [API reference](docs/api_reference.md).
Published distribution and runtime metadata currently identify the license as
GPLv3; see [LICENSE](LICENSE).
