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
