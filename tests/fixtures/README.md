# Compatibility fixtures

`physicell-1.14.2-ode-energy.xml` is the unmodified settings file from
[PhysiCell's ode_energy sample](https://github.com/MathCancer/PhysiCell/blob/69a23dbe7eaac4f41dc9548ad85072eff7921a03/sample_projects_intracellular/ode/ode_energy/config/PhysiCell_settings.xml),
at audited commit `69a23dbe7eaac4f41dc9548ad85072eff7921a03` (version 1.14.2).
Its contents also match the latest published release tag `1.14.2`, commit
`dbd3499250141b27600e91e501c54c46f68f2763`, checked on December 23, 2026.
It exercises the seven direct RoadRunner mapping entries, SBML asset reference,
and Studio-style timestep. The complete reconstruction test checks all 186
elements, their order, all attributes, and all values. The external SBML asset
is not included here. The opt-in native runner uses the unmodified SBML and C++
from a separate upstream source checkout to execute the complete example;
see `audit/verify_ode_energy.py`.

The upstream source and its license are available in the linked PhysiCell
repository. Synthetic SBML fixtures are declared inside the relevant tests.
