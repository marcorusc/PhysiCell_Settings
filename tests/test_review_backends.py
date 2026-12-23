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


@pytest.mark.parametrize('default_backend', ['roadrunner', 'maboss'])
@pytest.mark.parametrize('explicit', [False, True])
def test_cross_backend_inheritance_warns_for_emitted_default(default_backend, explicit, tmp_path, capsys):
    cfg = PhysiCellConfig()
    cfg.cell_types.add_cell_type('base')
    cfg.cell_types.add_cell_type('child', parent_type='base' if explicit else 'child')
    def attach(name, backend):
        if backend == 'roadrunner':
            cfg.roadrunner.add_intracellular_model(name, 'model.xml')
        else:
            cfg.physiboss.add_intracellular_model(name, bnd_filename='model.bnd', cfg_filename='model.cfg')
    attach('base', default_backend)
    attach('child', 'maboss' if default_backend == 'roadrunner' else 'roadrunner')
    warnings = cfg.roadrunner.compatibility_warnings()
    assert any(all(text in w for text in ('base', 'child', 'roadrunner', 'maboss', 'inherit')) for w in warnings)
    xml = cfg.generate_xml()
    assert 'parent_type=' not in xml
    loaded = PhysiCellConfig.from_xml_string(xml)
    assert any('backend' in w and 'base' in w and 'child' in w for w in loaded.roadrunner.compatibility_warnings())
    path = tmp_path / 'settings.xml'
    path.write_text(xml)
    main([str(path)])
    assert 'backend' in capsys.readouterr().out


def test_explicit_cross_backend_parent_and_safe_controls():
    cfg = config()  # Model-free ID 0.
    cfg.cell_types.add_cell_type('boolean', parent_type='cell')
    cfg.physiboss.add_intracellular_model('boolean', replace=True)
    assert any('cell' in w and 'boolean' in w and 'backend' in w for w in cfg.roadrunner.compatibility_warnings())
    cfg.cell_types.cell_types['boolean']['parent_type'] = 'default'
    assert not any('backend inheritance' in w for w in cfg.roadrunner.compatibility_warnings())
    cfg.cell_types.add_cell_type('same', parent_type='cell')
    assert not any('backend inheritance' in w for w in cfg.roadrunner.compatibility_warnings())


@pytest.mark.parametrize('prefix', ['ssr', 'ssd', 'ser', 'sur', None])
def test_roadrunner_substrate_dependencies_are_exact_and_atomic(prefix):
    cfg = config()
    cfg.substrates.add_substrate('oxygen2')
    target = 'oxygen' if prefix is None else prefix + '_oxygen'
    add = cfg.roadrunner.add_substrate_mapping if prefix is None else cfg.roadrunner.add_phenotype_mapping
    add('cell', target, 'S')
    xml = cfg.generate_xml()
    with pytest.raises(ValueError, match='referenced'):
        cfg.substrates.remove_substrate('oxygen')
    assert cfg.generate_xml() == xml
    cfg.substrates.remove_substrate('oxygen2')
    cfg.cell_types.cell_types['cell']['phenotype']['intracellular']['maps'].clear()
    cfg.substrates.remove_substrate('oxygen')
    assert cfg.substrates.get_substrates() == {}
    assert 'oxygen' not in cfg.cell_types.cell_types['cell']['phenotype']['secretion']


@pytest.mark.parametrize('existing', ['maboss', 'roadrunner'])
@pytest.mark.parametrize('replacement', ['maboss', 'roadrunner'])
def test_replacement_requires_explicit_opt_in(existing, replacement):
    cfg = config()
    if existing == 'maboss':
        cfg.physiboss.add_intracellular_model('cell', bnd_filename='keep.bnd', cfg_filename='keep.cfg', replace=True)
        cfg.physiboss.add_intracellular_input('cell', 'oxygen', 'X')
        cfg.physiboss.add_intracellular_mutation('cell', 'X', True)
        assert float(ET.fromstring(cfg.generate_xml()).findtext('.//mutation')) == 1
        cfg.physiboss.add_intracellular_initial_value('cell', 'X', 1)
        cfg.physiboss.set_intracellular_settings('cell', intracellular_dt=3)
    else:
        cfg.roadrunner.add_substrate_mapping('cell', 'oxygen', 'S')
    before = copy.deepcopy(cfg.cell_types.cell_types)
    xml = cfg.generate_xml()
    def attach(replace=False):
        if replacement == 'maboss':
            cfg.physiboss.add_intracellular_model('cell', bnd_filename='new.bnd', replace=replace)
        else:
            cfg.roadrunner.add_intracellular_model('cell', 'new.xml', replace=replace)
    with pytest.raises(ValueError, match='replace|different'):
        attach()
    assert cfg.cell_types.cell_types == before
    assert cfg.generate_xml() == xml
    attach(True)
    assert cfg.intracellular.get_backends()['cell'] == replacement


@pytest.mark.parametrize('with_speed', [False, True])
def test_replaced_child_rejects_unexpressible_default_maps(tmp_path, capsys, with_speed):
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('default')
    cfg.roadrunner.add_intracellular_model('default', 'A.xml')
    cfg.roadrunner.add_phenotype_mapping('default', 'mms', 'Speed')
    cfg.cell_types.add_cell_type('child')
    cfg.roadrunner.add_intracellular_model('child', 'B.xml', replace=True)
    cfg.roadrunner.add_phenotype_mapping('child', 'mpt', 'Persistence')
    before = copy.deepcopy(cfg.cell_types.cell_types)
    for _ in range(2):
        issues = cfg.validate()
        assert any(all(part in issue for part in ('child', 'default', 'A.xml', 'B.xml', 'mms', 'Speed', 'model-free')) for issue in issues)
        with pytest.raises(ValueError, match='mms'):
            cfg.generate_xml()
        assert cfg.cell_types.cell_types == before
    from test_roadrunner import SBML
    (tmp_path/'A.xml').write_text(SBML.replace('id="S"', 'id="Speed"'))
    content = SBML.replace('id="S"', 'id="Persistence"')
    if with_speed:
        content = content.replace('</listOfSpecies>', '<species id="Speed" compartment="cell" boundaryCondition="false" constant="false" hasOnlySubstanceUnits="false"/></listOfSpecies>')
    (tmp_path/'B.xml').write_text(content)
    file_issues = cfg.roadrunner.validate(project_dir=tmp_path, check_files=True)
    assert any('child' in issue and 'mms' in issue for issue in file_issues)
    assert any('child' in issue and 'Speed' in issue and 'floating SBML species' in issue for issue in file_issues) == (not with_speed)
    # The external XML expresses native inheritance. CLI must inspect effective maps.
    path = tmp_path/'settings.xml'
    path.write_text('<PhysiCell_settings version="1.14.2"><domain><x_min>-500</x_min><x_max>500</x_max><y_min>-500</y_min><y_max>500</y_max><dx>20</dx><dy>20</dy></domain><microenvironment_setup><variable name="oxygen" ID="0"/></microenvironment_setup><cell_definitions><cell_definition name="default" ID="0"><phenotype><intracellular type="roadrunner"><sbml_filename>A.xml</sbml_filename><map PC_phenotype="mms" sbml_species="Speed"/></intracellular></phenotype></cell_definition><cell_definition name="child" ID="1"><phenotype><intracellular type="roadrunner"><sbml_filename>B.xml</sbml_filename><map PC_phenotype="mpt" sbml_species="Persistence"/></intracellular></phenotype></cell_definition></cell_definitions></PhysiCell_settings>')
    assert main([str(path), '--sbml-files', '--project-dir', str(tmp_path)]) == (0 if with_speed else 1)
    if not with_speed:
        assert 'Speed' in capsys.readouterr().err


def test_roadrunner_deliberate_inheritance_overrides_and_independent_children():
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('default')
    cfg.roadrunner.add_intracellular_model('default', 'A.xml')
    cfg.roadrunner.add_phenotype_mapping('default', 'mms', 'Speed')
    cfg.cell_types.add_cell_type('child')
    assert cfg.validate() == []
    cfg.generate_xml()
    cfg.roadrunner.add_intracellular_model('child', 'B.xml', replace=True)
    cfg.roadrunner.add_phenotype_mapping('child', 'mms', 'OtherSpeed')
    assert cfg.validate() == []
    assert 'OtherSpeed' in cfg.generate_xml()
    cfg.cell_types.cell_types['default']['phenotype'].pop('intracellular')
    cfg.cell_types.add_cell_type('independent')
    cfg.roadrunner.add_intracellular_model('independent', 'C.xml')
    cfg.roadrunner.add_phenotype_mapping('independent', 'mpt', 'Persistence')
    assert cfg.validate() == []
    assert PhysiCellConfig.from_xml_string(cfg.generate_xml()).validate() == []


@pytest.mark.parametrize('category,target', [('PC_substrate', 'oxygen'), ('PC_custom_data', 'energy'), ('PC_phenotype', 'mms')])
@pytest.mark.parametrize('species', [None, '', 'New'])
@pytest.mark.parametrize('partial', [False, True])
def test_child_map_species_override_is_not_filled_from_parent(category, target, species, partial, tmp_path, capsys):
    parent = '<cell_definition name="parent" ID="1"><phenotype><intracellular type="roadrunner"><sbml_filename>model.xml</sbml_filename><map %s="%s" sbml_species="Old" extension="keep"/><map PC_phenotype="mpt" sbml_species="Persistence"/></intracellular></phenotype><custom_data><energy>1</energy></custom_data></cell_definition>' % (category, target)
    cfg = PhysiCellConfig.from_xml_string('<PhysiCell_settings><microenvironment_setup><variable name="oxygen" ID="0"/></microenvironment_setup><cell_definitions><cell_definition name="default" ID="0"/>' + parent + '</cell_definitions></PhysiCell_settings>')
    name = 'parent' if partial else 'child'
    attr = '' if partial else ' parent_type="parent"'
    value = '' if species is None else ' sbml_species="%s"' % species
    incoming = '<cell_definition name="%s"%s><phenotype><intracellular type="roadrunner"><map %s="%s"%s/></intracellular></phenotype></cell_definition>' % (name, attr, category, target, value)
    if partial:
        cfg.load_xml_string('<PhysiCell_settings><cell_definitions>' + incoming + '</cell_definitions></PhysiCell_settings>', merge=True)
    else:
        cfg = PhysiCellConfig.from_xml_string('<PhysiCell_settings><microenvironment_setup><variable name="oxygen" ID="0"/></microenvironment_setup><cell_definitions><cell_definition name="default" ID="0"/>' + parent + incoming + '</cell_definitions></PhysiCell_settings>')
    model = cfg.cell_types.cell_types[name]['phenotype']['intracellular']
    assert model['maps'][0].get('sbml_species') == species
    assert model['maps'][0]['extension'] == 'keep'
    assert model['maps'][1]['sbml_species'] == 'Persistence'
    for _ in range(2):
        issues = cfg.validate()
        assert any(name in issue and category in issue and target in issue and 'species' in issue for issue in issues) == (species != 'New')
        xml = cfg.generate_xml()
        path = tmp_path/'settings.xml'
        path.write_text(xml)
        assert main([str(path)]) == (0 if species == 'New' else 1)
        if species != 'New':
            assert target in capsys.readouterr().err
        cfg = PhysiCellConfig.from_xml_string(xml)


@pytest.mark.parametrize('parent_first', [False, True])
def test_cli_warns_about_source_parent_order_without_losing_forward_references(parent_first, tmp_path, capsys):
    from test_roadrunner import SBML
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('default')
    cfg.cell_types.add_cell_type('P')
    cfg.roadrunner.add_intracellular_model('P', 'model.xml')
    cfg.roadrunner.add_phenotype_mapping('P', 'mms', 'S')
    cfg.cell_types.add_cell_type('child', parent_type='P')
    root = ET.fromstring(cfg.generate_xml())
    cells = root.find('cell_definitions')
    child = cells.find("cell_definition[@name='child']")
    child.set('parent_type', 'P')
    intracellular = child.find('phenotype/intracellular')
    intracellular.remove(intracellular.find('sbml_filename'))
    if not parent_first:
        cells.remove(child)
        cells.insert(1, child)
    path = tmp_path/'source.xml'
    path.write_text(ET.tostring(root, encoding='unicode'))
    (tmp_path/'model.xml').write_text(SBML)
    loaded = PhysiCellConfig.from_xml(path)
    assert loaded.cell_types.cell_types['child']['phenotype']['intracellular']['sbml_filename'] == 'model.xml'
    assert main([str(path), '--sbml-files', '--project-dir', str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert ('source XML' in output and "'child'" in output and "'P'" in output and 'declared later' in output) == (not parent_first)
    flattened = tmp_path/'flattened.xml'
    flattened.write_text(loaded.generate_xml())
    model = ET.parse(flattened).find(".//cell_definition[@name='child']/phenotype/intracellular")
    assert model.findtext('sbml_filename') == 'model.xml'
    assert main([str(flattened)]) == 0
    assert 'declared later' not in capsys.readouterr().out



def test_source_without_native_default_warns_without_renumbering():
    from physicell_config.xml_loader import XMLLoader
    source = ET.fromstring('<PhysiCell_settings><cell_definitions><cell_definition name="A" ID="5"/><cell_definition name="B" ID="9"/></cell_definitions></PhysiCell_settings>')
    assert any('no explicit native default' in warning for warning in XMLLoader.source_order_warnings(source))
    cfg = PhysiCellConfig.from_xml_string(ET.tostring(source, encoding='unicode'))
    assert {name: row['ID'] for name, row in cfg.cell_types.cell_types.items()} == {'A': 5, 'B': 9}
