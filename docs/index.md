# PhysiCell Settings

Construct and edit PhysiCell and PhysiBoSS settings from Python. The base
installation uses only the standard library; optional SBML/LibRoadRunner
features are under development for the next release.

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
