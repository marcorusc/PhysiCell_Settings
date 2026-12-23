# Upstream ODE energy regression

The acceptance test reconstructs PhysiCell's
[`sample_projects_intracellular/ode/ode_energy`](https://github.com/MathCancer/PhysiCell/tree/dbd3499250141b27600e91e501c54c46f68f2763/sample_projects_intracellular/ode/ode_energy)
with PhysiCell Settings, then compares native simulations against the original.
It targets PhysiCell **1.14.2**, release commit
`dbd3499250141b27600e91e501c54c46f68f2763`, and the official Linux x86-64
libRoadRunner **2.12.0** SDK. Those are the latest published releases checked
on December 23, 2026. This is an opt-in integration test: the regular Python
suite does not download an SDK, compile PhysiCell, or launch simulations.

## Independent Python construction

Run `python examples/generate_ode_energy.py /tmp/ode-energy.xml` from the
repository root. The factory specifies every scientific value through Python;
it never imports the reference model with `from_xml()` or `load_xml()`.

`config.use_xml_layout(reference)` explicitly selects the reference's element
and attribute names, identifying attributes, and order. The layout contains no
text, unit values, or Boolean flag values. It omits extra generated defaults
to reproduce the original shape, and raises if required generated data is
missing. All scientific values still come from the Python configuration.
`config.use_xml_layout(None)` restores standard output. Explicit attribute
metadata, such as upstream's `type="double"` annotations, can be set with
`config.set_element_attributes(xpath, attributes)`.

The regular regression checks **all 186 elements**, including tags, complete
attribute dictionaries, values, and child order. Only comments, whitespace,
and equivalent numeric text spellings are normalized. A negative control
alters values and units in the layout source and confirms that these cannot
change the Python model. The upstream's inconsistent lactate initial-condition
unit label is intentionally retained; this test does not repair the model.

## Recorded result: December 23, 2026

**The deterministic comparison passes.** Both one-thread runs reach
1,440.01 minutes. All **103 MAT files are byte-identical**, covering
**1,680,964 numerical values** across the initial state, 49 scheduled saves,
and final state. All **359 output files** match after the narrow wall-clock
normalizations described below. No numerical tolerance is applied.

| Run | Threads | Initial cells | Final cells |
| --- | --- | --- | --- |
| Original settings | 10 | 144 | 145 |
| Python-built settings | 10 | 144 | 145 |
| Unchanged original repeat | 10 | 144 | 146 |
| Original settings, deterministic control | 1 | 144 | 144 |
| Python-built settings, deterministic control | 1 | 144 | 144 |

The ten-thread original/generated trajectories differ, and the original's
unchanged repeat also differs. The published sample is therefore not exactly
reproducible under this ten-thread execution. Matching final counts alone
would have missed those differences. No claim of ten-thread trajectory
equality or statistical ensemble equivalence is made.

The result establishes full settings reconstruction and deterministic native
trajectory equivalence for this sample with its original SBML asset and C++
coupling hooks. It does not reconstruct the SBML reaction network through the
Python editing API. The local one-thread runs overlapped in separate processes
and working directories; the reusable runner executes sequentially. Wall times
are not a performance benchmark.

The [machine-readable report](ode-energy-result-2026-12-23.json) contains
version information, checksums observed when the historical report was assembled, completion
checks, intracellular ranges confirming model evolution, and each comparison.
Those historical runs predate execution-time manifests: their binary/source
provenance is unverified, and their recorded checksums cannot retrospectively
attest which binaries produced the outputs. The file is preserved as historical
evidence and is not a schema-v2 verified-reuse result.
Raw outputs and simulation logs from this local run are retained under
`/tmp/physicell-settings-ode-equivalence/runs/`. These temporary files are not
included in the package. The manual CI workflow has not been run remotely.

## Fresh manifested result: December 23, 2026

The [schema-v2 rerun report](ode-energy-result-2026-12-23-reviewed.json) passes
with all five execution manifests validated. The full one-thread pair again
matches all 359 artifacts, including 103 byte-identical MAT files and 1,680,964
numerical values. Both controls reach 1,440.01 minutes and finish with 144 cells.
The ten-thread original/generated runs finish with 144/145 cells; the unchanged
repeat finishes with 144. Both ten-thread trajectory comparisons differ.

These are fresh runs using the unchanged prebuilt executable and SDK, with
execution-time manifests; the older report above remains historical. The
one-thread controls overlapped in separate processes/work directories while
the ten-thread runs ran sequentially. Final --reuse-runs verification validates
all manifests and inventories before comparison. It reports observed source
content, not proof that an archive or binary was built from the expected Git
revision. See the [review resolution](review-resolution-2026-12-23.md) for exact
code commits, orchestration details and evidence boundaries.

## Native protocol

The runner uses one prebuilt executable for every run. Its C++ hooks, SBML,
and other configuration assets remain unchanged. The full 1,440-minute duration,
seed 0, mesh, timesteps, initial populations, ODE rates, and output intervals
are retained. Five runs distinguish export differences from runtime variability:

1. Original settings, original 10 OpenMP threads.
2. Python-built settings, original 10 threads.
3. Original settings again, unchanged, as a repeat control.
4. Original settings with one OpenMP thread.
5. Python-built settings with one OpenMP thread.

The one-thread pair changes only the thread count in both configurations. It
tests reproducible trajectory equality without claiming that a one-thread
trajectory equals a ten-thread trajectory. The unchanged ten-thread repeat
reveals whether that upstream configuration reproduces its own trajectory.

Each run must reach 1,440 minutes, save all 49 scheduled time points, and
record seed 0. The upstream loop actually ends at 1,440.01 minutes. A zero
process exit code alone is insufficient. All files under `output/` are checked:
all MAT-v4 cell fields, extracellular concentrations, mesh values, XML metadata,
graphs, SVG geometry and colors, and auxiliary text files. Initial, intermediate,
and final states are included. Numerical comparisons have **zero tolerance**.
Non-finite values and truncated matrices fail validation.

Only execution timestamps and elapsed wall time are excluded: MultiCellDS
`metadata/current_runtime`, `created`, `last_modified`, and the SVG runtime
footer. Simulated time, cell counts, positions, molecular state, and simulation
parameters are compared. Comparator regressions deliberately change a matrix
value, simulated time, cell geometry, or remove an output, and must fail.

## Reproduction

Use an isolated archive or checkout of the pinned release. Keep the original
checkout untouched. Download and extract the
[official 2.12.0 SDK](https://github.com/sys-bio/roadrunner/releases/tag/v2.12.0)
(`roadrunner-2.12.0-manylinux_2_28-x86_64-Release.zip`). For that SDK's directory
layout, the unmodified PhysiCell includes require an `include/rr/C` symlink
pointing to `.` inside the SDK. Link the SDK root at
`addons/libRoadrunner/roadrunner` in the isolated PhysiCell tree, then build:

```bash
make ode-energy-sample
make -j4 LIBRR_LIBS=/absolute/path/to/sdk/lib64
```

The recorded local build uses g++ 15.2.0 and upstream flags
`-march=native -O3 -fomit-frame-pointer -fopenmp -m64 -std=c++11 -D ADDON_ROADRUNNER`
on Linux x86-64 / WSL2. No C++ or SBML modifications are needed for this build.
From the PhysiCell Settings repository, use a fresh work directory:

```bash
python audit/verify_ode_energy.py \
  --physicell-source /absolute/path/to/PhysiCell-1.14.2 \
  --executable /absolute/path/to/PhysiCell-1.14.2/ode_energy \
  --sdk-lib-dir /absolute/path/to/sdk/lib64 \
  --work-dir /tmp/ode-energy-check \
  --report /tmp/ode-energy-check/report.json
```

Runs execute sequentially. Existing run directories are never overwritten.
Use `--reuse-runs` only for runs with execution-time manifests. Schema-v2
reports embed each run's schema-v1 `run-manifest.json`: UUID, absolute run
directory, start/end UTC times, status, thread count, settings/asset inventory,
source inventory, executable and SDK-library hashes, runtime versions,
completion summary, and output inventory (file sizes and SHA-256). Manifests
are written before execution and marked complete only after completion checks.
Reuse validates all identities and inventories, including the current runner
and package sources, before comparison. Changed inputs/outputs, copied run
directories, failed/partial runs, and missing manifests are rejected. Legacy
runs must be rerun in a fresh directory; no manifests are invented for them.

`expected_release_commit` identifies the intended release. The separate
`source_identity` inventories observed source content; archives have no
verified Git revision (`release_revision_verified=false`). An observed Git
HEAD, when present, is context, not proof of a clean tree or reproducible build.
Execution provenance establishes the files observed by the runner and assumes
they are not maliciously replaced while the process is running.

The `Native ODE energy regression` GitHub Actions workflow provides the same
five-run protocol through manual `workflow_dispatch`. It pins and checks the
SDK download, builds the released example, and uploads settings, logs, execution manifests, and the
comparison report. Defining that workflow does not run it; remote execution
must be triggered separately.

This check exercises this example's actual C++ coupling. It does not establish
automatic coupling for arbitrary new SBML models or replace Studio GUI testing.

## Acceptance decision

After all five runs pass completion and integrity checks, deterministic success
requires equality of the one-thread pair alone. Parallel comparisons are
reported separately. If the ten-thread original/generated pair differs while
the unchanged repeat matches exactly, the report flags the discrepancy for
investigation without changing the deterministic verdict. A differing repeat
records observed parallel variability. Missing, malformed, non-finite or
incomplete runs fail independently of trajectory comparisons.
