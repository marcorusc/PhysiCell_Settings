# PhysiCell Settings

Construct and edit PhysiCell and PhysiBoSS settings from Python. The base
installation uses only the standard library; optional SBML/LibRoadRunner
features are implemented on the unreleased review branches. Published package
and runtime metadata remain at 0.6.3; 0.7.0 is only a proposed next version.

```python
from physicell_config import PhysiCellConfig

config = PhysiCellConfig()
config.substrates.add_substrate("oxygen")
config.cell_types.add_cell_type("tumor")
config.cell_types.set_cycle_model("tumor", "live")
config.save_xml("PhysiCell_settings.xml")
```

Start with the [public API guide](API.md) and [advanced features](AdvancedFeatures.md).
For SBML see [RoadRunner configuration and authoring](SBML.md). The
[generated API reference](api_reference.md) lists the current interfaces.

The [implementation plan](implementation-plan.md) records completed development
work and remaining native interoperability checks. The
[December 2026 audit](audit-2026-12-23.md) is the historical baseline.

See the [external review resolution](review-resolution-2026-12-23.md) for verified
fixes and current checks. Routine PR CI and local native evidence are separate:
the manual native workflow has not run remotely. Studio 2.48.0 open/save/reopen
and the maintainer's license decision remain release prerequisites.
