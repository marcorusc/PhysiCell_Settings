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

    def test_A05_preserve_cell_ids(self):
        cfg = self.config()
        root = ET.fromstring(cfg.generate_xml())
        root.find(".//cell_definition").set("ID", "7")
        loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding="unicode"))
        self.assertEqual(ET.fromstring(loaded.generate_xml()).find(".//cell_definition").get("ID"), "7")

    def test_A05_preserve_inherited_phenotype(self):
        xml = """<PhysiCell_settings>
          <cell_definitions>
            <cell_definition name="default" ID="0">
              <phenotype><volume><total>10000</total></volume></phenotype>
            </cell_definition>
            <cell_definition name="child" ID="7" parent_type="default"><phenotype /></cell_definition>
          </cell_definitions>
        </PhysiCell_settings>"""
        loaded = PhysiCellConfig.from_xml_string(xml)
        child = ET.fromstring(loaded.generate_xml()).find(".//cell_definition[@name='child']")
        # Either preserve inheritance, or correctly materialize inherited values.
        self.assertTrue(child.get("parent_type") == "default" or
                        float(child.findtext("./phenotype/volume/total")) == 10000)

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

    def test_A09_merge_keeps_unmentioned_cell_types(self):
        cfg = self.config()
        cfg.load_xml_string("""<PhysiCell_settings><cell_definitions>
          <cell_definition name="incoming" ID="7"><phenotype /></cell_definition>
        </cell_definitions></PhysiCell_settings>""", merge=True)
        self.assertEqual(set(cfg.cell_types.cell_types), {"cell", "incoming"})

    def test_A10_copy_preserves_in_memory_rules(self):
        cfg = self.config()
        cfg.cell_rules.update_context_from_config(cfg)
        cfg.cell_rules.add_rule("cell", "oxygen", "increases", "apoptosis")
        self.assertEqual(cfg.copy().cell_rules.get_rules(), cfg.cell_rules.get_rules())

    def test_A11_reject_nonfinite_time_steps(self):
        for value in (float("nan"), float("inf")):
            with self.subTest(value=value):
                cfg = self.config()
                with self.assertRaises(ValueError):
                    cfg.options.set_time_steps(dt_diffusion=value)

    def test_A11_validate_reports_unknown_substrates(self):
        cfg = self.config()
        cfg.cell_types.set_chemotaxis("cell", "missing")
        cfg.cell_types.add_secretion("cell", "missing", secretion_rate=1)
        self.assertTrue(cfg.validate(), "undefined substrate references were accepted")

    def test_A11_rule_validation_returns_name_warnings(self):
        cfg = self.config()
        cfg.cell_rules.update_context_from_config(cfg)
        with redirect_stdout(io.StringIO()):
            cfg.cell_rules.add_rule("cell", "missing_signal", "increases", "missing_behavior")
            warnings = cfg.cell_rules.validate_rules()
        self.assertTrue(warnings, "unknown names only print warnings; returned list is empty")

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

    def test_A13_roadrunner_import_preserves_backend_xml(self):
        cfg = self.config()
        root = ET.fromstring(cfg.generate_xml())
        intracellular = ET.SubElement(root.find(".//phenotype"), "intracellular", {"type": "roadrunner"})
        ET.SubElement(intracellular, "sbml_filename").text = "./config/model.xml"
        ET.SubElement(intracellular, "intracellular_dt").text = "0.01"
        for key, name, species in (("PC_substrate", "oxygen", "Oxygen"),
                                   ("PC_custom_data", "sample", "Energy"),
                                   ("PC_phenotype", "mms", "Speed")):
            ET.SubElement(intracellular, "map", {key: name, "sbml_species": species})
        # Unknown-backend preservation is needed even before a construction API.
        loaded = PhysiCellConfig.from_xml_string(ET.tostring(root, encoding="unicode"))
        actual = ET.fromstring(loaded.generate_xml()).find(".//intracellular")
        self.assertEqual(actual.findtext("sbml_filename"), "./config/model.xml")
        self.assertEqual(actual.findtext("intracellular_dt"), "0.01")
        self.assertEqual([elem.attrib for elem in actual.findall("map")],
                         [elem.attrib for elem in intracellular.findall("map")])

    def test_A14_readme_quickstart_executes(self):
        blocks = re.findall(r"```python\n(.*?)```", (ROOT / "README.md").read_text(encoding="utf-8"), re.S)
        # Its output stays in a temporary directory once the example is fixed.
        with tempfile.TemporaryDirectory() as directory:
            code = blocks[0].replace('"PhysiCell_settings.xml"', repr(str(Path(directory) / "settings.xml")))
            exec(compile(code, "README quick start", "exec"), {})

    def test_A14_console_entrypoint_target_exists(self):
        self.assertIsNotNone(importlib.util.find_spec("physicell_config.test_config"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
