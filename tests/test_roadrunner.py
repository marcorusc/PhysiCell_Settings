"""RoadRunner XML contracts and SBML checks without native dependencies."""

import copy
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from physicell_config import PhysiCellConfig
from physicell_config.sbml import OptionalDependencyError, export_sbml, validate_sbml


SBML = '''<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">
<model id="toy"><listOfCompartments><compartment id="cell" size="1" constant="true"/></listOfCompartments>
<listOfSpecies>
<species id="S" compartment="cell" initialConcentration="1" boundaryCondition="false" hasOnlySubstanceUnits="false" constant="false"/>
<species id="Boundary" compartment="cell" initialConcentration="2" boundaryCondition="true" hasOnlySubstanceUnits="false" constant="false"/>
</listOfSpecies></model></sbml>'''


def config():
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('cell')
    cfg.cell_types.set_cycle_model('cell', 'live')
    cfg.cell_types.set_custom_data('cell', 'energy', 1)
    cfg.roadrunner.add_intracellular_model('cell', './config/model.xml')
    return cfg


def subtree(cfg):
    return ET.fromstring(cfg.generate_xml()).find(".//cell_definition[@name='cell']/phenotype/intracellular")


def semantic(element):
    return (element.tag, element.attrib, (element.text or '').strip(), [semantic(child) for child in element])




def test_mixed_backends_and_explicit_replacement():
    cfg = config()
    cfg.cell_types.add_cell_type('boolean')
    cfg.physiboss.add_intracellular_model('boolean', bnd_filename='model.bnd', cfg_filename='model.cfg')
    with pytest.raises(ValueError, match='different'):
        cfg.physiboss.add_intracellular_model('cell')
    with pytest.raises(ValueError, match='replace'):
        cfg.roadrunner.add_intracellular_model('boolean', 'new.xml')
    loaded = PhysiCellConfig.from_xml_string(cfg.generate_xml())
    assert loaded.intracellular.get_backends() == {'cell': 'roadrunner', 'boolean': 'maboss'}
    cfg.roadrunner.add_intracellular_model('boolean', 'new.xml', replace=True)
    assert cfg.get_summary()['physiboss_enabled'] is False
    with pytest.raises(ValueError, match='different'):
        cfg.physiboss.add_intracellular_input('boolean', 'oxygen', 'S')


def test_unknown_backend_and_roadrunner_extensions_are_preserved():
    cfg = config()
    root = ET.fromstring(cfg.generate_xml())
    model = root.find('.//intracellular')
    model.set('future_attribute', 'keep')
    ET.SubElement(model, 'future_setting', {'enabled': 'true'}).text = '42'
    loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding='unicode'))
    assert subtree(loaded).get('future_attribute') == 'keep'
    assert subtree(loaded).findtext('future_setting') == '42'
    model.set('type', 'future_solver')
    expected = semantic(model)
    loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding='unicode'))
    assert semantic(subtree(loaded)) == expected
    assert loaded.get_summary()['physiboss_enabled'] is False


def test_omitted_timestep_is_not_invented_on_import():
    cfg = config()
    root = ET.fromstring(cfg.generate_xml())
    model = root.find('.//intracellular')
    model.remove(model.find('intracellular_dt'))
    loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding='unicode'))
    assert subtree(loaded).find('intracellular_dt') is None


@pytest.mark.parametrize('value', [0, -1, float('nan'), float('inf'), True])
def test_invalid_timestep_is_rejected_before_mutation(value):
    cfg = config()
    before = cfg.generate_xml()
    with pytest.raises(ValueError):
        cfg.roadrunner.set_intracellular_dt('cell', value)
    assert cfg.generate_xml() == before










@pytest.mark.parametrize('document', ['<PhysiCell_settings/>', '<broken',
    '<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core"/>',
    SBML.replace('id="Boundary"', 'id="S"'), SBML.replace('compartment="cell"', 'compartment="missing"')])
def test_bad_sbml_is_reported(tmp_path, document):
    path = tmp_path / 'model.xml'
    path.write_text(document)
    assert validate_sbml(path).issues


def test_missing_file_and_missing_optional_dependency_are_distinct(tmp_path, monkeypatch):
    assert 'Cannot read' in validate_sbml(tmp_path / 'missing.xml').issues[0]
    path = tmp_path / 'model.xml'
    path.write_text(SBML)
    import physicell_config.sbml as sbml
    def missing(name):
        raise ImportError('no optional solver')
    monkeypatch.setattr(sbml.importlib, 'import_module', missing)
    assert validate_sbml(path).valid
    with pytest.raises(OptionalDependencyError, match='sbml'):
        validate_sbml(path, check_solver=True)






def test_pinned_physicell_ode_energy_settings_fixture():
    path = Path(__file__).parent / 'fixtures/physicell-1.14.2-ode-energy.xml'
    expected = ET.parse(path).find('.//intracellular')
    cfg = PhysiCellConfig.from_xml(path)
    for _ in range(2):
        actual = ET.fromstring(cfg.generate_xml()).find('.//intracellular')
        assert semantic(actual) == semantic(expected)
        assert len(actual.findall('map')) == 7
        assert cfg.get_summary()['physiboss_enabled'] is False
        cfg = PhysiCellConfig.from_xml_string(cfg.generate_xml())
