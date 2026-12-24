# ODE energy example

Construct PhysiCell's released
[`ode_energy` example](https://github.com/MathCancer/PhysiCell/tree/dbd3499250141b27600e91e501c54c46f68f2763/sample_projects_intracellular/ode/ode_energy)
through Python and compare its native simulation with the original settings.
The compatibility target is PhysiCell **1.14.2** with the Linux x86-64
libRoadRunner **2.12.0** SDK. The original SBML asset and project-specific C++
coupling are required separately.

## Generate settings

From the repository root:

```bash
python examples/generate_ode_energy.py /path/to/project/config/PhysiCell_settings.xml
```

Copy the upstream example's other configuration assets into the project's
`config/` directory, including `Toy_Metabolic_Model.xml`. The generated settings
refer to `./config/Toy_Metabolic_Model.xml`, relative to the project directory.
Keep the complete project folder when opening or moving the example.

The factory sets every scientific value through the Python API. It does not
import the reference model's values. The regression checks all 186 XML elements,
including attributes, units, values and child order; equivalent numeric text
spellings, comments and formatting are ignored.

`config.use_xml_layout(reference)` selects element/attribute names, identities
and order. It does not supply text, unit values or Boolean flags. Missing
configured data raises an error. `config.use_xml_layout(None)` restores the
standard output. The final XML must still place the native default cell first,
and a layout cannot remove a child RoadRunner override if that would substitute
a different inherited species. Such layouts raise an actionable error. Other
intentional filtering remains supported. Use
`config.set_element_attributes(xpath, attributes)` to set explicit metadata.

## Check in Studio

Open the generated settings in Studio, inspect the intracellular backend,
SBML filename, timestep, mappings, cell identities and units, then save to a
new file and reopen it. Successful opening checks the reader; save/reopen also
checks that Studio preserves the configuration. Simulation behavior requires
a compatible executable and the example's C++ coupling.

## Native simulation regression

Use an isolated checkout or archive of PhysiCell release commit
`dbd3499250141b27600e91e501c54c46f68f2763` and the
[official RoadRunner 2.12.0 SDK](https://github.com/sys-bio/roadrunner/releases/tag/v2.12.0).
For that SDK's layout, create `include/rr/C` as a symlink to `.` inside the SDK,
and link its root at `addons/libRoadrunner/roadrunner` in the PhysiCell tree.
Build the unchanged example from that tree:

```bash
make ode-energy-sample
make -j4 LIBRR_LIBS=/absolute/path/to/sdk/lib64
```

Run the regression from the PhysiCell Settings repository with a fresh work
directory:

```bash
python audit/verify_ode_energy.py \
  --physicell-source /absolute/path/to/PhysiCell-1.14.2 \
  --executable /absolute/path/to/PhysiCell-1.14.2/ode_energy \
  --sdk-lib-dir /absolute/path/to/sdk/lib64 \
  --work-dir /tmp/ode-energy-check \
  --report /tmp/ode-energy-check/result.json
```

Five full 1,440-minute runs compare the original settings, generated settings,
an unchanged original repeat, and a one-thread original/generated pair.
Original settings use ten OpenMP threads. The deterministic controls change
only the thread count. Existing run directories are never overwritten.

The five roles must have distinct resolved run directories and distinct execution
IDs. Aliasing a directory or reusing an execution identity fails verification,
even when the output bytes match. Each run must reach the final time, save all 49 scheduled time points and
record seed 0. Every output artifact is compared, including MAT-v4 cell fields,
extracellular concentrations, mesh values, XML metadata, graphs, SVG geometry
and auxiliary text. Numerical comparison has zero tolerance. Missing artifacts,
truncated matrices and non-finite states fail validation.

Only wall-clock metadata is excluded: MultiCellDS `current_runtime`, `created`
and `last_modified`, and the SVG elapsed-time footer. Simulated time, geometry
and molecular state remain part of the comparison.

Deterministic success requires equality of the one-thread pair after all five
runs pass completeness and integrity checks. Ten-thread comparisons are
reported separately because unchanged multithreaded runs can vary. If the
original/generated ten-thread pair differs while the unchanged repeat matches,
the result flags that discrepancy for investigation.

## Reuse and provenance

The runner writes `run-manifest.json` before each simulation, then marks it
complete after validation. Manifests bind the run directory, UUID, timestamps,
settings/assets, observed source content, executable and SDK-library hashes,
versions, thread count, completion summary and output inventory.

Use `--reuse-runs` only for completed runs with execution-time manifests.
Changed inputs/outputs, copied run directories, missing manifests and partial
runs are rejected. Schema-v2 comparison results embed the schema-v1 manifests.
`expected_release_commit` identifies the intended release; the separate source
inventory records observed content. An archive or observed Git HEAD does not
prove a clean tree or reproducible build.

The manual `Native ODE energy regression` GitHub Actions workflow implements
this protocol and uploads its generated results, manifests, settings and logs
as CI artifacts. These generated files are not repository documentation.

The example validates its original SBML and C++ coupling. It does not establish
automatic coupling for arbitrary SBML models; see the
[RoadRunner compatibility boundaries](SBML.md#runtime-compatibility-boundaries).
