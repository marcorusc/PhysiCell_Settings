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






def semantic(element):
    return (element.tag, element.attrib, (element.text or '').strip(), [semantic(child) for child in element])




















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






