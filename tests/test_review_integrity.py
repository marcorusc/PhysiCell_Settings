"""Regressions verified against the external PR review and native reader."""
import copy
import xml.etree.ElementTree as ET

import pytest

from physicell_config import PhysiCellConfig
from physicell_config.xml_loader import XMLLoadingError


def load_cells(definitions, options=''):
    return PhysiCellConfig.from_xml_string(
        '<PhysiCell_settings><options>' + options + '</options>'
        '<microenvironment_setup><variable name="oxygen" ID="0"/></microenvironment_setup>'
        '<cell_definitions>' + definitions + '</cell_definitions></PhysiCell_settings>')


@pytest.mark.parametrize('default_name', ['default', 'base'])
@pytest.mark.parametrize('legacy', [None, False, True])
@pytest.mark.parametrize('explicit', [False, True])
def test_native_default_inheritance(default_name, legacy, explicit):
    options = '' if legacy is None else '<legacy_cell_defaults_copy>%s</legacy_cell_defaults_copy>' % str(legacy).lower()
    parent_attr = ' parent_type="%s"' % default_name if explicit else ''
    cfg = load_cells('''<cell_definition name="child" ID="1"%s/>
      <cell_definition name="%s" ID="0"><phenotype>
        <motility><speed>9</speed><options><enabled>true</enabled>
          <advanced_chemotaxis><enabled>true</enabled><chemotactic_sensitivities>
            <chemotactic_sensitivity substrate="oxygen">7</chemotactic_sensitivity>
          </chemotactic_sensitivities></advanced_chemotaxis></options></motility>
        <secretion><substrate name="oxygen"><secretion_rate>8</secretion_rate>
          <secretion_target>6</secretion_target><uptake_rate>5</uptake_rate>
          <net_export_rate>4</net_export_rate></substrate></secretion>
        <cell_interactions><attack_damage_rate>3</attack_damage_rate>
          <attack_rates><attack_rate name="child">2</attack_rate></attack_rates></cell_interactions>
        <cell_transformations><transformation_rates><transformation_rate name="child">1</transformation_rate></transformation_rates></cell_transformations>
        <intracellular type="maboss"><bnd_filename>a.bnd</bnd_filename><cfg_filename>a.cfg</cfg_filename></intracellular>
      </phenotype></cell_definition>''' % (parent_attr, default_name), options)
    parent = cfg.cell_types.cell_types[default_name]['phenotype']
    child = cfg.cell_types.cell_types['child']['phenotype']
    retained = explicit or legacy is True
    assert child['motility']['enabled'] == retained
    assert child['motility']['speed'] == 9
    assert child['motility']['advanced_chemotaxis']['chemotactic_sensitivities']['oxygen'] == (7 if retained else 0)
    assert child['secretion']['oxygen']['secretion_target'] == (6 if retained else 0)
    assert child['secretion']['oxygen']['uptake_rate'] == (5 if retained else 0)
    assert child['cell_interactions']['attack_rates']['child'] == (2 if retained else 0)
    assert child['cell_interactions']['attack_damage_rate'] == (3 if retained else 1)
    assert child['cell_transformations']['transformation_rates']['child'] == (1 if retained else 0)
    assert 'intracellular' not in child
    assert parent['intracellular']['bnd_filename'] == 'a.bnd'
    assert parent['secretion']['oxygen']['secretion_target'] == 6
    root = ET.fromstring(cfg.generate_xml())
    flag = root.find('options/legacy_cell_defaults_copy')
    assert (flag is None) == (legacy is None)
    if flag is not None:
        assert flag.text == str(legacy).lower()


def test_solver_partial_inheritance_and_unrelated_merge():
    cfg = load_cells('''<cell_definition name="default" ID="0"/>
      <cell_definition name="parent" ID="1"><phenotype><intracellular type="maboss">
        <bnd_filename>a.bnd</bnd_filename><cfg_filename>a.cfg</cfg_filename>
        <settings><intracellular_dt>3</intracellular_dt></settings>
      </intracellular></phenotype></cell_definition>
      <cell_definition name="child" ID="2" parent_type="parent"><phenotype>
        <intracellular type="maboss"><bnd_filename>b.bnd</bnd_filename><cfg_filename>b.cfg</cfg_filename><settings><intracellular_dt>4</intracellular_dt></settings></intracellular>
      </phenotype></cell_definition>
      <cell_definition name="grandchild" ID="3" parent_type="child"/>''')
    before = copy.deepcopy(cfg.cell_types.cell_types)
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="child"><phenotype><volume><total>42</total></volume></phenotype></cell_definition></cell_definitions></PhysiCell_settings>', merge=True)
    assert cfg.cell_types.cell_types['child']['phenotype']['intracellular'] == before['child']['phenotype']['intracellular']
    assert cfg.cell_types.cell_types['parent'] == before['parent']
    assert 'intracellular' not in before['grandchild']['phenotype']
    assert before['child']['phenotype']['intracellular']['settings']['intracellular_dt'] == 4
    assert before['child']['phenotype']['intracellular']['bnd_filename'] == 'b.bnd'


def test_ambiguous_native_default_rejected():
    with pytest.raises(XMLLoadingError, match='default'):
        load_cells('<cell_definition name="default" ID="5"/><cell_definition name="base" ID="0"/>')


@pytest.mark.parametrize('child', [False, True])
def test_partial_secretion_retains_complete_records(child):
    cfg = load_cells('''<cell_definition name="default" ID="0"/>
      <cell_definition name="A" ID="1"><phenotype><secretion><substrate name="oxygen">
        <secretion_rate>0.7</secretion_rate><secretion_target>3</secretion_target>
        <uptake_rate>0.2</uptake_rate><net_export_rate>0.1</net_export_rate>
      </substrate></secretion></phenotype></cell_definition>''')
    before = copy.deepcopy(cfg.cell_types.cell_types['A'])
    name = 'child' if child else 'A'
    parent = ' parent_type="A"' if child else ''
    cfg.load_xml_string('''<PhysiCell_settings><cell_definitions><cell_definition name="%s"%s>
      <phenotype><secretion><substrate name="oxygen"><uptake_rate>0</uptake_rate></substrate>
        <substrate name="new"><uptake_rate>0.5</uptake_rate></substrate>
      </secretion></phenotype></cell_definition></cell_definitions></PhysiCell_settings>''' % (name, parent), merge=True)
    row = cfg.cell_types.cell_types[name]['phenotype']['secretion']
    assert row['oxygen'] == dict(secretion_rate=0.7, secretion_target=3, uptake_rate=0, net_export_rate=0.1)
    assert row['new'] == dict(secretion_rate=0, secretion_target=1, uptake_rate=0.5, net_export_rate=0)
    xml = cfg.generate_xml()
    assert cfg.generate_xml() == xml
    again = PhysiCellConfig.from_xml_string(xml)
    assert again.cell_types.cell_types[name]['phenotype']['secretion'] == row
    if child:
        assert cfg.cell_types.cell_types['A'] == before


TARGETS = [
    ('cell_interactions/attack_rates', 'attack_rate', 'name'),
    ('cell_interactions/live_phagocytosis_rates', 'phagocytosis_rate', 'name'),
    ('cell_interactions/fusion_rates', 'fusion_rate', 'name'),
    ('cell_transformations/transformation_rates', 'transformation_rate', 'name'),
    ('mechanics/cell_adhesion_affinities', 'cell_adhesion_affinity', 'name'),
    ('motility/options/advanced_chemotaxis/chemotactic_sensitivities', 'chemotactic_sensitivity', 'substrate'),
]


def named_xml(path, tag, attr, values):
    node = ET.Element('phenotype')
    container = node
    for part in path.split('/'):
        container = ET.SubElement(container, part)
    for name, value in values.items():
        ET.SubElement(container, tag, {attr: name}).text = str(value)
    return ET.tostring(node, encoding='unicode')


@pytest.mark.parametrize('path,tag,attr', TARGETS)
@pytest.mark.parametrize('child', [False, True])
def test_named_target_overlay(path, tag, attr, child):
    targets = ('oxygen', 'signal') if attr == 'substrate' else ('A', 'B')
    initial = named_xml(path, tag, attr, dict(zip(targets, (0.7, 0.3))))
    cfg = load_cells('<cell_definition name="A" ID="0">' + initial + '</cell_definition><cell_definition name="B" ID="1"/>')
    cfg.substrates.add_substrate('signal')
    name = 'child' if child else 'A'
    parent = ' parent_type="A"' if child else ''
    before = copy.deepcopy(cfg.cell_types.cell_types['A'])
    patch = named_xml(path, tag, attr, {targets[1]: 0})
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="%s"%s>%s</cell_definition></cell_definitions></PhysiCell_settings>' % (name, parent, patch), merge=True)
    for _ in range(2):
        xml = cfg.generate_xml()
        assert cfg.generate_xml() == xml
        row = ET.fromstring(xml).find(".//cell_definition[@name='%s']/phenotype/%s" % (name, path))
        rates = {item.get(attr): float(item.text) for item in row.findall(tag)}
        assert rates[targets[0]] == 0.7
        assert rates[targets[1]] == 0
        cfg = PhysiCellConfig.from_xml_string(xml)
    if child:
        assert cfg.cell_types.cell_types['A']['phenotype']['volume'] == before['phenotype']['volume']
        original = ET.fromstring(cfg.generate_xml()).find(".//cell_definition[@name='A']/phenotype/" + path)
        assert {e.get(attr): float(e.text) for e in original.findall(tag)}[targets[1]] == 0.3


@pytest.mark.parametrize('partial', [False, True])
def test_native_interaction_scalars_vs_partial_edit(partial):
    original = '<cell_interactions><dead_phagocytosis_rate>2</dead_phagocytosis_rate><attack_damage_rate>3</attack_damage_rate><attack_duration>4</attack_duration></cell_interactions>'
    cfg = load_cells('<cell_definition name="default" ID="0"/><cell_definition name="parent" ID="1"><phenotype>' + original + '</phenotype></cell_definition>')
    name = 'parent' if partial else 'child'
    parent = '' if partial else ' parent_type="parent"'
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="%s"%s><phenotype><cell_interactions><necrotic_phagocytosis_rate>8</necrotic_phagocytosis_rate></cell_interactions></phenotype></cell_definition></cell_definitions></PhysiCell_settings>' % (name, parent), merge=True)
    rates = cfg.cell_types.cell_types[name]['phenotype']['cell_interactions']
    assert rates['apoptotic_phagocytosis_rate'] == (2 if partial else 0)
    assert rates['necrotic_phagocytosis_rate'] == 8
    assert rates['attack_damage_rate'] == (3 if partial else 0)
    assert rates['attack_duration'] == (4 if partial else 0)


@pytest.mark.parametrize('kind', ['cell', 'substrate'])
@pytest.mark.parametrize('reverse', [False, True])
@pytest.mark.parametrize('retained_id', [0, 42])
def test_merge_reserves_retained_ids(kind, reverse, retained_id):
    cfg = PhysiCellConfig()
    if kind == 'cell':
        cfg.cell_types.add_cell_type('A')
        cfg.cell_types.cell_types['A']['ID'] = retained_id
        section, tag, attr = 'cell_definitions', 'cell_definition', 'ID'
        rows = lambda: cfg.cell_types.cell_types
    else:
        cfg.substrates.add_substrate('A')
        cfg.substrates.substrates['A']['id'] = retained_id
        section, tag, attr = 'microenvironment_setup', 'variable', 'id'
        rows = lambda: cfg.substrates.substrates
    names = ['B', 'A'] if not reverse else ['A', 'B']
    def patch(entries):
        cfg.load_xml_string('<PhysiCell_settings><%s>%s</%s></PhysiCell_settings>' % (section, entries, section), merge=True)
    patch(''.join('<%s name="%s"/>' % (tag, name) for name in names))
    assert rows()['A'][attr] == retained_id
    assert rows()['B'][attr] != retained_id
    before = cfg.generate_xml()
    for bad_id in (-1, retained_id):
        with pytest.raises(XMLLoadingError):
            patch('<%s name="B" ID="%d"/>' % (tag, bad_id))
        assert cfg.generate_xml() == before


@pytest.mark.parametrize('behavior', [' uptake', ' secretion', ' secretion target', ' export'])
def test_physiboss_output_guards_substrate_removal(behavior):
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.substrates.add_substrate('oxygen2')
    cfg.cell_types.add_cell_type('A')
    cfg.physiboss.add_intracellular_model('A', bnd_filename='a.bnd', cfg_filename='a.cfg')
    cfg.physiboss.add_intracellular_output('A', 'oxygen' + behavior, 'X', value=1)
    before = cfg.generate_xml()
    rules = cfg.cell_rules.get_rules()
    with pytest.raises(ValueError, match='oxygen'):
        cfg.substrates.remove_substrate('oxygen')
    assert cfg.generate_xml() == before
    assert cfg.cell_rules.get_rules() == rules
    maps = cfg.cell_types.cell_types['A']['phenotype']['intracellular']['mapping']
    maps['outputs'][0]['physicell_name'] = 'oxygen2' + behavior
    cfg.substrates.remove_substrate('oxygen')
    phenotype = cfg.cell_types.cell_types['A']['phenotype']
    assert 'oxygen' not in phenotype['secretion']
    assert 'oxygen' not in phenotype['motility']['advanced_chemotaxis']['chemotactic_sensitivities']
    assert 'oxygen2' in cfg.substrates.get_substrates()


@pytest.mark.parametrize('mode', ['full', 'new-child', 'patch'])
def test_maboss_complete_definition_resets_but_patch_preserves(mode):
    parent = """<cell_definition name="parent" ID="0"><phenotype>
      <intracellular type="maboss"><bnd_filename>A.bnd</bnd_filename><cfg_filename>A.cfg</cfg_filename>
      <initial_values><initial_value intracellular_name="X">0.7</initial_value></initial_values>
      <settings><intracellular_dt>3</intracellular_dt><scaling>2</scaling>
        <mutations><mutation intracellular_name="X">1</mutation></mutations>
        <inheritance global="true"><inherit_node intracellular_name="X">true</inherit_node></inheritance>
      </settings><mapping><input physicell_name="oxygen" intracellular_name="X"/></mapping>
      </intracellular></phenotype></cell_definition>"""
    child = """<cell_definition name="child" ID="1" parent_type="parent"><phenotype>
      <intracellular type="maboss"><bnd_filename>B.bnd</bnd_filename><cfg_filename>B.cfg</cfg_filename>
      </intracellular></phenotype></cell_definition>"""
    if mode == 'full':
        cfg = load_cells(parent + child)
    else:
        cfg = load_cells(parent)
        if mode == 'patch':
            cfg.cell_types.add_cell_type('child', parent_type='parent')
        cfg.cell_types.cell_types['parent']['phenotype']['intracellular']['settings']['parameters'] = {'k': 2}
        if mode == 'patch':
            cfg.cell_types.cell_types['child']['phenotype']['intracellular']['settings']['parameters'] = {'k': 2}
        cfg.load_xml_string('<PhysiCell_settings><cell_definitions>' + child + '</cell_definitions></PhysiCell_settings>', merge=True)
    model = cfg.cell_types.cell_types['child']['phenotype']['intracellular']
    assert model['bnd_filename'] == 'B.bnd'
    assert model['cfg_filename'] == 'B.cfg'
    if mode == 'patch':
        assert model['settings']['intracellular_dt'] == 3
        assert model['settings']['mutations']
        assert model['initial_values']
        assert model['mapping']['inputs']
        assert model['settings']['parameters'] == {'k': 2}
    else:
        assert model['settings'].get('intracellular_dt', 12) == 12
        assert model['settings'] == {}
        assert not model.get('initial_values')
        assert model['mapping'] == {'inputs': [], 'outputs': []}


@pytest.mark.parametrize('missing', ['bnd_filename', 'cfg_filename'])
def test_maboss_complete_missing_asset_is_diagnosed(missing):
    files = {'bnd_filename': 'B.bnd', 'cfg_filename': 'B.cfg'}
    files.pop(missing)
    body = ''.join('<%s>%s</%s>' % (key, value, key) for key, value in files.items())
    cfg = load_cells('<cell_definition name="default" ID="0"><phenotype><intracellular type="maboss">' + body + '</intracellular></phenotype></cell_definition>')
    assert any('default' in issue and missing in issue for issue in cfg.validate())


@pytest.mark.parametrize('value,expected', [(True, 1), (False, 0), ('true', 1), ('false', 0), (' TRUE ', 1), (0.25, 0.25), ('0.25', 0.25)])
def test_maboss_numeric_node_values_survive_native_read_and_reload(value, expected):
    cfg = load_cells('<cell_definition name="default" ID="0"/>')
    cfg.physiboss.add_intracellular_model('default', bnd_filename='a.bnd', cfg_filename='a.cfg')
    cfg.physiboss.add_intracellular_mutation('default', 'X', value)
    cfg.physiboss.add_intracellular_initial_value('default', 'Y', value)
    for _ in range(2):
        before = copy.deepcopy(cfg.cell_types.cell_types)
        xml = cfg.generate_xml()
        root = ET.fromstring(xml)
        assert float(root.findtext('.//mutation')) == expected
        assert float(root.findtext('.//initial_value')) == expected
        assert cfg.cell_types.cell_types == before
        cfg = PhysiCellConfig.from_xml_string(xml)


@pytest.mark.parametrize('child', [False, True])
@pytest.mark.parametrize('durations', [False, True])
@pytest.mark.parametrize('value', [0.005, 0])
def test_cycle_partial_collections_keep_unedited_entries(child, durations, value):
    if durations:
        original = '<phase_durations><duration index="0" fixed_duration="false">10</duration><duration index="1" fixed_duration="true">20</duration></phase_durations>'
        patch = '<phase_durations><duration index="0">%s</duration></phase_durations>' % value
    else:
        original = '<phase_transition_rates><rate start_index="0" end_index="1">0.003</rate><rate start_index="1" end_index="0" fixed_duration="true">0.001</rate></phase_transition_rates>'
        patch = '<phase_transition_rates><rate start_index="0" end_index="1">%s</rate></phase_transition_rates>' % value
    cfg = load_cells('<cell_definition name="default" ID="0"/><cell_definition name="parent" ID="1"><phenotype><cycle code="1">' + original + '</cycle></phenotype></cell_definition>')
    name = 'child' if child else 'parent'
    parent = ' parent_type="parent"' if child else ''
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="%s"%s><phenotype><cycle code="1">%s</cycle></phenotype></cell_definition></cell_definitions></PhysiCell_settings>' % (name, parent, patch), merge=True)
    for _ in range(2):
        root = ET.fromstring(cfg.generate_xml())
        cycle = root.find(".//cell_definition[@name='%s']/phenotype/cycle" % name)
        if durations:
            entries = cycle.findall('phase_durations/duration')
            assert [float(e.text) for e in entries] == [value, 20]
        else:
            entries = cycle.findall('phase_transition_rates/rate')
            assert [(e.get('start_index'), e.get('end_index'), float(e.text)) for e in entries] == [('0', '1', value), ('1', '0', 0.001)]
        assert entries[1].get('fixed_duration') == 'true'
        cfg = PhysiCellConfig.from_xml_string(cfg.generate_xml())


def test_cycle_model_and_representation_changes_discard_incompatible_entries():
    cfg = load_cells('<cell_definition name="default" ID="0"><phenotype><cycle code="1"><phase_transition_rates><rate start_index="0" end_index="1">0.003</rate><rate start_index="1" end_index="0">0.001</rate></phase_transition_rates></cycle></phenotype></cell_definition>')
    def patch(body):
        cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="default"><phenotype>' + body + '</phenotype></cell_definition></cell_definitions></PhysiCell_settings>', merge=True)
        return ET.fromstring(cfg.generate_xml()).find('.//cycle')
    node = patch('<cycle code="1"><phase_durations><duration index="0">20</duration></phase_durations></cycle>')
    assert len(node.findall('phase_durations/duration')) == 1
    assert node.find('phase_transition_rates') is None
    node = patch('<cycle code="1"><phase_transition_rates><rate start_index="0" end_index="1">0</rate></phase_transition_rates></cycle>')
    assert len(node.findall('phase_transition_rates/rate')) == 1
    assert node.find('phase_durations') is None
    node = patch('<cycle code="5"><phase_transition_rates><rate start_index="0" end_index="0">0.7</rate></phase_transition_rates></cycle>')
    assert [(e.get('start_index'),e.get('end_index')) for e in node.findall('.//rate')] == [('0','0')]
    fresh = load_cells('<cell_definition name="default" ID="0"><phenotype><cycle code="999" name="custom"><phase_transition_rates><rate start_index="2" end_index="3">0.9</rate></phase_transition_rates></cycle></phenotype></cell_definition>')
    assert len(ET.fromstring(fresh.generate_xml()).findall('.//cycle/phase_transition_rates/rate')) == 1


@pytest.mark.parametrize('reverse', [False, True])
@pytest.mark.parametrize('merge', [False, True])
@pytest.mark.parametrize('default_id', ['', ' ID="5"'])
def test_native_default_identity_reserved_before_allocation(reverse, merge, default_id):
    parts = ['<cell_definition name="default"%s/>' % default_id, '<cell_definition name="B"/>']
    if reverse:
        parts.reverse()
    xml = '<PhysiCell_settings><cell_definitions>' + ''.join(parts) + '</cell_definitions></PhysiCell_settings>'
    cfg = PhysiCellConfig()
    if merge:
        cfg.cell_types.add_cell_type('default')
        cfg.cell_types.cell_types['default']['ID'] = 5 if default_id else 0
    cfg.load_xml_string(xml, merge=merge)
    ids = {name: row['ID'] for name, row in cfg.cell_types.cell_types.items()}
    assert ids['default'] == (5 if default_id else 0)
    assert ids['B'] not in (0, ids['default'])
    for _ in range(2):
        cfg = PhysiCellConfig.from_xml_string(cfg.generate_xml())
        assert {name: row['ID'] for name, row in cfg.cell_types.cell_types.items()} == ids


def test_api_rejects_two_native_default_identities_atomically():
    cfg = PhysiCellConfig()
    cfg.cell_types.add_cell_type('A')
    before = copy.deepcopy(cfg.cell_types.cell_types)
    xml = cfg.generate_xml()
    with pytest.raises(ValueError, match='default'):
        cfg.cell_types.add_cell_type('default')
    assert cfg.cell_types.cell_types == before
    assert cfg.generate_xml() == xml


def test_merge_rejects_explicit_zero_beside_named_default_atomically():
    cfg = load_cells('<cell_definition name="default" ID="5"/><cell_definition name="A" ID="8"/>')
    before = cfg.generate_xml()
    with pytest.raises(XMLLoadingError, match='default'):
        cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="B" ID="0"/></cell_definitions></PhysiCell_settings>', merge=True)
    assert cfg.generate_xml() == before


@pytest.mark.parametrize('mode', ['standalone', 'child', 'patch'])
@pytest.mark.parametrize('fields,expected', [('<saturation_density>7</saturation_density>', 7), ('<saturation_density>7</saturation_density><secretion_target>0</secretion_target>', 0), ('<uptake_rate>0.2</uptake_rate>', 9)])
def test_legacy_secretion_target_resolves_before_defaults(mode, fields, expected):
    cfg = load_cells('<cell_definition name="default" ID="0"/><cell_definition name="parent" ID="1"><phenotype><secretion><substrate name="oxygen"><secretion_target>9</secretion_target></substrate></secretion></phenotype></cell_definition>')
    name = 'child' if mode == 'child' else 'parent'
    parent = ' parent_type="parent"' if mode == 'child' else ''
    xml = '<PhysiCell_settings><microenvironment_setup><variable name="oxygen" ID="0"/></microenvironment_setup><cell_definitions><cell_definition name="%s"%s><phenotype><secretion><substrate name="oxygen">%s</substrate></secretion></phenotype></cell_definition></cell_definitions></PhysiCell_settings>' % (name, parent, fields)
    if mode == 'standalone':
        cfg = PhysiCellConfig.from_xml_string(xml)
        if 'saturation_density' not in fields:
            expected = 1
    else:
        cfg.load_xml_string(xml, merge=True)
    for _ in range(2):
        root = ET.fromstring(cfg.generate_xml())
        assert float(root.findtext(".//cell_definition[@name='%s']/phenotype/secretion/substrate/secretion_target" % name)) == expected
        cfg = PhysiCellConfig.from_xml_string(cfg.generate_xml())


@pytest.mark.parametrize('field,alias', [
    ('inputs', 'oxygen gradient'), ('inputs', 'internalized oxygen'),
    ('inputs', 'grad(oxygen)'), ('inputs', 'gradient of oxygen'),
    ('outputs', 'oxygen secretion saturation density'),
    ('signal', 'oxygen gradient'), ('signal', 'internalized oxygen'),
    ('signal', 'grad(oxygen)'), ('signal', 'gradient of oxygen'),
    ('behavior', 'oxygen secretion saturation density'),
])
def test_substrate_removal_protects_exact_native_aliases(field, alias):
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.substrates.add_substrate('oxygen2')
    cfg.cell_types.add_cell_type('A')
    cfg.physiboss.add_intracellular_model('A', bnd_filename='a.bnd', cfg_filename='a.cfg')
    if field in ('inputs', 'outputs'):
        method = cfg.physiboss.add_intracellular_input if field == 'inputs' else cfg.physiboss.add_intracellular_output
        method('A', alias, 'X')
    else:
        cfg.cell_rules.add_rule('A', alias if field == 'signal' else 'oxygen2', 'increases', alias if field == 'behavior' else 'apoptosis')
    before = (copy.deepcopy(cfg.substrates.substrates), copy.deepcopy(cfg.cell_types.cell_types), cfg.cell_rules.get_rules(), cfg.generate_xml())
    with pytest.raises(ValueError, match='A.*' + field):
        cfg.substrates.remove_substrate('oxygen')
    assert before == (cfg.substrates.substrates, cfg.cell_types.cell_types, cfg.cell_rules.get_rules(), cfg.generate_xml())
    if field in ('inputs', 'outputs'):
        cfg.cell_types.cell_types['A']['phenotype']['intracellular']['mapping'][field][0]['physicell_name'] = alias.replace('oxygen', 'oxygen2')
    else:
        cfg.cell_rules.rules[0][field] = alias.replace('oxygen', 'oxygen2')
    cfg.substrates.remove_substrate('oxygen')
    assert 'oxygen' not in cfg.substrates.substrates
    assert 'oxygen2' in cfg.substrates.substrates


@pytest.mark.parametrize('default_name,default_id', [('default', ''), ('default', ' ID="5"'), ('base', ' ID="0"')])
@pytest.mark.parametrize('merge', [False, True])
def test_native_default_first_preserves_attack_target(default_name, default_id, merge):
    definitions = '<cell_definition name="B" ID="7"/><cell_definition name="C" ID="2"/>'
    native_default = '<cell_definition name="%s"%s/>' % (default_name, default_id)
    if merge:
        cfg = load_cells(definitions)
        cfg.load_xml_string('<PhysiCell_settings><cell_definitions>' + native_default + '</cell_definitions></PhysiCell_settings>', merge=True)
    else:
        cfg = load_cells(definitions + native_default)
    cfg.cell_types.set_attack_rate('B', default_name, 0.7)
    cfg.cell_types.set_attack_rate('B', 'B', 0)
    before = copy.deepcopy(cfg.cell_types.cell_types)
    expected_ids = {name: row['ID'] for name, row in before.items()}
    for index in range(2):
        xml = cfg.generate_xml()
        root = ET.fromstring(xml)
        cells = root.findall('./cell_definitions/cell_definition')
        assert [cell.get('name') for cell in cells] == [default_name, 'B', 'C']
        assert {cell.get('name'): int(cell.get('ID')) for cell in cells} == expected_ids
        rates = {node.get('name'): float(node.text) for node in cells[1].findall('.//attack_rates/attack_rate')}
        assert rates[default_name] == 0.7 and rates['B'] == 0
        if index == 0:
            assert cfg.cell_types.cell_types == before
            assert list(cfg.cell_types.cell_types) == list(before)
        cfg = PhysiCellConfig.from_xml_string(xml)



def test_unnumbered_default_exports_first_without_changing_assigned_ids():
    cfg = load_cells('<cell_definition name="B"/><cell_definition name="default"/>')
    cfg.cell_types.set_attack_rate('B', 'default', 0.7)
    cells = ET.fromstring(cfg.generate_xml()).findall('./cell_definitions/cell_definition')
    assert [(cell.get('name'), cell.get('ID')) for cell in cells] == [('default', '0'), ('B', '1')]
    assert float(cells[1].findtext(".//attack_rate[@name='default']")) == 0.7


@pytest.mark.parametrize('new_rate', [0.005, 0])
@pytest.mark.parametrize('update_existing', [False, True])
def test_api_rates_survive_xml_patch_after_durations(new_rate, update_existing):
    cfg = load_cells('<cell_definition name="default" ID="0"><phenotype><cycle code="1"><phase_durations><duration index="0">10</duration><duration index="1">20</duration></phase_durations></cycle></phenotype></cell_definition>')
    if update_existing:
        # A hybrid state produced by previous releases must also be repaired.
        cfg.cell_types.cell_types['default']['phenotype']['cycle']['transition_rates'] = [dict(**{'from': 0}, to=1, rate=0.002)]
    cfg.cell_types.set_cycle_transition_rate('default', 0, 1, 0.003)
    cfg.cell_types.set_cycle_transition_rate('default', 1, 0, 0.001, True)
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="default"><phenotype><cycle code="1"><phase_transition_rates><rate start_index="0" end_index="1">%s</rate></phase_transition_rates></cycle></phenotype></cell_definition></cell_definitions></PhysiCell_settings>' % new_rate, merge=True)
    for _ in range(2):
        xml = cfg.generate_xml()
        cycle = ET.fromstring(xml).find('.//cycle')
        assert cycle.find('phase_durations') is None
        rates = {(node.get('start_index'), node.get('end_index')): node for node in cycle.findall('./phase_transition_rates/rate')}
        assert float(rates['0', '1'].text) == new_rate
        assert float(rates['1', '0'].text) == 0.001
        assert rates['1', '0'].get('fixed_duration') == 'true'
        cfg = PhysiCellConfig.from_xml_string(xml)


@pytest.mark.parametrize('rate,fixed', [(-1, None), (float('nan'), None), (0, 'bad')])
def test_rejected_cycle_rate_preserves_durations_and_reverse_switch(rate, fixed):
    cfg = load_cells('<cell_definition name="default" ID="0"/>')
    cfg.cell_types.set_cycle_phase_durations('default', [dict(index=0, duration=20, fixed_duration=True)])
    before = copy.deepcopy(cfg.cell_types.cell_types)
    with pytest.raises(ValueError):
        cfg.cell_types.set_cycle_transition_rate('default', 0, 0, rate, fixed)
    assert cfg.cell_types.cell_types == before
    cfg.cell_types.set_cycle_transition_rate('default', 0, 0, 0)
    assert 'phase_durations' not in cfg.cell_types.cell_types['default']['phenotype']['cycle']
    cfg.cell_types.set_cycle_phase_durations('default', [dict(index=0, duration=0, fixed_duration=False)])
    cycle = ET.fromstring(cfg.generate_xml()).find('.//cycle')
    assert cycle.find('phase_transition_rates') is None
    assert float(cycle.findtext('phase_durations/duration')) == 0


@pytest.mark.parametrize('discrete', [True, False])
@pytest.mark.parametrize('identifier', ['intracellular_name="$k"', 'name="$k"', 'name="$ignored" intracellular_name="$k"'])
def test_maboss_native_parameters_and_discrete_time_roundtrip(discrete, identifier):
    xml = '<cell_definition name="default" ID="0"><phenotype><intracellular type="maboss"><bnd_filename>A.bnd</bnd_filename><cfg_filename>A.cfg</cfg_filename><settings><parameters><parameter %s>0.25</parameter><parameter intracellular_name="$zero">0</parameter></parameters><discrete_time>%s</discrete_time><time_tick>0.5</time_tick></settings></intracellular></phenotype></cell_definition>' % (identifier, str(discrete).lower())
    cfg = load_cells(xml)
    cfg.cell_types.set_motility('default', speed=4)
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="default"><phenotype><intracellular type="maboss"><settings><scaling>0.75</scaling></settings></intracellular></phenotype></cell_definition></cell_definitions></PhysiCell_settings>', merge=True)
    for _ in range(2):
        before = copy.deepcopy(cfg.cell_types.cell_types)
        result = cfg.generate_xml()
        settings = ET.fromstring(result).find('.//intracellular/settings')
        parameters = {node.get('intracellular_name'): float(node.text) for node in settings.findall('parameters/parameter')}
        assert parameters == {'$k': 0.25, '$zero': 0}
        assert settings.findtext('discrete_time') == str(discrete).lower()
        assert float(settings.findtext('time_tick')) == 0.5
        assert float(settings.findtext('scaling')) == 0.75
        assert cfg.cell_types.cell_types == before
        cfg = PhysiCellConfig.from_xml_string(result)
    cfg.load_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="child" parent_type="default"><phenotype><intracellular type="maboss"><bnd_filename>B.bnd</bnd_filename><cfg_filename>B.cfg</cfg_filename></intracellular></phenotype></cell_definition></cell_definitions></PhysiCell_settings>', merge=True)
    child = ET.fromstring(cfg.generate_xml()).find(".//cell_definition[@name='child']/phenotype/intracellular/settings")
    assert child.find('parameters') is None
    assert child.find('discrete_time') is None
    assert child.find('time_tick') is None


@pytest.mark.parametrize('field', ['', '<discrete_time>false</discrete_time>', '<time_tick>0.25</time_tick>'])
def test_maboss_discrete_fields_are_not_invented(field):
    cfg = load_cells('<cell_definition name="default" ID="0"><phenotype><intracellular type="maboss"><bnd_filename>A.bnd</bnd_filename><cfg_filename>A.cfg</cfg_filename><settings>' + field + '</settings></intracellular></phenotype></cell_definition>')
    settings = ET.fromstring(cfg.generate_xml()).find('.//intracellular/settings')
    assert (settings.find('discrete_time') is not None) == ('discrete_time' in field)
    assert (settings.find('time_tick') is not None) == ('time_tick' in field)
    assert settings.find('parameters') is None
