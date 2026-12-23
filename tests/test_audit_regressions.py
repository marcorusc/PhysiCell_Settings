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

    def test_A04_preserve_physiboss_initial_values(self):
        cfg = self.config()
        cfg.physiboss.add_intracellular_model("cell", bnd_filename="model.bnd", cfg_filename="model.cfg")
        cfg.physiboss.add_intracellular_initial_value("cell", "p53", 1)
        actual = ET.fromstring(self.roundtrip(cfg).generate_xml())
        self.assertEqual(actual.findtext(".//intracellular/initial_values/initial_value"), "1")

    def test_A04_preserve_node_inheritance(self):
        cfg = self.config()
        cfg.physiboss.add_intracellular_model("cell", bnd_filename="model.bnd", cfg_filename="model.cfg")
        root = ET.fromstring(cfg.generate_xml())
        settings = root.find(".//intracellular/settings")
        inheritance = ET.SubElement(settings, "inheritance", {"global": "false"})
        ET.SubElement(inheritance, "inherit_node", {"intracellular_name": "p53"}).text = "true"
        loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding="unicode"))
        actual = ET.fromstring(loaded.generate_xml())
        self.assertEqual(actual.findtext(".//inheritance/inherit_node"), "true")

    def test_A04_maboss_template_supports_input_mapping(self):
        cfg = PhysiCellConfig()
        cfg.substrates.add_substrate("oxygen")
        cfg.cell_types.add_cell_type("cell", template="maboss_cell")
        cfg.physiboss.add_intracellular_input("cell", "oxygen", "Oxygen")
        self.assertEqual(len(self.phenotype(cfg)["intracellular"]["mapping"]["inputs"]), 1)



    def test_A06_preserve_external_microenvironment_files(self):
        cfg = self.config()
        root = ET.fromstring(cfg.generate_xml())
        options = root.find("./microenvironment_setup/options")
        for tag in ("initial_condition", "dirichlet_nodes"):
            options.find(tag).set("enabled", "true")
            options.find(tag + "/filename").text = "./config/" + tag + "_custom.mat"
        loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding="unicode"))
        actual = ET.fromstring(loaded.generate_xml()).find("./microenvironment_setup/options")
        for tag in ("initial_condition", "dirichlet_nodes"):
            with self.subTest(tag=tag):
                self.assertEqual(actual.find(tag).attrib, options.find(tag).attrib)
                self.assertEqual(actual.findtext(tag + "/filename"), options.findtext(tag + "/filename"))

    def test_A07_preserve_zero_diffusion(self):
        cfg = self.config()
        cfg.substrates.add_substrate("immobile", diffusion_coefficient=0)
        loaded = self.roundtrip(cfg)
        self.assertEqual(loaded.substrates.get_substrates()["immobile"]["diffusion_coefficient"], 0)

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




    def test_A12_substrate_ids_stay_unique_after_removal(self):
        cfg = self.config()
        cfg.substrates.add_substrate("glucose")
        cfg.substrates.remove_substrate("oxygen")
        cfg.substrates.add_substrate("lactate")
        ids = [data["id"] for data in cfg.substrates.get_substrates().values()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_A12_removed_substrates_leave_no_secretion_references(self):
        cfg = self.config()
        cfg.substrates.remove_substrate("oxygen")
        cfg.substrates.add_substrate("glucose")
        root = ET.fromstring(cfg.generate_xml())
        refs = {elem.get("name") for elem in root.findall(".//secretion/substrate")}
        self.assertLessEqual(refs, set(cfg.substrates.get_substrates()))





if __name__ == "__main__":
    unittest.main(verbosity=2)
