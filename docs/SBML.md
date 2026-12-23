# SBML and LibRoadRunner

These interfaces are part of the unreleased development version. The base
package can generate, load, and round-trip RoadRunner settings without a
solver. Python SBML authoring and solver checks use an optional extra:

```bash
pip install -e '.[sbml]'
python examples/generate_sbml.py --output-dir /tmp/sbml-example
```

The example writes an SBML asset under `config/` and a PhysiCell settings file
that refers to it. It uses a toy decay equation to demonstrate the API; it does
not implement a complete physiological model or PhysiCell coupling hooks.

## Attach an existing SBML file

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig()
config.substrates.add_substrate('oxygen')
config.cell_types.add_cell_type('tumor')
config.cell_types.set_custom_data('tumor', 'energy', 1.0)
config.roadrunner.add_intracellular_model(
    'tumor', './config/metabolism.xml', intracellular_dt=0.01)
config.roadrunner.add_substrate_mapping('tumor', 'oxygen', 'Oxygen')
config.roadrunner.add_custom_data_mapping('tumor', 'energy', 'Energy')
config.roadrunner.add_phenotype_mapping('tumor', 'mms', 'MigrationSpeed')
config.save_xml('PhysiCell_settings.xml')
```

The SBML file remains a separate asset; `save_xml()` does not copy it. Relative
paths are preserved in XML and resolved against the explicit project directory
when file validation or authoring is requested. The process current directory
is used if `project_dir` is omitted. Run PhysiCell from the project directory
or arrange paths according to that runtime's requirements.

Each cell type has one intracellular backend. Use `replace=True` to replace
an existing model. Different cell types may use RoadRunner and MaBoSS in the
same configuration. Existing `config.physiboss` methods retain their role for
MaBoSS. Unrecognized backend XML is preserved without interpreting it.

## Mappings

| Helper | XML target | Target requirements |
| --- | --- | --- |
| `add_substrate_mapping(cell, substrate, species)` | `PC_substrate` | Substrate declared in the microenvironment |
| `add_custom_data_mapping(cell, variable, species)` | `PC_custom_data` | Custom-data variable declared for that cell type |
| `add_phenotype_mapping(cell, token, species)` | `PC_phenotype` | A supported addon token |

The writer emits direct `<map>` children of `<intracellular type="roadrunner">`.
Each map has one PhysiCell target and a `sbml_species` identifier. Duplicate
targets within the same mapping category are rejected. Different targets may
refer to the same species. Imported invalid mappings remain intact and are
reported by validation.

Phenotype tokens supported by the inspected addon include `mms`, `mpt`, `mmb`
(motility), `da`, `dn` (death), `vtsc`, `vtsn`, `vff` (volume), `ctr_i_j` (a link
in the cell's cycle model), and `ssr_name`, `ssd_name`, `ser_name`, `sur_name`
(secretion, saturation density, export, uptake for a declared substrate).
Rule behavior labels such as `migration speed` are not RoadRunner tokens.

The pinned addon's species getters/setters use floating-species
**concentrations**. Global parameters, boundary species, reactions, and
compartments are not supported mapping substitutes. Define units in the SBML
and ensure concentrations, amounts, cell volumes, time scales, and physiological
units match the coupling code. The package does not perform unit conversion
or prove dimensional consistency.

## Validation

```python
# Configuration names, tokens, mapping identities, and timestep:
issues = config.validate()

# Inspect referenced files and floating-species IDs with the standard library:
issues = config.roadrunner.validate(project_dir='my_project', check_files=True)

# Also load the SBML with optional libRoadRunner:
issues = config.roadrunner.validate(project_dir='my_project', check_solver=True)
```

`check_solver=True` also checks files. A missing native dependency raises
`physicell_config.sbml.OptionalDependencyError`; a missing or invalid model
returns file/model diagnostics. Structural checks are not full SBML schema or
semantic validation. Optional solver loading is evidence that RoadRunner can
load the file, not that PhysiCell will execute its coupling correctly.

For an individual asset, `validate_sbml(path, species_ids=(), check_solver=False)`
returns an `SBMLValidationResult` with `issues`, `floating_species`, `valid`,
and `solver_checked`. The last flag is true only after successful native load.

Runtime limitations are returned separately by
`config.roadrunner.compatibility_warnings()` so a valid configuration is not
mistaken for a configuration that has passed native interoperability tests.

## Construct SBML through RoadRunner

```python
from physicell_config.sbml import new_sbml_model

model = new_sbml_model('toy_decay')
model.addCompartment('cell', 1.0)
model.addSpeciesConcentration('S', 'cell', 1.0)
model.addParameter('k', 0.1)
model.addReaction('decay', ['S'], [], 'k*S')

config.roadrunner.attach_model(
    'tumor', model, './config/toy_decay.xml', project_dir='my_project',
    replace=True)
```

`new_sbml_model()` returns a native RoadRunner object. Use its existing editing
API to add units, compartments, species, parameters, reactions, and events.
`attach_model()` exports the separate asset and configures its reference;
configuration checks happen before the asset is written. File replacement is
atomic. Use `export_sbml(model, path)` to export an asset without attaching it.

Initial model values are exported by default using RoadRunner's `getSBML()`.
Pass `current_state=True` only when the simulated state should become exported
initial conditions; that uses `getCurrentSBML()`. A preview simulation should
not silently change future simulation initial conditions. See the
[RoadRunner API](https://sys-bio.github.io/roadrunner/docs-build/PythonAPIReference/cls_RoadRunner.html).

## Runtime compatibility boundaries

The settings format follows the pinned **PhysiCell 1.14.2** and **Studio 2.48.0**
sources:
[PhysiCell reader](https://github.com/MathCancer/PhysiCell/blob/dbd3499250141b27600e91e501c54c46f68f2763/addons/libRoadrunner/src/librr_intracellular.cpp)
and [Studio SBML editor](https://github.com/PhysiCell-Tools/PhysiCell-Studio/tree/50ba014ef6ec3f39e6e12493a0abe255298b2b30/bin). The current checks do not
constitute a Studio GUI integration test. See the
[ODE energy example](ode-energy-equivalence.md) for settings construction and
native regression instructions. Full native example equivalence
is covered separately by the next layer of this review stack.

| Component | Compatibility target |
| --- | --- |
| [PhysiCell](https://github.com/MathCancer/PhysiCell/releases/tag/1.14.2) | 1.14.2 (`dbd3499250141b27600e91e501c54c46f68f2763`) |
| [PhysiCell Studio](https://github.com/PhysiCell-Tools/PhysiCell-Studio/releases/tag/2.48.0) | 2.48.0 (`50ba014ef6ec3f39e6e12493a0abe255298b2b30`) |
| [libRoadRunner](https://github.com/sys-bio/roadrunner/releases/tag/v2.12.0) | 2.12.0 |

- Studio reads/writes a direct `<intracellular_dt>` element. The pinned addon
  ignores that XML value and integrates over a hardcoded interval of 0.01.
- Substrate and custom-data transfers require project-specific C++ coupling,
  as shown in PhysiCell's `ode_energy` example. XML maps alone do not establish
  automatic bidirectional transfers.
- The pinned `sur_*` uptake branch uses a hardcoded substrate index. Verify or
  fix that runtime before depending on uptake mappings.
- Installing Python's solver does not compile PhysiCell's C++ addon. Native
  libraries and a matching PhysiCell build are required separately.
- The dependency-free base supports Python 3.8+. Optional solver installation
  depends on native wheels available for the selected Python/platform pair.
  Local native tests use Python 3.13 / libRoadRunner 2.12.0; CI is configured
  to exercise the optional backend on Python 3.12.

For other projects, run an actual addon simulation with the intended coupling.
Studio open/save/reopen remains outstanding. Record the tested
PhysiCell, Studio, solver, operating system, units, and integration settings.

Phenotype secretion tokens (`ssr_`, `ssd_`, `ser_`, `sur_`) cannot target
substrate names containing underscores in PhysiCell 1.14.2: the addon uses
only the final segment (`ssr_growth_factor` targets `factor`). Authoring
rejects these tokens; imported XML is preserved and validation reports the
requested and interpreted names. Direct `PC_substrate="growth_factor"`
mappings remain supported.

For configurations using both MaBoSS and RoadRunner, keep the default cell
(name `default` or ID 0) free of an intracellular model, and attach the two
backends to separate children. PhysiCell 1.14.2 may initialize a parent's
already cloned solver when a child requests another backend. Compatibility
warnings name the parent and child, including implicit inheritance in emitted
XML. Python preservation of mixed XML is tested; native dispatch with both
addons compiled and Studio GUI open/save/reopen remain pending.

Attaching either backend to a cell that already has a model now requires
`replace=True`, including MaBoSS-to-MaBoSS replacement. This prevents silent
loss of mappings, mutations and initial values. Existing callers that intended
to discard the old model should pass that flag; use settings/mapping methods
when editing the existing model instead. Inherited template initialization is
unchanged.

### Independent RoadRunner models

The native RoadRunner addon clones the default cell's mappings and overlays
child targets. `replace=True` replaces Python state; it cannot clear a cloned
native mapping by omitting it from XML. Export rejects a child missing a target
that its emitted default parent would add, naming both models and the inherited
token/species. File validation checks these effective mappings against the
child's SBML asset as well as the stored maps.

For independent models, leave the default cell model-free and attach each model
to a separate child. Deliberate inheritance and explicit overrides of the same
target remain supported. Validation and export do not alter stored mappings.

### Saving and running through Studio

Studio can rewrite the settings file when saving or starting a run. Keep a
separate generated original and compare the saved copy, including substrate
unit labels, death transition rates and membrane mechanics. Preserved SBML
filenames and mappings establish only that the intracellular section survived;
they do not establish lossless preservation of the whole model or identical
simulation behavior. A local save has changed fields in these other sections,
so full Studio round-trip compatibility remains an open validation boundary.

If an executable built against a current RoadRunner SDK reports a missing
legacy dependency such as `libtinfo.so.5`, check the environment inherited by
Studio. An older SDK in `LD_LIBRARY_PATH` can override the executable's Linux
`RUNPATH`. Start Studio with the intended SDK library directory first in that
variable, or select an executable launcher that sets it before starting the
simulation. Use the ODE example's compiled executable and project directory so
its SBML paths and project-specific C++ coupling are available.

### Parent order in imported files

Python resolves named parents even when they appear later in the source XML.
PhysiCell 1.14.2 initializes cells in document order and may use its default
instead of a parent that has not yet been initialized. The validation command
warns about later parents in the original file; place parents first or use the
flattened Python export, which includes resolved model filenames and mappings.
A source containing only positive IDs and no named default also receives a
warning about the native default's implicit index. IDs are never silently
renumbered to address these hazards.
