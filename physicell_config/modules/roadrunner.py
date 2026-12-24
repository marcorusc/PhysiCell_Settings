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

    def _mapping_issues(self, cell_name, mapping):
        keys = [key for key in self.mapping_keys if key in mapping]
        if len(keys) != 1:
            return ['A mapping must have exactly one PhysiCell target category']
        key = keys[0]
        target = mapping[key]
        species = mapping.get('sbml_species', '')
        issues = []
        if not isinstance(species, str) or re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', species) is None:
            issues.append(f"Invalid SBML species identifier '{species}' for {key} '{target}'")
        if not isinstance(target, str) or not target.strip():
            return issues + ['PhysiCell mapping target must be nonempty']
        if key == 'PC_substrate' and target not in self._config.substrates.substrates:
            issues.append(f"Unknown substrate '{target}'")
        if key == 'PC_custom_data' and target not in self._cell(cell_name)['custom_data']:
            issues.append(f"Unknown custom-data variable '{target}'")
        if key == 'PC_phenotype':
            valid = target in ('mms', 'mpt', 'mmb', 'da', 'dn', 'vtsc', 'vtsn', 'vff')
            secretion = re.fullmatch(r'(sur|ssr|ssd|ser)_(.+)', target)
            cycle = re.fullmatch(r'ctr_(\d+)_(\d+)', target)
            if secretion:
                requested = secretion.group(2)
                valid = requested in self._config.substrates.substrates
                native_target = requested.rsplit('_', 1)[-1]
                if native_target != requested:
                    issues.append(f"Cell '{cell_name}': token '{target}' requests substrate '{requested}', "
                                  f"but PhysiCell 1.14.2 interprets it as '{native_target}'; "
                                  'underscore-containing substrate names are incompatible with phenotype secretion tokens')
            if cycle:
                from .config_loader import config_loader
                data = self._cell(cell_name)['phenotype']['cycle']
                model = config_loader.config['cell_cycle_models'].get(data.get('model'), {})
                links = model.get('phase_links', []) or data.get('transition_rates', [])
                valid = any(int(link['from']) == int(cycle.group(1)) and
                            int(link['to']) == int(cycle.group(2)) for link in links)
            if not valid:
                issues.append(f"Unknown or incompatible PhysiCell phenotype token '{target}'")
        return issues

    def _add_mapping(self, cell_name, key, target, species):
        model = self._model(cell_name)
        mapping = {key: target, 'sbml_species': species}
        issues = self._mapping_issues(cell_name, mapping)
        if issues:
            raise ValueError('; '.join(issues))
        if any(item.get(key) == target for item in model['maps']):
            raise ValueError(f"Duplicate mapping for {key} '{target}'")
        model['maps'].append(mapping)

    def add_substrate_mapping(self, cell_type_name, substrate, sbml_species):
        """Map a substrate to a floating-species concentration."""
        self._add_mapping(cell_type_name, 'PC_substrate', substrate, sbml_species)

    def add_custom_data_mapping(self, cell_type_name, custom_data, sbml_species):
        """Map a declared cell custom-data variable to a species."""
        self._add_mapping(cell_type_name, 'PC_custom_data', custom_data, sbml_species)

    def add_phenotype_mapping(self, cell_type_name, phenotype_token, sbml_species):
        """Map an addon phenotype token, e.g. ``mms`` or ``ctr_0_0``."""
        self._add_mapping(cell_type_name, 'PC_phenotype', phenotype_token, sbml_species)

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
        maps = deepcopy(previous.get('maps', []))
        seen = set()
        for node in element.findall('map'):
            mapping = dict(node.attrib)
            keys = [key for key in self.mapping_keys if key in mapping]
            identity = (keys[0], mapping[keys[0]]) if len(keys) == 1 else None
            # Override inherited targets once. Keep duplicate/malformed incoming
            # records intact so validation can report rather than erase them.
            index = next((i for i, item in enumerate(maps)
                          if identity is not None and identity not in seen
                          and [key for key in self.mapping_keys if key in item] == keys
                          and item[keys[0]] == identity[1]), None)
            if index is None:
                maps.append(mapping)
            else:
                # Species is a required part of this override, not inherited metadata.
                maps[index].pop('sbml_species', None)
                maps[index].update(mapping)
            if identity is not None:
                seen.add(identity)
        extras = [deepcopy(child) for child in element
                  if child.tag not in ('sbml_filename', 'intracellular_dt', 'map')]
        extra_tags = {child.tag for child in extras}
        extras = [deepcopy(child) for child in previous.get('extra_xml', [])
                  if child.tag not in extra_tags] + extras
        return {
            'type': 'roadrunner', 'sbml_filename': filename.strip(),
            'intracellular_dt': float(timestep) if timestep is not None else None,
            'maps': maps,
            'xml_attributes': attributes,
            'extra_xml': extras,
        }

    @classmethod
    def _map_identity(cls, mapping):
        keys = [key for key in cls.mapping_keys if key in mapping]
        return (keys[0], mapping[keys[0]]) if len(keys) == 1 else None

    def _emitted_maps(self, cell_name):
        """Compute the maps implied by flattened XML and the native default clone."""
        model = self._model(cell_name)
        cells = self._config.cell_types.cell_types
        default = next((name for name, cell in cells.items()
                        if name == 'default' or cell.get('ID') == 0), None)
        inherited = cells[default]['phenotype'].get('intracellular', {}) if default is not None else {}
        if default == cell_name or inherited.get('type') != 'roadrunner':
            return deepcopy(model['maps']), []
        maps = deepcopy(inherited.get('maps', []))
        own = {self._map_identity(item) for item in model['maps']}
        issues = []
        for item in maps:
            identity = self._map_identity(item)
            if identity is not None and identity not in own:
                key, target = identity
                issues.append(
                    f"RoadRunner cell '{cell_name}' model '{model['sbml_filename']}': emitted XML inherits "
                    f"{key} '{target}' -> '{item.get('sbml_species', '')}' from default parent '{default}' "
                    f"model '{inherited.get('sbml_filename', '')}', although it is absent from the stored child maps. "
                    'Use a model-free default with separate model-bearing children, or explicitly retain/override this target.')
        for item in model['maps']:
            identity = self._map_identity(item)
            index = next((i for i, row in enumerate(maps)
                          if identity is not None and self._map_identity(row) == identity), None)
            if index is None:
                maps.append(deepcopy(item))
            else:
                maps[index] = deepcopy(item)
        return maps, issues

    def add_model_xml(self, parent, model, cell_name=None):
        if cell_name is not None:
            _, issues = self._emitted_maps(cell_name)
            if issues:
                raise ValueError('; '.join(issues))
        element = ET.SubElement(parent, 'intracellular', model.get('xml_attributes', {'type': 'roadrunner'}))
        self._create_element(element, 'sbml_filename', model['sbml_filename'])
        if model.get('intracellular_dt') is not None:
            self._create_element(element, 'intracellular_dt', model['intracellular_dt'])
        for mapping in model['maps']:
            ET.SubElement(element, 'map', mapping)
        for child in model.get('extra_xml', []):
            element.append(deepcopy(child))

    def check_emitted_maps(self, root):
        """Reject inherited substitutions introduced by the final XML selection."""
        cells = root.findall('./cell_definitions/cell_definition')
        default = next((node for node in cells if node.get('name') == 'default' or node.get('ID') == '0'), None)
        parent = default.find("phenotype/intracellular[@type='roadrunner']") if default is not None else None
        if parent is None:
            return
        inherited = [dict(node.attrib) for node in parent.findall('map')]
        for cell in cells:
            if cell is default:
                continue
            emitted = cell.find("phenotype/intracellular[@type='roadrunner']")
            if emitted is None:
                continue
            name = cell.get('name')
            intended = {self._map_identity(item): item.get('sbml_species')
                        for item in self._model(name)['maps']}
            explicit = {self._map_identity(node.attrib) for node in emitted.findall('map')}
            for mapping in inherited:
                target = self._map_identity(mapping)
                if target is not None and target not in explicit and intended.get(target) != mapping.get('sbml_species'):
                    raise ValueError(
                        f"XML layout changes cell '{name}' model '{self._model(name)['sbml_filename']}' "
                        f"mapping {target!r}: expected species '{intended.get(target)}', but emitted XML "
                        f"inherits '{mapping.get('sbml_species')}' from default '{default.get('name')}' "
                        f"model '{parent.findtext('sbml_filename')}'. Retain the child's override or use a model-free default.")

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
            effective_maps, inheritance_issues = self._emitted_maps(cell_name)
            issues.extend(inheritance_issues)
            seen = set()
            for mapping in model['maps']:
                issues.extend(prefix + issue for issue in self._mapping_issues(cell_name, mapping))
                identity = tuple((key, mapping[key]) for key in self.mapping_keys if key in mapping)
                if identity in seen:
                    issues.append(prefix + 'Duplicate mapping for ' + repr(identity))
                seen.add(identity)
            if check_files or check_solver:
                from ..sbml import validate_sbml
                path = Path(model['sbml_filename'])
                if not path.is_absolute():
                    path = Path(project_dir or Path.cwd()) / path
                result = validate_sbml(path, [item.get('sbml_species', '') for item in effective_maps],
                                       check_solver=check_solver)
                issues.extend(prefix + issue for issue in result.issues)
        return issues

    def compatibility_warnings(self):
        """Report pinned PhysiCell 1.14.2 runtime limits separately from errors."""
        warnings = self._config.intracellular.compatibility_warnings()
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

    def attach_model(self, cell_type_name, model, sbml_filename, project_dir=None,
                     current_state=False, intracellular_dt=0.01, replace=False):
        """Export a RoadRunner model as an SBML asset and attach it atomically.

        Model initial values are exported by default. The destination is
        resolved against ``project_dir`` but its portable path stays in XML.
        """
        from ..sbml import export_sbml
        # Validate configuration before creating/overwriting an asset.
        candidate = self._config.copy()
        candidate.roadrunner.add_intracellular_model(
            cell_type_name, sbml_filename, intracellular_dt, replace)
        path = Path(sbml_filename)
        if not path.is_absolute():
            path = Path(project_dir or Path.cwd()) / path
        export_sbml(model, path, current_state=current_state)
        self._cell(cell_type_name)['phenotype']['intracellular'] = candidate.roadrunner._model(cell_type_name)
        return path

    def add_to_xml(self, parent):
        """Intracellular settings are written per cell by the dispatcher."""

    def load_from_xml(self, xml_element):
        """CellTypeModule and the dispatcher load per-cell settings."""
