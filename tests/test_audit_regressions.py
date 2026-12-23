"""Regressions for the model-preservation and packaging audit findings."""

import copy
import importlib.util
import io
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from physicell_config import PhysiCellConfig
from physicell_config.xml_loader import XMLLoadingError


class AuditRegressions(unittest.TestCase):
    def config(self, cell="cell"):
        cfg = PhysiCellConfig()
        cfg.substrates.add_substrate("oxygen")
        cfg.cell_types.add_cell_type(cell)
        return cfg

    def roundtrip(self, cfg):
        return PhysiCellConfig.from_xml_string(cfg.generate_xml())

    def phenotype(self, cfg, cell="cell"):
        return cfg.cell_types.cell_types[cell]["phenotype"]

    def test_A01_preserve_rates_targeting_default(self):
        for field in ("attack_rates", "live_phagocytosis_rates", "fusion_rates",
                      "transformation_rates"):
            with self.subTest(field=field):
                cfg = self.config("default")
                phenotype = self.phenotype(cfg, "default")
                section = ("cell_transformations" if field == "transformation_rates"
                           else "cell_interactions")
                phenotype[section][field]["default"] = 0.7
                cfg.generate_xml()
                self.assertEqual(phenotype[section][field]["default"], 0.7)

    def test_A02_preserve_motility_options(self):
        cfg = self.config()
        cfg.cell_types.set_motility("cell", enabled=True)
        cfg.cell_types.set_chemotaxis("cell", "oxygen", direction=-1)
        expected = copy.deepcopy(self.phenotype(cfg)["motility"])
        self.assertEqual(self.phenotype(self.roundtrip(cfg))["motility"], expected)

    def test_A02_preserve_advanced_chemotaxis(self):
        cfg = self.config()
        cfg.cell_types.set_advanced_chemotaxis(
            "cell", {"oxygen": 0.7}, normalize_each_gradient=True)
        expected = copy.deepcopy(self.phenotype(cfg)["motility"]["advanced_chemotaxis"])
        actual = self.phenotype(self.roundtrip(cfg))["motility"]["advanced_chemotaxis"]
        self.assertEqual(actual, expected)

    def test_A03_preserve_adhesion_affinities(self):
        cfg = self.config()
        cfg.cell_types.set_cell_adhesion_affinities("cell", {"cell": 0.17})
        actual = self.phenotype(self.roundtrip(cfg))["mechanics"]["cell_adhesion_affinities"]
        self.assertEqual(actual, {"cell": 0.17})

    def test_A03_preserve_mechanics_options(self):
        cfg = self.config()
        option = self.phenotype(cfg)["mechanics"]["options"]["set_relative_equilibrium_distance"]
        option.update(enabled=True, value=2.5)
        actual = self.phenotype(self.roundtrip(cfg))["mechanics"]["options"]
        self.assertEqual(actual["set_relative_equilibrium_distance"], option)








    def test_A08_failed_load_keeps_existing_state(self):
        for failure in ("missing_file", "malformed_xml"):
            with self.subTest(failure=failure):
                cfg = self.config()
                before = cfg.generate_xml()
                if failure == "missing_file":
                    with tempfile.TemporaryDirectory() as directory:
                        with self.assertRaises(FileNotFoundError):
                            cfg.load_xml(Path(directory) / "missing.xml")
                else:
                    with self.assertRaises(XMLLoadingError):
                        cfg.load_xml_string("<broken")
                self.assertEqual(cfg.generate_xml(), before)


    def test_A10_copy_preserves_in_memory_rules(self):
        cfg = self.config()
        cfg.cell_rules.update_context_from_config(cfg)
        cfg.cell_rules.add_rule("cell", "oxygen", "increases", "apoptosis")
        self.assertEqual(cfg.copy().cell_rules.get_rules(), cfg.cell_rules.get_rules())










if __name__ == "__main__":
    unittest.main(verbosity=2)
