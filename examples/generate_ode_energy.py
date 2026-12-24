"""Recreate PhysiCell 1.14.2's complete ODE energy settings through Python.

All scientific values below are explicit; no model is imported. The optional
reference layout selects the upstream element/attribute shape and ordering,
without copying text, units, flags, or other scientific values from it.
The SBML asset and C++ coupling code remain the unmodified upstream files.
"""

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from physicell_config import PhysiCellConfig


REFERENCE = Path(__file__).resolve().parents[1] / 'tests/fixtures/physicell-1.14.2-ode-energy.xml'


def create_ode_energy_config(layout=REFERENCE):
    config = PhysiCellConfig()
    config.domain.set_bounds(-500, 500, -500, 500, -10, 10)
    config.domain.set_mesh(20, 20, 20)
    config.domain.set_2D(True)
    config.options.set_max_time(1440)
    config.options.set_time_steps(dt_diffusion=0.01, dt_mechanics=0.1, dt_phenotype=6)
    config.options.set_parallel_threads(10)
    config.options.set_legacy_random_points(False)
    config.options.set_virtual_wall(True)
    config.options.set_automated_spring_adhesions(False)
    config.save_options.set_output_folder('output')
    config.save_options.set_full_data_options(interval=30, enable=True)
    config.save_options.set_svg_options(interval=30, enable=True)
    config.save_options.set_legacy_data(False)

    for name, diffusion, initial, units, initial_units in (
            ('oxygen', 100, 38, 'mmHg', 'mmHg'), ('glucose', 300, 50, 'mM', 'mM'),
            ('lactate', 300, 0, 'mM', 'mmHg')):
        # Retain the original's initial_condition unit labels, even where they
        # differ from its Dirichlet labels. This test does not repair the model.
        config.substrates.add_substrate(name, diffusion_coefficient=diffusion,
            decay_rate=0, initial_condition=initial, dirichlet_enabled=False,
            dirichlet_value=0, units=units, initial_units=initial_units, dirichlet_units=units)
    config.substrates.set_calculate_gradients(False)
    config.substrates.set_track_internalized_substrates(True)

    cells = config.cell_types
    cells.add_cell_type('default')
    cells.set_cycle_model('default', 'live')
    cells.set_cycle_transition_rate('default', 0, 0, 0, fixed_duration=False)
    for death in ('apoptosis', 'necrosis'):
        cells.set_death_rate('default', death, 0)
    cells.set_death_phase_transition_rates('default', 'apoptosis', [
        dict(start_index=0, end_index=1, rate=0, fixed_duration=True)])
    cells.set_death_phase_transition_rates('default', 'necrosis', [
        dict(start_index=0, end_index=1, rate=0, fixed_duration=False),
        dict(start_index=1, end_index=2, rate=0, fixed_duration=False)])
    cells.set_death_parameters('default', 'apoptosis', unlysed_fluid_change_rate=0.05,
        lysed_fluid_change_rate=0, cytoplasmic_biomass_change_rate=1.66667e-2,
        nuclear_biomass_change_rate=5.83333e-3, calcification_rate=0, relative_rupture_volume=2)
    cells.set_death_parameters('default', 'necrosis', unlysed_fluid_change_rate=1.11667e-2,
        lysed_fluid_change_rate=8.33333e-4, cytoplasmic_biomass_change_rate=5.33333e-5,
        nuclear_biomass_change_rate=2.16667e-3, calcification_rate=0, relative_rupture_volume=2)
    cells.set_volume_parameters('default', total=2494, fluid_fraction=0.75, nuclear=540)
    phenotype = cells.cell_types['default']['phenotype']
    phenotype['volume'].update(fluid_change_rate=0.05, cytoplasmic_biomass_change_rate=0.0045,
        nuclear_biomass_change_rate=0.0055, calcified_fraction=0, calcification_rate=0,
        relative_rupture_volume=2)
    cells.set_mechanics_parameters('default', cell_cell_adhesion_strength=0.4,
        cell_cell_repulsion_strength=10, relative_maximum_adhesion_distance=1.25,
        cell_BM_adhesion_strength=4, cell_BM_repulsion_strength=10,
        attachment_elastic_constant=0.01, attachment_rate=0, detachment_rate=0)
    cells.set_cell_adhesion_affinities('default', {'default': 1})
    phenotype['mechanics']['options'] = {
        'set_relative_equilibrium_distance': dict(enabled=False, value=1.8),
        'set_absolute_equilibrium_distance': dict(enabled=False, value=15.12)}
    cells.set_motility('default', speed=0, persistence_time=0.1, migration_bias=0.9, enabled=True)
    phenotype['motility']['use_2D'] = True
    cells.set_chemotaxis('default', 'oxygen', enabled=False, direction=1)
    for name, target, uptake in (('oxygen', 0, 0.005), ('glucose', 0, 0.001), ('lactate', 10, 0)):
        cells.add_secretion('default', name, secretion_rate=0, secretion_target=target,
                            uptake_rate=uptake, net_export_rate=0)
    phenotype['cell_interactions']['legacy_parameters'] = dict(dead_phagocytosis_rate=0, damage_rate=1)
    for field in ('live_phagocytosis_rates', 'attack_rates', 'fusion_rates'):
        phenotype['cell_interactions'][field] = {'default': 0}
    cells.set_transformation_rate('default', 'default', 0)
    phenotype['molecular'] = ET.Element('molecular')

    config.roadrunner.add_intracellular_model('default', './config/Toy_Metabolic_Model.xml', 0.01)
    for name, species in (('oxygen', 'Oxygen'), ('lactate', 'Lactate'), ('glucose', 'Glucose')):
        config.roadrunner.add_substrate_mapping('default', name, species)
    for token, species in (('da', 'apoptosis_rate'), ('mms', 'migration_speed'),
                           ('ssr_lactate', 'Lac_Secretion_Rate'), ('ctr_0_0', 'Transition_Rate')):
        config.roadrunner.add_phenotype_mapping('default', token, species)
    cells.clear_custom_data('default')
    for name, units in (('intra_oxy', 'mmHg'), ('intra_glu', 'mM'),
                         ('intra_lac', 'mM'), ('intra_energy', 'dimensionless')):
        cells.set_custom_data('default', name, 0, units=units)
    config.initial_conditions.add_csv_file('cells.csv', './config', enabled=False)
    config.cell_rules.add_ruleset('default', './config', 'cell_rules.csv', enabled=False)
    config.user_parameters.clear()
    for name, value, units, kind in (
        ('random_seed', 0, 'dimensionless', 'int'),
        ('initial_internal_oxygen', 0.8, 'mmHg', 'double'),
        ('initial_internal_glucose', 15, 'mM', 'double'),
        ('initial_internal_lactate', 0, 'mM', 'double'),
        ('initial_energy', 450, 'dimensionless', 'double')):
        config.add_user_parameter(name, value, units, parameter_type=kind)
    for tag in ('attachment_elastic_constant', 'attachment_rate', 'detachment_rate'):
        config.set_element_attributes('.//mechanics/' + tag, {'type': 'double'})
    if layout is not None:
        config.use_xml_layout(layout)
    return config


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?', default=Path('demo_output/ode_energy.xml'))
    args = parser.parse_args()
    create_ode_energy_config().save_xml(args.output)
    print('Saved ' + str(args.output))
