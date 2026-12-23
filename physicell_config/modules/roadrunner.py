"""PhysiCell/Studio RoadRunner settings; solver installation is optional."""

import re
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path

from .base import BaseModule


class RoadRunnerModule(BaseModule):
    """Attach SBML assets and map their species to PhysiCell quantities.

    XML targets PhysiCell 1.14.2 and Studio 2.48.0. The pinned PhysiCell addon
    does not honor the XML timestep and requires project-specific coupling.
    See :meth:`compatibility_warnings` before interpreting runtime behavior.
    """

    mapping_keys = ('PC_substrate', 'PC_custom_data', 'PC_phenotype')

    def _cell(self, cell_type_name):
        if cell_type_name not in self._config.cell_types.cell_types:
            raise ValueError(f"Cell type '{cell_type_name}' not found")
        return self._config.cell_types.cell_types[cell_type_name]

    def _model(self, cell_type_name):
        model = self._cell(cell_type_name)['phenotype'].get('intracellular', {})
        if model.get('type') != 'roadrunner':
            raise ValueError(f"No RoadRunner model configured for cell '{cell_type_name}'")
        return model

    def add_intracellular_model(self, cell_type_name, sbml_filename,
                               intracellular_dt=0.01, replace=False):
        """Attach an SBML file without importing or running a solver.

        Paths are preserved in XML. File validation resolves relative paths
        against an explicit project directory (or the current directory).
        Replacing an existing intracellular model requires ``replace=True``.
        """
        cell = self._cell(cell_type_name)
        filename = str(sbml_filename)
        if sbml_filename is None or not filename.strip():
            raise ValueError('sbml_filename must be a nonempty path')
        self._validate_positive_number(intracellular_dt, 'intracellular_dt')
        if 'intracellular' in cell['phenotype'] and not replace:
            raise ValueError('An intracellular model is already configured; use replace=True')
        cell['phenotype']['intracellular'] = {
            'type': 'roadrunner', 'sbml_filename': filename,
            'intracellular_dt': float(intracellular_dt), 'maps': [],
        }

    def set_intracellular_dt(self, cell_type_name, value):
        """Set the Studio timestep; runtime support depends on PhysiCell."""
        self._validate_positive_number(value, 'intracellular_dt')
        self._model(cell_type_name)['intracellular_dt'] = float(value)






    def parse_xml(self, element, previous=None):
        previous = previous if previous and previous.get('type') == 'roadrunner' else {}
        filename = element.findtext('sbml_filename', previous.get('sbml_filename'))
        if filename is None or not filename.strip():
            raise ValueError('RoadRunner intracellular model requires sbml_filename')
        timestep = element.findtext('intracellular_dt', previous.get('intracellular_dt'))
        if timestep is not None:
            self._validate_positive_number(timestep, 'intracellular_dt')
        attributes = dict(previous.get('xml_attributes', {}))
        attributes.update(element.attrib)
        maps = element.findall('map')
        extras = [deepcopy(child) for child in element
                  if child.tag not in ('sbml_filename', 'intracellular_dt', 'map')]
        extra_tags = {child.tag for child in extras}
        extras = [deepcopy(child) for child in previous.get('extra_xml', [])
                  if child.tag not in extra_tags] + extras
        return {
            'type': 'roadrunner', 'sbml_filename': filename.strip(),
            'intracellular_dt': float(timestep) if timestep is not None else None,
            'maps': [dict(mapping.attrib) for mapping in maps] if maps else deepcopy(previous.get('maps', [])),
            'xml_attributes': attributes,
            'extra_xml': extras,
        }

    def add_model_xml(self, parent, model):
        element = ET.SubElement(parent, 'intracellular', model.get('xml_attributes', {'type': 'roadrunner'}))
        self._create_element(element, 'sbml_filename', model['sbml_filename'])
        if model.get('intracellular_dt') is not None:
            self._create_element(element, 'intracellular_dt', model['intracellular_dt'])
        for mapping in model['maps']:
            ET.SubElement(element, 'map', mapping)
        for child in model.get('extra_xml', []):
            element.append(deepcopy(child))

    def validate(self, project_dir=None, check_files=False, check_solver=False):
        """Return mapping/configuration issues; optionally inspect/load SBML.

        ``check_solver=True`` also checks files and raises
        ``OptionalDependencyError`` when libRoadRunner is unavailable.
        """
        issues = []
        for cell_name, backend in self._config.intracellular.get_backends().items():
            if backend != 'roadrunner':
                continue
            model = self._model(cell_name)
            prefix = f"RoadRunner cell '{cell_name}': "
            try:
                if model.get('intracellular_dt') is not None:
                    self._validate_positive_number(model['intracellular_dt'], 'intracellular_dt')
            except ValueError as exc:
                issues.append(prefix + str(exc))
            if check_files or check_solver:
                from ..sbml import validate_sbml
                path = Path(model['sbml_filename'])
                if not path.is_absolute():
                    path = Path(project_dir or Path.cwd()) / path
                result = validate_sbml(path, [item.get('sbml_species', '') for item in model['maps']],
                                       check_solver=check_solver)
                issues.extend(prefix + issue for issue in result.issues)
        return issues

    def compatibility_warnings(self):
        """Report pinned PhysiCell 1.14.2 runtime limits separately from errors."""
        warnings = []
        for name, backend in self._config.intracellular.get_backends().items():
            if backend == 'roadrunner':
                warnings.append(f"Cell '{name}': PhysiCell 1.14.2 ignores XML intracellular_dt; "
                                'its addon integrates over a hardcoded interval of 0.01.')
                warnings.append(f"Cell '{name}': substrate/custom-data transfers require "
                                'project-specific C++ coupling; XML maps alone do not implement it.')
                if any(item.get('PC_phenotype', '').startswith('sur_') for item in self._model(name)['maps']):
                    warnings.append(f"Cell '{name}': PhysiCell 1.14.2 uptake mapping uses a hardcoded "
                                    'substrate index; verify or fix the addon before using sur_* tokens.')
        return warnings


    def add_to_xml(self, parent):
        """Intracellular settings are written per cell by the dispatcher."""

    def load_from_xml(self, xml_element):
        """CellTypeModule and the dispatcher load per-cell settings."""
