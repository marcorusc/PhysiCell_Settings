# Changelog

All notable changes to the PhysiCell Configuration Builder will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

## [0.7.0] - 2026-12-24

### Fixed
- Require distinct directories and execution IDs for all five native runs;
  handle oversized manifest times through the failure-report path.
- Check native default ordering and RoadRunner mapping inheritance after final
  XML layout selection, preventing unsafe order and species substitutions.
- Compare native runtime asset inventories recursively in both directions and
  require referenced SBML assets before claiming verified reuse.
- Reject malformed run-manifest schemas and atomically replace stale success
  reports with descriptive verification failures.
- Match native default inheritance and omitted-solver behavior; preserve partial
  secretion and named target edits, reserve retained IDs, and guard dependencies.
- Merge inherited RoadRunner maps, reject unsafe underscore phenotype tokens,
  warn about mixed-backend inheritance, and require explicit model replacement.
- Identify PhysiBoSS layout mappings by both endpoints and bind native reuse to
  execution-time manifests. Deterministic acceptance uses the one-thread pair.
- Run legacy-interpreter publication tests on Ubuntu 24.04.
- Reject RoadRunner exports whose flattened default would silently add omitted
  child mappings; validate effective mappings against the child's SBML asset.
- Diagnose missing species on child map overrides without inheriting the
  parent's species; preserve unrelated mappings and extension metadata.
- Emit the native default cell first without renumbering other cells or changing
  stored order, preserving interaction target indices in PhysiCell.
- Clear obsolete cycle durations when selecting rates through Python edits.
- Preserve explicit MaBoSS parameters, legacy parameter identifiers and discrete
  time settings through full imports, partial edits and repeated exports.
- Reset complete MaBoSS imports to native solver defaults while preserving
  omitted fields in intentional patches; diagnose missing model filenames.
- Export Boolean MaBoSS mutations and initial node values numerically.
- Preserve untouched cycle links/durations, legacy secretion targets and native
  default-cell identities during imports and partial edits.
- Protect all native substrate signal and secretion-target aliases on removal,
  with diagnostics identifying the referring cell and field.
- Preserve explicit interaction rates targeting `default`, nested motility and
  mechanics options, PhysiBoSS initial values and inheritance, cell IDs and
  inherited phenotype values, external microenvironment files, and zero diffusion.
- Make imports transactional and XML export free of source-state mutations;
  deep copies retain in-memory CSV rules. Merge named cells/substrates by name.
- Keep substrate IDs unique and guard removal of referenced substrates.
- Reject nonfinite numeric settings, return rule-name diagnostics, and validate
  CSV rows before changing in-memory rules.
- Repair the installed validation command, README examples, project links, and
  MkDocs dependency configuration.
- Preserve zero death transition rates, basement-membrane mechanics, legacy
  interaction fields, molecular XML, and separate boundary concentration units
  when reconstructing the upstream ODE energy example.
- Keep effective legacy phagocytosis rates when standard export adds modern
  interaction fields, with explicit modern values taking precedence.

### Added
- Backend-specific intracellular XML dispatch, preservation of unfamiliar
  backends, and `config.roadrunner` with all three PhysiCell species-map categories.
- Explicit SBML file/species checks, optional native solver loading, and Python
  authoring/export using RoadRunner's existing API through the `sbml` extra.
- Initial/current-state export control, a runnable example, pinned upstream
  settings fixture, and regression/numerical/package checks.
- Complete Python construction of the upstream ODE energy example, explicit
  XML layout selection, and an opt-in full-duration native comparison runner
  with an unchanged-settings repeat control.

### Compatibility
- Export materializes inherited phenotype values and keeps imported cell IDs.
- Getter results for cells and rules are independent copies.
- RoadRunner settings follow PhysiCell 1.14.2 / Studio 2.48.0. The complete
  upstream ODE energy example reproduces all 186 settings elements and matches
  every saved native state in a full one-thread simulation pair. Unchanged
  ten-thread repeats vary. Studio save/reopen fidelity is not established. The
  pinned addon ignores the XML timestep and requires project-specific coupling.


## [0.6.3] - 2026-10-21

### Fixed
- Preserve explicit zero death rates, disabled motility and imported cycle model identity across XML roundtrips.
- Preserve per-transition `fixed_duration` flags, including explicit false, and phase-duration representations.
- Validate finite nonnegative fractional PhysiBoSS stochasticity without truncation.

### Added
- Optional output mapping steepness with XML import/export and copy support; omitted defaults remain unchanged.

### Compatibility
- Imported cycle dictionaries use canonical `transition_rates`. Code reading internal dictionaries must use that representation.

## [0.5.0] - 2026-02-20

### Added
- `set_cycle_phase_durations(cell_type, durations)` — set cycle phase durations and suppress model-default transition rates so `<phase_durations>` is emitted. Both formats are valid in PhysiCell.
- `set_death_parameters(cell_type, death_type, **params)` — set death model sub-parameters (`unlysed_fluid_change_rate`, `lysed_fluid_change_rate`, `cytoplasmic_biomass_change_rate`, `nuclear_biomass_change_rate`, `calcification_rate`, `relative_rupture_volume`) without direct dict manipulation.
- `set_death_phase_durations(cell_type, death_type, durations)` — set death phase durations; automatically removes any `phase_transition_rates`.
- `set_death_phase_transition_rates(cell_type, death_type, rates)` — set death phase transition rates; automatically removes any `phase_durations`.
- `set_cell_adhesion_affinities(cell_type, affinities)` — set per-cell-type adhesion affinity values from a dict.
- `update_all_cell_types_for_adhesion_affinities(default_affinity=1.0)` — populate adhesion affinities for every cell type against every other, preserving existing non-default values.
- `set_phagocytosis_rates(cell_type, apoptotic, necrotic, other_dead)` — set dead-cell phagocytosis rates.
- `set_attack_rate(cell_type, target_cell_type, rate)` — set an attack rate against a specific cell type.
- `set_attack_parameters(cell_type, damage_rate, duration)` — set attack damage rate and duration.
- `set_transformation_rate(cell_type, target_cell_type, rate)` — set a cell type transformation rate.
- `set_mechanics_parameters(cell_type, **params)` — set any mechanics parameters (`cell_cell_adhesion_strength`, `relative_maximum_adhesion_distance`, `attachment_elastic_constant`, etc.) without direct dict manipulation.
- `set_custom_data(cell_type, key, value, units, description, conserved)` — add or update a custom data entry.
- `clear_custom_data(cell_type)` — remove all custom data entries for a cell type.

### Fixed
- `_add_cycle_xml`: the fallback logic now checks key presence (`'transition_rates' in cycle`) instead of using `.get()`, so setting `transition_rates = []` correctly prevents model defaults from being used and allows `phase_durations` to take effect.
- Fixed misleading comment that labelled `phase_durations` as "legacy/deprecated". Both `phase_durations` and `phase_transition_rates` are actively supported by PhysiCell.
- Normalized `enabled="False"` → `enabled="false"` in all Dirichlet boundary XML attributes (credit: [@zacsims](https://github.com/zacsims)).

### Changed
- `examples/generate_basic.py`: replaced direct internal dict manipulation with `set_custom_data()`.
- `examples/generate_foxp3.py`: replaced direct internal dict manipulation with `set_mechanics_parameters()`, `set_cell_adhesion_affinities()`, `clear_custom_data()`, and `set_custom_data()`.
- CI/CD now runs the full `pytest` test suite instead of the legacy `validate_configs.py` script.



### Changed
- Bumped version to 0.4.5 to align with PyPI releases.
- Includes all fixes from 0.3.6 (Python 3.8 compatibility) and 0.3.5 (Strict XML validation).

## [0.3.6] - 2025-12-15

### Fixed
- Fixed `TypeError: 'type' object is not subscriptable` in Python 3.8 by replacing `tuple[...]` with `Tuple[...]`.

## [0.3.5] - 2025-12-15

### Added
- Strict validation script (`validate_configs.py`) to ensure generated XMLs match legacy PhysiCell format byte-for-byte.
- `set_xml_order` method in `PhysiCellConfig` to allow custom ordering of top-level XML tags.

### Changed
- Improved XML generation to match legacy PhysiCell formatting:
  - Integers are now formatted as `1` instead of `1.0` where appropriate.
  - Added support for custom tag ordering.
  - Improved whitespace handling to match PhysiCell's C++ XML writer.
- Updated example generator scripts (`generate_basic.py`, `generate_foxp3.py`, `generate_rules.py`) to produce identical output to reference XMLs.

### 🚀 Infrastructure

#### Added
- **GitHub Actions Workflow for PyPI Deployment**
  - Automated testing on Python 3.8, 3.9, 3.10, 3.11, and 3.12
  - Automated package building (source distribution and wheel)
  - Automated deployment to PyPI when version tags are pushed
  - Comprehensive workflow documentation in `.github/workflows/README.md`
  - Release process documentation in `CONTRIBUTING.md`

#### Enhanced
- **CI/CD Pipeline**
  - All tests must pass before building
  - Build must succeed before publishing
  - Streamlined release process with git tags
  - Better quality assurance for releases

## [0.1.4] - 2025-07-02

### ✨ New Features

#### Added
- **Automatic Standard User Parameters**
  - `number_of_cells` parameter is now automatically included in all configurations
  - Default value: 5 (matching PhysiCell templates)
  - Type: int, Units: none
  - Description: "initial number of cells (for each cell type)"
  - Used by PhysiCell for initial cell placement when no custom cell.csv is provided

#### Enhanced
- **PhysiCellConfig Class**
  - Added `set_number_of_cells(count: int)` convenience method
  - Added `_add_standard_user_parameters()` for automatic parameter initialization
  - Improved template compatibility with standard PhysiCell projects

### 🔧 API Improvements
- **Standard Parameter Handling**
  - All new configurations now include PhysiCell-expected user parameters
  - Better alignment with PhysiCell template structure
  - Improved MCP tool compatibility for agent-driven model building

## [0.1.3] - 2025-07-02

### 🐛 Bug Fixes

#### Fixed
- **Basic Chemotaxis Substrate Requirement** in CellTypeModule
  - PhysiCell requires a substrate element in basic chemotaxis even when disabled
  - Now automatically sets the first available substrate as default when no specific chemotaxis is configured
  - Ensures XML compatibility with PhysiCell simulator requirements
  - Prevents runtime errors from missing substrate specifications

### 🔧 API Improvements
- **Enhanced XML Generation**
  - Basic chemotaxis section always includes substrate element
  - Automatically uses first available substrate when none specified
  - Better compliance with PhysiCell XML schema requirements

## [0.1.2] - 2025-07-02

### 🐛 Bug Fixes

#### Fixed
- **Chemotaxis Substrate Bug** in CellTypeModule
  - Fixed XML generation to exclude default placeholder 'substrate' value
  - Only include chemotaxis substrate in XML if it's a real substrate name
  - Prevents PhysiCell runtime errors from invalid substrate references
  
#### Added
- **New Chemotaxis Methods** in CellTypeModule
  - Added `set_chemotaxis()` method for simple chemotaxis configuration
  - Added `set_advanced_chemotaxis()` method for complex chemotaxis setup
  - Both methods validate substrate names and prevent placeholder issues
  - Enables proper programmatic chemotaxis configuration

### 🔧 API Improvements
- **Enhanced XML Generation**
  - Improved chemotaxis XML generation logic
  - Better handling of default vs. real substrate names
  - More robust substrate validation in advanced chemotaxis

## [0.1.1] - 2025-07-02

### 🔧 API Improvements

#### Added
- **Migration Bias Support** in CellTypeModule
  - Added `migration_bias` parameter to `set_motility()` method
  - Parameter accepts values between -1.0 and 1.0 (validated)
  - Enables proper chemotaxis configuration for realistic cell behavior
  
- **Enhanced Validation**
  - Added `_validate_number_in_range()` method to BaseModule
  - Provides range validation for parameters like migration_bias
  
#### Enhanced
- **Cell Motility Configuration** now supports all key PhysiCell motility parameters
- **MCP Tool Compatibility** - Improved support for Model Context Protocol tools

## [1.0.0] - 2025-06-26

### 🎉 Initial Release

#### Added
- **Core Configuration Builder** (`PhysiCellConfig` class)
  - Domain and mesh configuration (2D/3D support)
  - Time settings (diffusion, mechanics, phenotype time steps)
  - Complete substrate management with Dirichlet boundary conditions
  - Comprehensive cell type configuration with inheritance
  - User parameter support with type validation

- **Cell Phenotype Features**
  - Cell cycle configuration (Ki67_basic, live, flow_cytometry models)
  - Cell death parameters (apoptosis, necrosis)
  - Cell volume and biomass changes
  - Cell mechanics (adhesion, repulsion, equilibrium distances)
  - Cell motility and chemotaxis
  - Secretion and uptake for multiple substrates
  - Custom data variables

- **Advanced Features**
  - PhysiBoSS boolean network integration
  - Network input/output connections
  - Method chaining (fluent interface)
  - Robust error handling and validation

- **XML Generation**
  - Valid PhysiCell XML output
  - Pretty-printing support
  - Compatible with all PhysiCell versions

- **Configuration Validation**
  - Parse existing PhysiCell XML files
  - Compare generated vs reference configurations
  - Comprehensive test suite

- **Examples and Templates**
  - Basic tumor growth model
  - Cancer-immune system model (reproduces sample project)
  - Multi-substrate environments
  - PhysiBoSS integration examples

#### Features Tested
- ✅ Basic functionality (domain, substrates, cells, XML generation)
- ✅ Advanced features (PhysiBoSS, chemotaxis, secretion)
- ✅ XML structure validation
- ✅ Method chaining
- ✅ Error handling
- ✅ Complex model reproduction (cancer-immune sample)

#### Validated Against
- PhysiCell sample projects
- Published PhysiCell models
- Multiple PhysiCell configuration formats

### 🚀 Performance
- Fast XML generation for large configurations
- Memory-efficient configuration storage
- No external dependencies (pure Python standard library)

### 📚 Documentation
- Comprehensive README with examples
- Complete API reference
- Troubleshooting guide
- Contributing guidelines
- 30+ code examples covering all features

### 🧪 Testing
- 90%+ test coverage
- 6 test categories (basic, advanced, XML, chaining, errors, validation)
- Reproduction tests for complex models
- Continuous validation against existing PhysiCell configs

---

## Planned for Future Releases

### [1.1.0] - Planned
- **Enhanced Cell Cycle Models**
  - Support for all PhysiCell cycle models
  - Custom cycle model definition
  - Phase transition rate calculations

- **ECM Support**
  - Extracellular matrix configuration
  - Fiber orientation and density
  - ECM-cell interactions

- **Improved Validation**
  - Better whitespace handling in XML comparison
  - More sophisticated parameter range validation
  - Performance benchmarking

### [1.2.0] - Planned
- **Configuration Templates**
  - Pre-built model templates
  - Template gallery with examples
  - Template customization tools

- **Parameter Sweeps**
  - Built-in parameter sweep generation
  - Grid and random sampling
  - Batch configuration export

### [2.0.0] - Future
- **GUI Interface**
  - Visual configuration builder
  - Parameter validation in real-time
  - Configuration preview

- **Advanced Features**
  - Cell rules integration
  - Signal behavior networks
  - Multi-scale modeling support

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for details on how to contribute to this project.

## License

Distribution metadata identifies this project as GPLv3; see [LICENSE](LICENSE).
