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
    cloned.cell_types.set_motility('default', speed=4)
    assert cfg.cell_types.cell_types['default']['phenotype']['motility']['speed'] != 4
    cells = cfg.cell_types.get_cell_types()
    cells['default']['phenotype']['volume']['total'] = -1
    rules = cfg.cell_rules.get_rules()
    rules[0]['signal'] = 'missing'
    assert cfg.cell_types.cell_types['default']['phenotype']['volume']['total'] > 0
    assert cfg.cell_rules.get_rules()[0]['signal'] == 'oxygen'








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










