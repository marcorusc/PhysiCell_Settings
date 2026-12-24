"""Create a toy intracellular SBML asset with RoadRunner's native editing API.

Run: python examples/generate_sbml.py --output-dir /tmp/sbml-example
Requires the optional sbml extra. This demonstrates authoring and settings
generation, not a complete PhysiCell runtime project or coupling hooks.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from physicell_config import PhysiCellConfig
from physicell_config.sbml import new_sbml_model


def create_sbml_config(output_dir):
    model = new_sbml_model('toy_decay')
    model.addCompartment('cell', 1.0)
    model.addSpeciesConcentration('S', 'cell', 1.0)
    model.addParameter('k', 0.1)
    model.addReaction('decay', ['S'], [], 'k*S')

    config = PhysiCellConfig()
    config.substrates.add_substrate('oxygen')
    config.cell_types.add_cell_type('tumor')
    config.cell_types.set_cycle_model('tumor', 'live')
    config.cell_types.set_custom_data('tumor', 'intracellular_signal', 1.0)
    config.roadrunner.attach_model('tumor', model, './config/toy_decay.xml', project_dir=output_dir)
    config.roadrunner.add_custom_data_mapping('tumor', 'intracellular_signal', 'S')
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path('demo_output/sbml'))
    args = parser.parse_args()
    config = create_sbml_config(args.output_dir)
    issues = config.roadrunner.validate(project_dir=args.output_dir, check_solver=True)
    if issues:
        raise ValueError('; '.join(issues))
    settings = args.output_dir / 'PhysiCell_settings.xml'
    config.save_xml(settings)
    print('Saved ' + str(settings))
    for warning in config.roadrunner.compatibility_warnings():
        print(warning)


if __name__ == '__main__':
    main()
