# Maintenance and SBML integration plan

The December 2026 audit is the baseline. Preserve the existing public API and
the dependency-free base installation. Keep release numbers unchanged until a
release is prepared. Work in the following order, with regression tests at each
step.

| Milestone | Work | Completion criteria |
| --- | --- | --- |
| 1. Preserve model state | Fix A01–A10 and A12: interaction rates, nested phenotype options, PhysiBoSS state, IDs/inheritance, microenvironment files, zero diffusion, transactional imports, merge, copy, substrate removal. Make export leave the source unchanged. | Audit reproductions pass; existing example XML snapshots pass; failed imports and repeated exports preserve state. |
| 2. RoadRunner settings | Introduce backend dispatch, raw preservation for unfamiliar intracellular types, a `config.roadrunner` API, and accurate summaries. Keep PhysiBoSS APIs working. | RoadRunner filename, direct timestep, and all three mapping categories survive repeated import/export and copying; mixed backends work across cell types. |
| 3. Validation | Fix A11; validate finite numbers, references, backend settings, mapping tokens and species; provide explicit project-directory resolution and optional solver checks. | Invalid inputs produce actionable diagnostics; missing optional dependencies are distinguishable from invalid models; XML export requires no solver. |
| 4. Python SBML authoring | Add an optional adapter for models built with RoadRunner's own editing API, with explicit initial/current-state export. Add a small executable example. | Generated SBML reloads in RoadRunner; a numerical smoke test checks behavior; exported settings point to a portable separate SBML asset. |
| 5. Documentation and packaging | Fix A14, synchronize API docs and docs dependencies, check installed wheels outside the checkout, document runtime limits and supported versions. | README examples and installed CLI run; base package works without native dependencies; docs build; existing and new tests pass. |
| 6. Runtime interoperability and release | Run Studio open/save/reopen and the compiled PhysiCell addon with project-specific coupling; address upstream runtime limitations. Reconcile license metadata separately from code changes. | Record actual tested versions and results. Publish only capabilities demonstrated by those checks. |

Milestones 1–5 are library development work. Milestone 6 requires native/runtime
environments that were absent during the audit. XML compatibility alone does
not establish simulation compatibility.

## Design decisions

- Each cell type has one intracellular backend; different cell types may use
  different backends. Cross-backend replacement must be explicit.
- RoadRunner uses `type="roadrunner"`, a direct `<intracellular_dt>` and direct
  `<map>` children, matching the pinned PhysiCell 1.14.2 / Studio 2.48.0 sources
  linked in the audit. MaBoSS retains its own structure.
- Imported cell definitions resolve inheritance before applying child overrides.
  Export materializes the resolved phenotype; omitted child fields must never
  silently become template values. Full XML imports apply native implicit-default
  resets and clear omitted solvers. Merge edits preserve omitted values. IDs stay stable.
- Merge overlays specified fields, merges named collections, and preserves
  unmentioned state. Collection identities are cell/substrate names. Duplicate
  IDs are rejected instead of silently reassigned.
- Loading is transactional. Copy includes in-memory CSV rules and rebinds module
  references. Serialization normalizes an isolated copy.
- Substrate removal rejects active chemotaxis, rules, or intracellular mappings
  that reference the substrate. It removes dependent secretion/sensitivity
  entries when removal is otherwise valid.
- SBML files remain separate assets. The base package validates their structure
  and mapping references using the standard library; solver loading and model
  authoring use an optional `sbml` extra. No new reaction-description language.
- Initial-state export is the default. Exporting the current simulated state
  must be requested explicitly.
- The pinned PhysiCell addon ignores the XML intracellular timestep and has
  project-specific coupling requirements. Surface those limits in explicit
  compatibility diagnostics and documentation.

## Runtime release targets

Per the user's choice, target the latest published releases. Verified against
the official release endpoints on December 23, 2026:

| Component | Latest release | Release commit / locally tested version |
| --- | --- | --- |
| [PhysiCell](https://github.com/MathCancer/PhysiCell/releases/tag/1.14.2) | 1.14.2 | `dbd3499250141b27600e91e501c54c46f68f2763` |
| [PhysiCell Studio](https://github.com/PhysiCell-Tools/PhysiCell-Studio/releases/tag/2.48.0) | 2.48.0 | `50ba014ef6ec3f39e6e12493a0abe255298b2b30` |
| [libRoadRunner](https://github.com/sys-bio/roadrunner/releases/tag/v2.12.0) | 2.12.0 | Python package 2.12.0, tested locally |

The release-tagged PhysiCell RoadRunner addon and Studio SBML reader/writer
match the audited source contents exactly. The runtime limitations identified
in the audit therefore also apply to these latest published releases. Use the
release tags/commits above for reproducible runtime tests, and recheck release
availability before preparing publication. A development branch is not the
latest published release.

## Progress

- Milestones 1–5 implemented locally. The 23 audit regression methods now run
  in the normal suite and pass, without expected-failure markers.
- Added broader state/inheritance/merge tests and namespace-aware SBML checks,
  an unmodified pinned PhysiCell ODE settings fixture, and real solver tests.
- External review regressions raise the current base suite to 257 passing tests
  (one native-only module skipped), or 259 with libRoadRunner 2.12.0; both also
  pass 43 subtests on Python 3.13.13. The maintenance layer independently passes
  160 tests; the SBML layer passes 214 base / 216 with the solver.
- The native numerical check reproduces exponential decay and verifies that
  initial-state export and current simulated-state export remain distinct.
- Existing exact XML snapshots continue to pass. Strict MkDocs build and local
  source/wheel builds pass. An installed wheel was exercised outside the source
  checkout in a clean environment without native dependencies, including the
  console command, XML generation, and SBML file checks.
- CI now includes optional solver tests, the authoring example, strict docs,
  and a wheel smoke check outside the checkout. The original PR heads passed
  Python 3.8/3.12/3.14 and optional-solver/docs CI. Review-fix CI is recorded
  separately in the [review resolution](review-resolution-2026-12-23.md).
  The tag workflow now uses Ubuntu 24.04, with interpreter availability checked
  for every Python 3.8–3.12 entry; no publication or tag was used for testing.
- The compiled PhysiCell milestone now has a complete upstream `ode_energy`
  regression: Python constructs all 186 settings elements; two full one-thread
  runs match across all 359 output artifacts after wall-clock normalization,
  including 103 byte-identical MAT files and 1,680,964 numerical values.
  Unchanged ten-thread original repeats vary, so exact trajectory equivalence
  is limited to the deterministic pair. See the
  [recorded result and reproduction protocol](ode-energy-equivalence.md).
  The original report predates execution-time manifests and has unverified
  binary provenance; it remains historical. Fresh runs use manifests and
  schema-v2 reports with strict reuse validation. The fresh five-run benchmark
  now passes with all execution manifests validated and all 359 one-thread
  artifacts matching; see the review resolution for current evidence.
- Added an opt-in native runner and manual CI workflow for that five-run
  protocol. The new workflow has not been executed remotely.
- Milestone 6 remains for real Studio open/save/reopen, testing any new
  project-specific coupling beyond the pinned example, and settling the
  existing LICENSE additional terms/full-text discrepancy before release.
- Broader improvements intentionally remain future work: full SBML consistency
  and dimensional validation, automatic CSV generation for geometry helpers,
  and preservation of all unfamiliar non-intracellular XML extensions.
- The audit remains a historical record. Current test results and any remaining
  runtime checks will be recorded here as implementation proceeds.
