"""Complete upstream ODE settings reconstruction and layout safety checks."""

import importlib.util
from decimal import Decimal, InvalidOperation
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from physicell_config import PhysiCellConfig


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / 'tests/fixtures/physicell-1.14.2-ode-energy.xml'
spec = importlib.util.spec_from_file_location('ode_energy_factory', ROOT / 'examples/generate_ode_energy.py')
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)


def value(text):
    text = (text or '').strip()
    try:
        return Decimal(text)
    except InvalidOperation:
        return text


def semantic(element):
    # All elements, attributes (including units/flags), values, and child order
    # count. Only whitespace, comments, and numeric text spelling are ignored.
    return element.tag, element.attrib, value(element.text), [semantic(child) for child in element]


def test_complete_example_reconstructed_without_importing_values(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('The example must construct values, not import them')
    monkeypatch.setattr(PhysiCellConfig, 'from_xml', forbidden)
    monkeypatch.setattr(PhysiCellConfig, 'from_xml_string', forbidden)
    monkeypatch.setattr(PhysiCellConfig, 'load_xml', forbidden)
    monkeypatch.setattr(PhysiCellConfig, 'load_xml_string', forbidden)
    cfg = example.create_ode_energy_config()
    assert cfg.validate() == []
    expected = ET.parse(REFERENCE).getroot()
    actual = ET.fromstring(cfg.generate_xml())
    assert sum(1 for _ in actual.iter()) == 186
    assert semantic(actual) == semantic(expected)


def test_layout_never_copies_template_model_values_or_unit_values():
    template = ET.parse(REFERENCE).getroot()
    template.find('./overall/max_time').text = '999999'
    template.find('.//volume/total').text = '999999'
    template.find('.//volume/total').set('units', 'incorrect_units')
    cfg = example.create_ode_energy_config(layout=template)
    cfg.options.set_max_time(120)
    root = ET.fromstring(cfg.generate_xml())
    assert value(root.findtext('./overall/max_time')) == Decimal(120)
    assert value(root.findtext('.//volume/total')) == Decimal(2494)
    assert root.find('.//volume/total').get('units') == 'micron^3'


def test_layout_rejects_missing_nodes_and_attributes():
    cfg = example.create_ode_energy_config(layout=None)
    template = ET.parse(REFERENCE).getroot()
    template.find('.//volume/total').set('missing_attribute', 'no borrowing')
    cfg.use_xml_layout(template)
    with pytest.raises(ValueError, match='unconfigured attribute'):
        cfg.generate_xml()
    template.find('.//volume/total').attrib.pop('missing_attribute')
    ET.SubElement(template.find('.//phenotype'), 'unsupported_section')
    cfg.use_xml_layout(template)
    with pytest.raises(ValueError, match='unconfigured element'):
        cfg.generate_xml()


def test_full_example_roundtrip_preserves_zero_death_transitions_and_units():
    cfg = PhysiCellConfig.from_xml(REFERENCE)
    # Default import retains parsed model data; selecting the source shape is
    # explicit and does not supply any missing values.
    cfg.use_xml_layout(REFERENCE)
    for tag in ('attachment_elastic_constant', 'attachment_rate', 'detachment_rate'):
        cfg.set_element_attributes('.//mechanics/' + tag, {'type': 'double'})
    actual = ET.fromstring(cfg.generate_xml())
    assert semantic(actual) == semantic(ET.parse(REFERENCE).getroot())


def test_legacy_interactions_keep_effective_rates_on_standard_export():
    source = ET.parse(REFERENCE).getroot()
    interactions = source.find('.//cell_interactions')
    interactions.find('dead_phagocytosis_rate').text = '0.2'
    ET.SubElement(interactions, 'apoptotic_phagocytosis_rate').text = '0.4'
    cfg = PhysiCellConfig.from_xml_string(ET.tostring(source, encoding='unicode'))
    # Standard output includes modern fields: these must not silently replace
    # the imported legacy rate with the package template's zeros.
    result = ET.fromstring(cfg.generate_xml()).find('.//cell_interactions')
    assert float(result.findtext('apoptotic_phagocytosis_rate')) == 0.4
    assert float(result.findtext('necrotic_phagocytosis_rate')) == 0.2
    assert float(result.findtext('other_dead_phagocytosis_rate')) == 0.2
    assert float(result.findtext('dead_phagocytosis_rate')) == 0.2
    assert float(result.findtext('attack_damage_rate')) == 0


@pytest.mark.parametrize('kind', ['input', 'output'])
@pytest.mark.parametrize('reverse', [False, True])
def test_layout_uses_both_physiboss_mapping_identities(kind, reverse):
    cfg = PhysiCellConfig()
    cfg.cell_types.add_cell_type('cell')
    cfg.physiboss.add_intracellular_model('cell')
    names = ['apoptosis', 'migration speed'] if kind == 'output' else ['oxygen', 'pressure']
    if reverse:
        names.reverse()
    add = cfg.physiboss.add_intracellular_output if kind == 'output' else cfg.physiboss.add_intracellular_input
    setting = 'value' if kind == 'output' else 'threshold'
    for name, value in zip(names, [3, 7]):
        add('cell', name, 'X', **{setting: value})
    template = ET.fromstring(cfg.generate_xml())
    container = template.find('.//intracellular/mapping')
    container.remove(container.findall(kind)[0])
    cfg.use_xml_layout(template)
    result = ET.fromstring(cfg.generate_xml()).findall('.//intracellular/mapping/' + kind)
    assert len(result) == 1
    assert result[0].get('physicell_name') == names[1]
    assert float(result[0].findtext('settings/' + setting)) == 7
    container.find(kind).set('physicell_name', 'missing target')
    cfg.use_xml_layout(template)
    with pytest.raises(ValueError, match='missing target'):
        cfg.generate_xml()
    cfg.use_xml_layout(None)
    assert len(ET.fromstring(cfg.generate_xml()).findall('.//mapping/' + kind)) == 2


@pytest.mark.parametrize('name,identity', [('default', '0'), ('default', '5'), ('base', '0')])
@pytest.mark.parametrize('unsafe', [False, True])
def test_layout_cannot_restore_native_default_after_other_cells(name, identity, unsafe):
    cfg = PhysiCellConfig.from_xml_string('<PhysiCell_settings><cell_definitions><cell_definition name="B" ID="7"/><cell_definition name="%s" ID="%s"/></cell_definitions></PhysiCell_settings>' % (name, identity))
    cfg.cell_types.set_attack_rate('B', name, 0.7)
    template = ET.fromstring(cfg.generate_xml())
    cells = template.find('cell_definitions')
    if unsafe:
        child = cells.find("cell_definition[@name='B']")
        cells.remove(child)
        cells.insert(0, child)
    cfg.use_xml_layout(template)
    if unsafe:
        with pytest.raises(ValueError, match='default.*first'):
            cfg.generate_xml()
    else:
        result = ET.fromstring(cfg.generate_xml()).findall('./cell_definitions/cell_definition')
        assert [(node.get('name'), node.get('ID')) for node in result] == [(name, identity), ('B', '7')]
        assert float(result[1].findtext(".//attack_rate[@name='%s']" % name)) == 0.7


@pytest.mark.parametrize('default_model', [False, True])
@pytest.mark.parametrize('keep_override', [False, True])
def test_layout_cannot_substitute_inherited_roadrunner_species(default_model, keep_override):
    import copy
    cfg = PhysiCellConfig()
    cfg.substrates.add_substrate('oxygen')
    cfg.cell_types.add_cell_type('default')
    if default_model:
        cfg.roadrunner.add_intracellular_model('default', 'A.xml')
        cfg.roadrunner.add_phenotype_mapping('default', 'mms', 'Speed')
    cfg.cell_types.add_cell_type('child')
    cfg.roadrunner.add_intracellular_model('child', 'B.xml', replace=default_model)
    cfg.roadrunner.add_phenotype_mapping('child', 'mms', 'OtherSpeed')
    cfg.roadrunner.add_phenotype_mapping('child', 'mpt', 'Persistence')
    template = ET.fromstring(cfg.generate_xml())
    node = template.find(".//cell_definition[@name='child']/phenotype/intracellular")
    node.remove(node.find("map[@PC_phenotype='mpt']"))
    if not keep_override:
        node.remove(node.find("map[@PC_phenotype='mms']"))
    cfg.use_xml_layout(template)
    before = copy.deepcopy(cfg.cell_types.cell_types)
    for _ in range(2):
        if default_model and not keep_override:
            with pytest.raises(ValueError) as failure:
                cfg.generate_xml()
            assert all(word in str(failure.value) for word in ('child', 'default', 'mms', 'Speed', 'OtherSpeed', 'layout'))
        else:
            emitted = ET.fromstring(cfg.generate_xml())
            maps = emitted.findall(".//cell_definition[@name='child']/phenotype/intracellular/map")
            assert len(maps) == int(keep_override)
            if keep_override:
                assert maps[0].get('sbml_species') == 'OtherSpeed'
        assert cfg.cell_types.cell_types == before
