"""Additional state, inheritance, merge, and diagnostic edge cases."""

import copy
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from physicell_config import PhysiCellConfig
from physicell_config.xml_loader import XMLLoadingError


def config():
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('default')
    cfg.cell_types.set_cycle_model('default', 'live')
    return cfg


def test_export_preserves_source_and_explicit_default_target_rates():
    cfg = config()
    phenotype = cfg.cell_types.cell_types['default']['phenotype']
    for field in ('attack_rates', 'live_phagocytosis_rates', 'fusion_rates'):
        phenotype['cell_interactions'][field]['default'] = 0.7
    phenotype['cell_transformations']['transformation_rates']['default'] = 0.9
    before = copy.deepcopy(cfg.cell_types.cell_types)
    for _ in range(2):
        root = ET.fromstring(cfg.generate_xml())
        for tag in ('attack_rate', 'phagocytosis_rate', 'fusion_rate'):
            assert float(root.findtext('.//' + tag)) == 0.7
        assert float(root.findtext('.//transformation_rate')) == 0.9
        assert cfg.cell_types.cell_types == before
    empty = PhysiCellConfig()
    empty.generate_xml()
    assert empty.substrates.get_substrates() == {}


def test_copy_rebinds_modules_and_getters_do_not_expose_live_state():
    cfg = config()
    cfg.cell_rules.add_rule('default', 'oxygen', 'increases', 'apoptosis')
    cloned = cfg.copy()
    assert cloned.cell_types._config is cloned
    assert cloned.intracellular._config is cloned
    assert cloned.roadrunner._config is cloned
    cloned.cell_types.set_motility('default', speed=4)
    assert cfg.cell_types.cell_types['default']['phenotype']['motility']['speed'] != 4
    cells = cfg.cell_types.get_cell_types()
    cells['default']['phenotype']['volume']['total'] = -1
    rules = cfg.cell_rules.get_rules()
    rules[0]['signal'] = 'missing'
    assert cfg.cell_types.cell_types['default']['phenotype']['volume']['total'] > 0
    assert cfg.cell_rules.get_rules()[0]['signal'] == 'oxygen'


def test_child_before_parent_resolves_overrides_and_custom_data():
    cfg = PhysiCellConfig.from_xml_string('''<PhysiCell_settings version="test-version">
    <cell_definitions>
      <cell_definition name="child" ID="7" parent_type="parent">
        <phenotype><volume><nuclear>100</nuclear></volume></phenotype>
        <custom_data><inherited units="none">3</inherited></custom_data>
      </cell_definition>
      <cell_definition name="parent" ID="42">
        <phenotype><volume><total>10000</total></volume></phenotype>
        <custom_data><inherited units="none">2</inherited><other>4</other></custom_data>
      </cell_definition>
    </cell_definitions></PhysiCell_settings>''')
    child = cfg.cell_types.cell_types['child']
    assert child['ID'] == 7
    assert child['phenotype']['volume']['total'] == 10000
    assert child['phenotype']['volume']['nuclear'] == 100
    assert child['custom_data']['inherited']['value'] == 3
    assert child['custom_data']['other']['value'] == 4
    root = ET.fromstring(cfg.generate_xml())
    assert root.get('version') == 'test-version'
    assert [element.get('name') for element in root.findall('.//cell_definition')] == ['child', 'parent']
    cfg.cell_types.add_cell_type('new')
    assert cfg.cell_types.cell_types['new']['ID'] not in (7, 42)
    reloaded = PhysiCellConfig.from_xml_string(cfg.generate_xml())
    assert reloaded.cell_types.cell_types['child']['phenotype']['volume']['total'] == 10000


@pytest.mark.parametrize('definitions', [
    '<cell_definition name="a" ID="0" parent_type="missing"/>',
    '<cell_definition name="a" ID="0" parent_type="b"/><cell_definition name="b" ID="1" parent_type="a"/>',
    '<cell_definition name="a" ID="0"/><cell_definition name="b" ID="0"/>',
    '<cell_definition name="a" ID="-1"/>',
])
def test_invalid_inheritance_or_ids_leave_existing_model_intact(definitions):
    cfg = config()
    before = cfg.generate_xml()
    with pytest.raises(XMLLoadingError):
        cfg.load_xml_string('<PhysiCell_settings><cell_definitions>' + definitions + '</cell_definitions></PhysiCell_settings>')
    assert cfg.generate_xml() == before


def test_merge_overlays_fields_and_keeps_unmentioned_named_entries(tmp_path):
    cfg = config()
    cfg.cell_types.set_cycle_transition_rate('default', 0, 0, 0.25)
    cfg.cell_types.set_motility('default', speed=3, enabled=True)
    cfg.substrates.set_initial_condition_file('original.mat')
    cfg.cell_types.add_cell_type('untouched')
    incoming = '''<PhysiCell_settings><microenvironment_setup>
      <variable name="oxygen"><physical_parameter_set><decay_rate>0.2</decay_rate></physical_parameter_set></variable>
      <variable name="glucose" ID="3"/>
    </microenvironment_setup><cell_definitions>
      <cell_definition name="default"><phenotype><motility><speed>4</speed></motility><cycle code="5" name="live"/></phenotype></cell_definition>
      <cell_definition name="incoming" ID="9"><phenotype/></cell_definition>
    </cell_definitions></PhysiCell_settings>'''
    # Both string and file merge support partial settings.
    path = tmp_path / 'partial.xml'
    path.write_text(incoming)
    cfg.load_xml(path, merge=True)
    assert set(cfg.cell_types.cell_types) == {'default', 'untouched', 'incoming'}
    assert cfg.cell_types.cell_types['default']['ID'] == 0
    phenotype = cfg.cell_types.cell_types['default']['phenotype']
    assert phenotype['motility']['speed'] == 4
    assert phenotype['motility']['enabled'] is True
    assert phenotype['cycle']['transition_rates'][0]['rate'] == 0.25
    assert cfg.substrates.get_substrates()['oxygen']['diffusion_coefficient'] == 1000
    assert cfg.substrates.get_substrates()['oxygen']['decay_rate'] == 0.2
    assert cfg.substrates.file_options['initial_condition']['filename'] == 'original.mat'
    assert cfg.roadrunner._config is cfg


def test_real_substrate_named_substrate_retains_secretion_and_sensitivity():
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.substrates.add_substrate('substrate')
    cfg.cell_types.add_cell_type('cell')
    cfg.cell_types.add_secretion('cell', 'substrate', secretion_rate=7)
    cfg.cell_types.set_advanced_chemotaxis('cell', {'substrate': 0.7})
    root = ET.fromstring(cfg.generate_xml())
    assert float(root.findtext(".//secretion/substrate[@name='substrate']/secretion_rate")) == 7
    assert float(root.findtext(".//chemotactic_sensitivity[@substrate='substrate']")) == 0.7


def test_csv_import_validates_before_appending_any_rules(tmp_path):
    cfg = config()
    cfg.cell_rules.add_rule('default', 'oxygen', 'increases', 'apoptosis')
    before = cfg.cell_rules.get_rules()
    path = tmp_path / 'rules.csv'
    path.write_text('default,oxygen,increases,apoptosis,0.1,0.5,4,0\n'
                    'default,oxygen,invalid,apoptosis,0.1,0.5,4,0\n')
    with pytest.raises(ValueError, match='direction'):
        cfg.cell_rules.load_rules_from_csv(path)
    assert cfg.cell_rules.get_rules() == before


def test_readme_python_blocks_execute_in_order(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    blocks = re.findall(r'```python\n(.*?)```', (root / 'README.md').read_text(), re.S)
    monkeypatch.chdir(tmp_path)
    for block in blocks:
        exec(compile(block, 'README example', 'exec'), {})


def test_unresolved_interaction_targets_are_reported_and_not_erased():
    cfg = config()
    cfg.cell_types.set_attack_rate('default', 'missing', 0.7)
    assert any("unknown cell 'missing'" in issue for issue in cfg.validate())
    root = ET.fromstring(cfg.generate_xml())
    assert float(root.findtext(".//attack_rate[@name='missing']")) == 0.7


def test_validation_returns_diagnostics_for_nonnumeric_and_string_nan():
    cfg = config()
    cfg.domain.set_bounds('bad', 500, -500, 500)
    cfg.options.options['dt_diffusion'] = 'nan'
    issues = cfg.validate()
    assert any('domain.x_min' in issue for issue in issues)
    assert any('options.dt_diffusion' in issue for issue in issues)


@pytest.mark.parametrize('backend', ['maboss', 'roadrunner'])
def test_intracellular_child_override_retains_parent_asset(backend):
    if backend == 'maboss':
        parent = '<bnd_filename>model.bnd</bnd_filename><cfg_filename>model.cfg</cfg_filename>'
        child = '<settings><intracellular_dt>2</intracellular_dt></settings>'
        asset = 'bnd_filename'
        filename = 'model.bnd'
    else:
        parent = '<sbml_filename>model.xml</sbml_filename><intracellular_dt>0.01</intracellular_dt>'
        child = '<intracellular_dt>0.02</intracellular_dt>'
        asset = 'sbml_filename'
        filename = 'model.xml'
    xml = ('<PhysiCell_settings><cell_definitions>'
           '<cell_definition name="parent" ID="0"><phenotype><intracellular type="' + backend + '">' +
           parent + '</intracellular></phenotype></cell_definition>'
           '<cell_definition name="child" ID="7" parent_type="parent"><phenotype><intracellular type="' + backend + '">' +
           child + '</intracellular></phenotype></cell_definition>'
           '</cell_definitions></PhysiCell_settings>')
    cfg = PhysiCellConfig.from_xml_string(xml)
    root = ET.fromstring(cfg.generate_xml())
    assert root.findtext(".//cell_definition[@name='child']/phenotype/intracellular/" + asset) == filename
