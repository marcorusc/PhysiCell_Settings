"""Optional numerical checks with a real libRoadRunner installation."""

import math

import pytest

roadrunner = pytest.importorskip('roadrunner')

from physicell_config import PhysiCellConfig
from physicell_config.sbml import export_sbml, new_sbml_model, validate_sbml


def decay_model():
    model = new_sbml_model('decay')
    model.addCompartment('cell', 1.0)
    model.addSpeciesConcentration('S', 'cell', 1.0)
    model.addParameter('k', 0.1)
    model.addReaction('decay', ['S'], [], 'k*S')
    return model


def test_native_numerics_and_initial_vs_current_export(tmp_path):
    model = decay_model()
    result = model.simulate(0, 10, 11)
    assert result[-1, 1] == pytest.approx(math.exp(-1), rel=1e-5)
    initial = export_sbml(model, tmp_path / 'initial.xml')
    current = export_sbml(model, tmp_path / 'current.xml', current_state=True)
    assert roadrunner.RoadRunner(str(initial))['S'] == pytest.approx(1)
    assert roadrunner.RoadRunner(str(current))['S'] == pytest.approx(math.exp(-1), rel=1e-5)
    checked = validate_sbml(initial, ['S'], check_solver=True)
    assert checked.valid and checked.solver_checked
    assert checked.floating_species == ('S',)


def test_attach_export_reload_and_solver_validation(tmp_path):
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('cell')
    model = decay_model()
    path = cfg.roadrunner.attach_model('cell', model, './config/decay.xml', project_dir=tmp_path)
    cfg.roadrunner.add_phenotype_mapping('cell', 'mms', 'S')
    assert path.exists()
    cfg.save_xml(tmp_path / 'settings.xml')
    loaded = PhysiCellConfig.from_xml(tmp_path / 'settings.xml')
    assert loaded.roadrunner.validate(project_dir=tmp_path, check_solver=True) == []
    assert loaded.get_summary()['intracellular_backends'] == {'cell': 'roadrunner'}
