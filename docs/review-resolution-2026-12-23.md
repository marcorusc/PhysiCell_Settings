# External PR review resolution — December 23, 2026

The supplied agent brief was treated as review evidence. All listed defect
classes were reproduced against the reviewed heads and checked against the
PhysiCell 1.14.2 reader; the brief did not authorize a release, license change
or documentation deployment. Existing published commits are preserved.

## Findings and focused fixes

| Finding | Layer / commit | Reproduction, fix and regression |
| --- | --- | --- |
| 8.1 | #8 `c8a6898` | Child-before-parent imports inherited incorrect defaults or retained omitted solvers. `cell_types.py` now distinguishes full definitions from existing-cell edits, resolves default by name or ID, applies native resets, clears omitted solvers, and rejects ambiguous defaults. `options.py` retains an explicit legacy flag without injecting it. `test_review_integrity.py` covers default/base, absent/false/true legacy option, explicit/implicit inheritance, nested children, MaBoSS partial settings and parent isolation. Existing cycle tests remain green. |
| 8.2 | #8 `e6b5cc5` | A single uptake field discarded the remaining secretion record. Overlay complete existing/inherited/default records; regression covers explicit zero, new substrate, child and merge edits, stable export and reload. |
| 8.3 | #8 `d6edaf5` | Named target patches discarded other rates. Overlay interactions, transformations, affinities and sensitivities; remove template placeholders only from fresh structures. Parameterized tests cover all six collections, inherited children and two round trips. Full interaction blocks use native scalar initialization; partial existing-cell edits preserve omitted scalars. |
| 8.4 | #8 `8e1590d` | Merging B before retained A without IDs collided at ID 0. Both loaders reserve retained IDs first. Tests cover both orders, cells/substrates, IDs 0/42 and transactional negative/duplicate rejection. |
| 8.5 | #8 `b04adaa` | Removal ignored PhysiBoSS output dependencies. Check all four exact substrate behaviors before mutation; tests verify XML/rules preservation and cleanup after unmapping, with oxygen2 control. |
| 9.1 | #9 `6308592` | All four underscore-containing secretion tokens could abort initialization or target the suffix substrate. Authoring rejects them with requested/native names; imports preserve XML and validation/CLI diagnose it. Tests include both substrate-name combinations, simple tokens and direct substrate mappings. |
| 9.2 | #9 `5700c91` | A child map discarded unrelated inherited maps. Overlay by category and target with deterministic order, independent copies and extension attributes. Tests cover inherited filename/timestep/extensions, cross-category names, repeated imports, merge edits, incoming duplicates and malformed maps. |
| 9.3 | #9 `ff59d90` | Mixed backends were representable without a native inheritance warning. Dispatcher warnings cover configured parents and the implicit default in emitted XML. Tests cover both backend directions, explicit/default parents, CLI, same-backend and model-free-default controls. Native dispatch with both addons remains unverified. |
| 9.4 | #9 `9dcca59` | Phenotype maps did not block removal; repeated MaBoSS attachment silently discarded state. Guard exact direct/all-four phenotype references and require replace=True for existing models. Tests cover atomic rejection, cleanup, both same/cross-backend replacement directions and preserved MaBoSS maps/mutations/initials/assets/settings. Template tests remain green; migration is documented in SBML.md. |
| 10.1 | #10 `a2054e4` | Layout selection chose the first Boolean-node match for a different PhysiCell target. Include physicell_name in identity. Tests cover input/output endpoints, reversed order, distinct values, missing targets and disabling layout. The complete 186-element fixture and text/unit negative controls pass. |
| 10.2 | #10 `1ac8cf0` | Reuse could attribute old outputs to currently supplied binaries. Execution-time manifests bind run directory, settings/assets, source inventory, binaries/libraries, versions, threads, completion and output inventory. Reuse rejects missing/mismatched manifests. Synthetic tests cover valid reuse and binary/library/asset/source/output/directory/thread changes, partial runs and absent manifests. Historical JSON is unchanged and explicitly unverified. Manual CI uploads manifests. |
| 10.3 | #10 `2f80fed`, `1ac8cf0` | Parallel outcomes incorrectly affected deterministic acceptance. Pure decision-table tests and runner exit/JSON tests cover every combination; one-thread equality decides success after required-run checks. Unexpected parallel-only discrepancies are flagged. Failure reports replace stale success reports. Strict comparator negative controls remain green. |
| R1 | #8 `cf27718` | Tag tests still selected an image without Python 3.8/3.9 builds. Pin that job to Ubuntu 24.04; all 3.8–3.12 matrix entries were checked in the official actions/python-versions manifest. Build and publish stages, credentials and tag trigger are unchanged. No tag/upload was used for verification. |
| R2 | #10 documentation follow-up | Consolidate Unreleased notes, explain native import/merge semantics, replacement migration, runtime hazards and evidence provenance. Metadata remains 0.6.3; 0.7.0 is a proposal. Studio and license decisions remain pending below. |

## Local checks

Python 3.13.13, separate archive checkouts of each updated layer:

| Layer | Without optional solver | With libRoadRunner 2.12.0 |
| --- | --- | --- |
| #8 | 160 passed, 43 subtests, no failures/skips | Not needed for this layer |
| #9 | 214 passed, 1 native-only module skipped, 43 subtests | 216 passed, 43 subtests, no failures/skips |
| #10 | 257 passed, 1 native-only module skipped, 43 subtests | 259 passed, 43 subtests, no failures/skips |

The original audit reproducer passes 22 checks on #8. These local counts are
independent of historical CI counts in the supplied report.

Source/wheel builds pass for all layers. Twine accepts all three built source
and wheel distributions. The #10 wheel installs with --no-deps into a fresh
environment; outside the checkout, version consistency, console validation and
RoadRunner filename/XML generation pass with no solver installed. The real
SBML authoring example and CLI file/solver checks pass; a missing asset returns
exit 1 with a file diagnostic. Strict MkDocs builds pass locally. All Python
files parse with Python 3.8 grammar; actual runtime matrix checks belong to CI.

The real CLI also rejects the old manifest-free runs and rejects the fresh set
while required runs are incomplete, returning exit 1 and explicit failure JSON.

## Fresh native verification

[Schema-v2 report with all five execution manifests](ode-energy-result-2026-12-23-reviewed.json)
passes. All five runs reach 1,440.01 minutes with 49 saved time points, 144
initial cells, unchanged sample assets and the requested thread counts.
The one-thread pair matches all 359 artifacts after the documented wall-clock
normalization: 103 byte-identical MAT files and 1,680,964 numerical values,
with zero tolerance. Both one-thread runs finish with 144 cells.

| Run | Threads | Final cells |
| --- | --- | --- |
| Original | 10 | 144 |
| Generated | 10 | 145 |
| Unchanged original repeat | 10 | 144 |
| Original control | 1 | 144 |
| Generated control | 1 | 144 |

The original/generated ten-thread pair differs in 154 artifacts; the unchanged
repeat differs in 148. Equal final populations in the original and repeat do
not establish equal trajectories. Deterministic acceptance passes; parallel
variability is reported separately, without a claim of ensemble equivalence.

Raw runs remain at /tmp/physicell-settings-reviewed-native/runs. The one-thread
controls ran in separate processes/work directories overlapping the three
sequential ten-thread runs. After completion, the CLI used --reuse-runs to
validate every execution manifest and assemble the final report (exit 0).
The initial sequential driver stopped when it encountered these deliberately
pre-created control directories; no simulation was overwritten or skipped.

The scientific package/runner code is commit 1ac8cf0. Some execution metadata
names the later documentation-only commit 97510b9; all five manifests contain
the same package-source hashes. The expected PhysiCell release revision is
recorded separately from the observed archive content inventory; archive Git
revision/build provenance is not asserted. The executable and SDK-library
hashes were recorded at execution and validated at reuse. This fresh evidence
is distinct from the unchanged, manifest-free historical report.

## Remote CI

Updated heads passed routine GitHub Actions checks:

| Layer | Head | Result |
| --- | --- | --- |
| #8 | cf27718 | [Run 51256556373](https://github.com/marcorusc/PhysiCell_Settings/actions/runs/51256556373): Python 3.8/3.12/3.14 tests, builds and installed wheel pass. Python 3.8 log reports 160 passed. |
| #9 | 9dcca59 | [Run 51256559525](https://github.com/marcorusc/PhysiCell_Settings/actions/runs/51256559525): the same base matrix plus optional solver/docs pass. Python 3.8: 214 passed, 1 skipped; solver job: 216 passed and 43 subtests. |
| #10 | 97510b9 | [Run 51256557496](https://github.com/marcorusc/PhysiCell_Settings/actions/runs/51256557496): the same base matrix plus optional solver/docs pass. Python 3.8: 257 passed, 1 skipped; solver job: 259 passed and 43 subtests. |

These are PR runs, not the tag publication workflow or manual native workflow.
Any subsequent documentation-only head requires its own green checks before
merging. The deployed documentation site has not been updated by this work;
verify it after the normal authorized documentation deployment.

## Remaining boundaries and release decision

- Studio 2.48.0 GUI open/save/reopen remains pending. The available environment
  has no PyQt5. XML/source checks do not establish GUI preservation.
- The manual native GitHub workflow has not run remotely; it is not yet on the
  default branch. Routine PR CI does not execute five full native simulations.
- LICENSE is a short GPL notice with citation/commercial/network additional
  terms; setup/runtime metadata identify GPLv3. The maintainer must choose and
  reconcile the intended terms/full text. No legal terms were changed.
- No release version bump, tag, upload, merge or documentation deployment was
  performed. Do not republish 0.6.3. Align all metadata and release notes only
  when preparing an authorized release.
- XML support does not remove the pinned addon's ignored timestep, hardcoded
  uptake index, underscore-token parser or project-specific C++ coupling limits.

Merge recommendation: review and merge #8 first, then #9, then #10 once its
final documentation/evidence head has green CI. All verified technical findings
are fixed; the fresh native comparison passes. Keep all PRs as drafts until
maintainer review. Release verdict: hold for the license decision and Studio
open/save/reopen check; documentation deployment remains a normal release task.
