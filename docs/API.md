# Public API guide

The [generated API reference](api_reference.md) is the complete method reference.
Use [SBML and RoadRunner](SBML.md) for intracellular SBML configuration,
validation, optional authoring, and runtime limitations.

## Main configuration

Import `PhysiCellConfig` from `physicell_config`. Build configurations through
its modules, then call `generate_xml()` or `save_xml(path)`. Load with
`from_xml(path)`, `from_xml_string(text)`, `load_xml(path, merge=False)`, or
`load_xml_string(text, merge=False)`. Copy with `copy()`.

Imports are transactional. `copy()` includes in-memory CSV rules and rebinds
module references. XML export normalizes a copy and does not modify the source.
Imported cell IDs are retained; inherited phenotypes are resolved and
materialized when exported. File imports require complete settings by default;
string imports also support partial settings. File merge supports partial
settings. Use `validate_xml_file(path)` for explicit structural file validation.

Merge overlays specified scalar fields and merges cell/substrate collections
by name, preserving unmentioned entries. Explicit nested rate or sensitivity
containers replace their previous container contents. Incoming IDs must remain
unique. Explicit initial-placement sections replace placement lists; ruleset
sections replace ruleset definitions. In-memory CSV rule rows are retained.

`validate()` returns configuration diagnostics and rule-name warnings. Optional
SBML file and solver checks are explicit through `config.roadrunner.validate()`.
`get_summary()` includes `intracellular_backends`, `roadrunner_enabled`, and
`physiboss_enabled`.

## Modules

| Attribute | Purpose |
| --- | --- |
| `domain` | Bounds, mesh, and dimensionality |
| `substrates` | Diffusion, decay, boundaries, and external microenvironment files |
| `cell_types` | Cell IDs, phenotype, custom data, and inheritance |
| `cell_rules` | In-memory rules, CSV I/O, and XML ruleset references |
| `physiboss` | MaBoSS intracellular configuration and mappings |
| `roadrunner` | SBML asset references, direct species maps, and validation |
| `intracellular` | Backend dispatch and backend summaries |
| `options` | Runtime options and numerical timesteps |
| `initial_conditions` | CSV placement reference and custom geometry XML |
| `save_options` | Output files and visualization settings |

Intracellular setters belong to `config.physiboss` or `config.roadrunner`, not
`config.cell_types`. To create a cell with a particular cycle, call
`add_cell_type(name)` and then `set_cycle_model(name, model)`.

## Substrate and rule ownership

Removing a substrate rejects active chemotaxis, cell-rule, or intracellular
mapping dependencies; otherwise it removes secretion and sensitivity entries.
Cell, substrate, and rule getters return independent copies. Modify the model
through setters or the documented module storage, not by editing a getter result.

`cell_rules.add_rule()` reports unrecognized registry names as warnings so
custom signals remain usable. `validate_rules()` returns those warnings.
CSV imports validate all rows before appending any, and use the headerless
PhysiCell CBHG v3 column order.

## Installed validation command

`physicell-config-test` performs a package smoke check with no arguments. Pass
settings XML to validate a file; add `--sbml-files --project-dir PATH` to inspect
SBML assets, or `--solver` to load them with optional libRoadRunner. Nonzero exit
means a configuration, file, dependency, or solver check failed. Compatibility
warnings are printed separately and do not certify execution compatibility.
