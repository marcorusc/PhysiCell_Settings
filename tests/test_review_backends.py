"""Native addon compatibility regressions from external review."""
import copy
import xml.etree.ElementTree as ET

import pytest

from physicell_config import PhysiCellConfig
from physicell_config.test_config import main


def config():
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('default')
    cfg.cell_types.add_cell_type('cell')
    cfg.roadrunner.add_intracellular_model('cell', 'model.xml')
    return cfg


@pytest.mark.parametrize('prefix', ['ssr', 'ssd', 'ser', 'sur'])
@pytest.mark.parametrize('with_suffix', [False, True])
def test_native_underscore_token_rejected_but_import_preserved(prefix, with_suffix, tmp_path, capsys):
    cfg = config()
    cfg.substrates.add_substrate('growth_factor')
    if with_suffix:
        cfg.substrates.add_substrate('factor')
    token = prefix + '_growth_factor'
    with pytest.raises(ValueError, match='factor'):
        cfg.roadrunner.add_phenotype_mapping('cell', token, 'S')
    cfg.roadrunner.add_phenotype_mapping('cell', 'ssr_oxygen', 'S')
    cfg.roadrunner.add_substrate_mapping('cell', 'growth_factor', 'S')
    assert cfg.validate() == []
    model = cfg.cell_types.cell_types['cell']['phenotype']['intracellular']
    model['maps'].append({'PC_phenotype': token, 'sbml_species': 'S'})
    loaded = PhysiCellConfig.from_xml_string(cfg.generate_xml())
    issues = loaded.validate()
    assert any(all(text in issue for text in ('cell', token, 'growth_factor', "'factor'", '1.14.2')) for issue in issues)
    assert loaded.cell_types.cell_types['cell']['phenotype']['intracellular']['maps'][-1]['PC_phenotype'] == token
    path = tmp_path / 'settings.xml'
    path.write_text(loaded.generate_xml())
    assert main([str(path)]) == 1
    assert token in capsys.readouterr().err


@pytest.mark.parametrize('partial', [False, True])
def test_roadrunner_maps_overlay_by_category_and_target(partial):
    cfg = PhysiCellConfig.from_xml_string('''<PhysiCell_settings><cell_definitions>
      <cell_definition name="default" ID="0"/>
      <cell_definition name="parent" ID="1"><phenotype><intracellular type="roadrunner" extension="keep">
        <sbml_filename>model.xml</sbml_filename><intracellular_dt>3</intracellular_dt>
        <map PC_phenotype="mms" sbml_species="SpeedOld" extra="keep"/>
        <map PC_phenotype="mpt" sbml_species="Persistence"/>
        <map PC_custom_data="mms" sbml_species="Custom"/>
        <extension>value</extension>
      </intracellular></phenotype><custom_data><mms>1</mms></custom_data></cell_definition>
    </cell_definitions></PhysiCell_settings>''')
    name = 'parent' if partial else 'child'
    attr = '' if partial else ' parent_type="parent"'
    before = copy.deepcopy(cfg.cell_types.cell_types['parent'])
    cfg.load_xml_string('''<PhysiCell_settings><cell_definitions><cell_definition name="%s"%s><phenotype>
      <intracellular type="roadrunner"><map PC_phenotype="mms" sbml_species="SpeedNew"/></intracellular>
      </phenotype></cell_definition></cell_definitions></PhysiCell_settings>''' % (name, attr), merge=True)
    model = cfg.cell_types.cell_types[name]['phenotype']['intracellular']
    assert model['maps'] == [dict(PC_phenotype='mms', sbml_species='SpeedNew', extra='keep'),
                            dict(PC_phenotype='mpt', sbml_species='Persistence'),
                            dict(PC_custom_data='mms', sbml_species='Custom')]
    assert model['sbml_filename'] == 'model.xml'
    assert model['intracellular_dt'] == 3
    assert model['extra_xml'][0].text == 'value'
    for _ in range(2):
        cfg = PhysiCellConfig.from_xml_string(cfg.generate_xml())
        assert cfg.cell_types.cell_types[name]['phenotype']['intracellular']['maps'] == model['maps']
    if not partial:
        assert cfg.cell_types.cell_types['parent']['phenotype']['intracellular']['maps'] == before['phenotype']['intracellular']['maps']


def test_incoming_duplicate_and_malformed_maps_retained_for_diagnostics():
    cfg = config()
    cfg.roadrunner.add_phenotype_mapping('cell', 'mms', 'Old')
    cfg.load_xml_string('''<PhysiCell_settings><cell_definitions><cell_definition name="cell"><phenotype>
      <intracellular type="roadrunner"><map PC_phenotype="mms" sbml_species="New"/>
      <map PC_phenotype="mms" sbml_species="Duplicate"/><map sbml_species="Malformed"/>
      </intracellular></phenotype></cell_definition></cell_definitions></PhysiCell_settings>''', merge=True)
    issues = cfg.validate()
    assert any('Duplicate' in issue for issue in issues)
    assert any('exactly one' in issue for issue in issues)
    maps = cfg.cell_types.cell_types['cell']['phenotype']['intracellular']['maps']
    assert [m['sbml_species'] for m in maps] == ['New', 'Duplicate', 'Malformed']
