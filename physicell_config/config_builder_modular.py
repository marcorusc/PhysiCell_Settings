"""
PhysiCell Configuration Builder - Modular Implementation

Copyright (C) 2025 Marco Ruscone and Contributors

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <https://www.gnu.org/licenses/>.

Modular PhysiCell Configuration Builder

This is the refactored version that uses composition with nested module objects
to provide a clean interface while organizing code into manageable modules.
"""

import re
import xml.etree.ElementTree as ET
from xml.dom import minidom
from typing import Dict, Any, List, Optional, Tuple, Union
import os
import copy
import math
from pathlib import Path

# Import modules
from .modules.domain import DomainModule
from .modules.substrates import SubstrateModule
from .modules.cell_types import CellTypeModule
from .modules.cell_rules import CellRulesModule
from .modules.physiboss import PhysiBoSSModule
from .modules.roadrunner import RoadRunnerModule
from .modules.intracellular import IntracellularModule
from .modules.options import OptionsModule
from .modules.initial_conditions import InitialConditionsModule
from .modules.save_options import SaveOptionsModule
from .xml_loader import XMLLoader
from .xml_layout import capture_layout, apply_layout


class PhysiCellConfig:
    """
    Main PhysiCell configuration class using modular composition.
    
    This class provides a single interface for building PhysiCell XML configurations
    while delegating functionality to specialized modules for maintainability.
    """
    
    def __init__(self):
        """Initialize the configuration with all modules."""
        # Initialize modules with reference to this config
        self.domain = DomainModule(self)
        self.substrates = SubstrateModule(self)
        self.cell_types = CellTypeModule(self)
        self.cell_rules = CellRulesModule(self)
        self.physiboss = PhysiBoSSModule(self)
        self.roadrunner = RoadRunnerModule(self)
        self.intracellular = IntracellularModule(self)
        self.options = OptionsModule(self)
        self.initial_conditions = InitialConditionsModule(self)
        self.save_options = SaveOptionsModule(self)
        self.xml_attributes = {'version': 'devel-version'}
        self._xml_layout = None
        self._element_attributes = []

        # User parameters (automatically include PhysiCell standard parameters)
        self.user_parameters = {}
        self._add_standard_user_parameters()
        
        # Add default substrate if none are present
        self._ensure_default_substrate()
        
        # Default XML element order
        self.xml_order = [
            'domain', 'overall', 'parallel', 'save', 'options', 
            'microenvironment_setup', 'cell_definitions', 'initial_conditions', 
            'cell_rules', 'user_parameters'
        ]

    def set_xml_order(self, order: List[str]) -> None:
        """Set the order of top-level XML elements."""
        self.xml_order = order

    def use_xml_layout(self, template) -> None:
        """Select an existing XML shape/order without importing model values.

        Only tags, identifying attributes, attribute names, and child order
        are retained. Values always come from this configuration. Extra default
        nodes/attributes are omitted; missing required generated data raises an
        error. Pass ``None`` to return to the standard complete output format.
        """
        self._xml_layout = None if template is None else capture_layout(template)

    def set_element_attributes(self, xpath: str, attributes: Dict[str, str]) -> None:
        """Explicitly configure XML metadata for matching generated elements."""
        self._element_attributes.append((xpath, dict(attributes)))
    
    @classmethod
    def from_xml(cls, filename: Union[str, Path]) -> 'PhysiCellConfig':
        """Create PhysiCellConfig instance from XML file.
        
        Args:
            filename: Path to PhysiCell XML configuration file
            
        Returns:
            New PhysiCellConfig instance with loaded configuration
            
        Example:
            config = PhysiCellConfig.from_xml("PhysiCell_settings.xml")
        """
        config = cls()
        config.load_xml(filename)
        return config
        
    @classmethod  
    def from_xml_string(cls, xml_content: str) -> 'PhysiCellConfig':
        """Create PhysiCellConfig instance from XML string.
        
        Args:
            xml_content: XML configuration as string
            
        Returns:
            New PhysiCellConfig instance with loaded configuration
        """
        config = cls()
        config.load_xml_string(xml_content)
        return config
        
    def load_xml(self, filename: Union[str, Path], merge: bool = False) -> None:
        """Load XML configuration into existing instance.
        
        Args:
            filename: Path to XML file
            merge: If True, merge with existing config. If False, replace.
        """
        candidate = self.copy() if merge else type(self)()
        loader = XMLLoader(candidate, merge=merge)
        loader.load_from_file(filename)
        self._adopt(candidate)
    
    def validate_xml_file(self, filename: Union[str, Path]) -> Tuple[bool, str]:
        """Validate that an XML file is a valid PhysiCell configuration.
        
        Args:
            filename: Path to XML file to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        loader = XMLLoader(self)
        return loader.validate_physicell_xml(filename)
        
    def load_xml_string(self, xml_content: str, merge: bool = False) -> None:
        """Load XML from string into existing instance.
        
        Args:
            xml_content: XML configuration as string
            merge: If True, merge with existing config. If False, replace.
        """
        candidate = self.copy() if merge else type(self)()
        loader = XMLLoader(candidate, merge=merge)
        loader.load_from_string(xml_content)
        self._adopt(candidate)
        
    def copy(self) -> 'PhysiCellConfig':
        """Create deep copy of configuration.
        
        Returns:
            New PhysiCellConfig instance with identical configuration
        """
        return copy.deepcopy(self)

    def _adopt(self, candidate: 'PhysiCellConfig') -> None:
        """Commit a successfully loaded candidate and rebind its modules."""
        self.__dict__ = candidate.__dict__
        for module in self.__dict__.values():
            if getattr(module, '_config', None) is candidate:
                module._config = self

    def _reset_to_defaults(self) -> None:
        """Reset configuration to default state."""
        self._adopt(type(self)())
    
    def _add_standard_user_parameters(self) -> None:
        """Initialize standard user parameters that appear in PhysiCell templates."""
        # number_of_cells is a standard parameter used for initial cell placement
        # If users specify their own cell.csv for initial conditions, this should be 0
        self.user_parameters['number_of_cells'] = {
            'value': 5,  # Default to 5 cells, common in PhysiCell examples
            'units': 'none',
            'description': 'initial number of cells (for each cell type)',
            'type': 'int'
        }
    
    def _ensure_default_substrate(self) -> None:
        """Ensure a default 'substrate' is present if no substrates are explicitly added."""
        # This will be called after initialization and before XML generation
        # to ensure there's always at least one substrate for cell secretion/chemotaxis
        pass
    
    def _add_default_substrate_if_needed(self) -> None:
        """Add default substrate if none are present before XML generation."""
        if not self.substrates.get_substrates():
            # Load default substrate parameters from config
            from .modules.config_loader import config_loader
            substrate_defaults = config_loader.get_substrate_defaults("substrate")
            
            self.substrates.add_substrate(
                name="substrate",
                diffusion_coefficient=substrate_defaults.get('diffusion_coefficient', 100000.0),
                decay_rate=substrate_defaults.get('decay_rate', 10.0),
                initial_condition=substrate_defaults.get('initial_condition', 0.0),
                dirichlet_enabled=substrate_defaults.get('dirichlet_boundary_condition', {}).get('enabled', False),
                dirichlet_value=substrate_defaults.get('dirichlet_boundary_condition', {}).get('value', 0.0),
                units="dimensionless",
                initial_units="mmHg"
            )
    
    # ===========================================
    # User Parameters (legacy compatibility)
    # ===========================================
    
    def add_user_parameter(self, name: str, value: Any, units: str = "dimensionless",
                          description: str = "", parameter_type: str = "double") -> None:
        """Add a user parameter."""
        self.user_parameters[name] = {
            'value': value,
            'units': units,
            'description': description,
            'type': parameter_type
        }
    
    def set_number_of_cells(self, count: int) -> None:
        """
        Set the number of cells for initial placement.
        
        Args:
            count: Number of cells to place initially for each cell type.
                   Set to 0 if using custom cell.csv file for initial conditions.
        """
        if not isinstance(count, int) or count < 0:
            raise ValueError("number_of_cells must be a non-negative integer")
        
        self.user_parameters['number_of_cells']['value'] = count
    
    # ===========================================
    # Convenience methods for common operations
    # ===========================================
    
    def setup_basic_simulation(self, x_range: Tuple[float, float] = (-500, 500),
                              y_range: Tuple[float, float] = (-500, 500),
                              mesh_spacing: float = 20.0,
                              max_time: float = 8640.0) -> None:
        """Setup a basic simulation with common parameters."""
        # Set domain
        self.domain.set_bounds(x_range[0], x_range[1], y_range[0], y_range[1])
        self.domain.set_mesh(mesh_spacing, mesh_spacing)
        self.domain.set_2D(True)
        
        # Set basic options
        self.options.set_max_time(max_time)
        
        # Set basic save options
        self.save_options.set_output_folder('./output')
        self.save_options.set_full_data_options(interval=60.0, enable=True)
        self.save_options.set_svg_options(interval=60.0, enable=True)
    
    def add_simple_substrate(self, name: str, diffusion_coeff: float = 1000.0,
                           decay_rate: float = 0.1, initial_value: float = 0.0) -> None:
        """Add a simple substrate with common parameters."""
        self.substrates.add_substrate(
            name=name,
            diffusion_coefficient=diffusion_coeff,
            decay_rate=decay_rate,
            initial_condition=initial_value
        )
    
    def add_simple_cell_type(self, name: str, secretion_substrate: str = None,
                           secretion_rate: float = 0.0, motile: bool = False) -> None:
        """Add a simple cell type with common parameters."""
        self.cell_types.add_cell_type(name)
        
        if secretion_substrate and secretion_rate > 0:
            self.cell_types.add_secretion(name, secretion_substrate, secretion_rate)
        
        if motile:
            self.cell_types.set_motility(name, speed=1.0, persistence_time=1.0, enabled=True)
    
    # ===========================================
    # XML Generation
    # ===========================================
    
    def _add_overall_settings(self, root: ET.Element) -> None:
        overall_elem = ET.SubElement(root, "overall")
        max_time_elem = ET.SubElement(overall_elem, "max_time", units="min")
        max_time_elem.text = str(self.options.options['max_time'])
        
        time_units_elem = ET.SubElement(overall_elem, "time_units")
        time_units_elem.text = self.options.options['time_units']
        
        space_units_elem = ET.SubElement(overall_elem, "space_units")
        space_units_elem.text = self.options.options['space_units']
        
        dt_diffusion_elem = ET.SubElement(overall_elem, "dt_diffusion", units="min")
        dt_diffusion_elem.text = str(self.options.options['dt_diffusion'])
        
        dt_mechanics_elem = ET.SubElement(overall_elem, "dt_mechanics", units="min")
        dt_mechanics_elem.text = str(self.options.options['dt_mechanics'])
        
        dt_phenotype_elem = ET.SubElement(overall_elem, "dt_phenotype", units="min")
        dt_phenotype_elem.text = str(self.options.options['dt_phenotype'])

    def _add_parallel_settings(self, root: ET.Element) -> None:
        parallel_elem = ET.SubElement(root, "parallel")
        omp_num_threads_elem = ET.SubElement(parallel_elem, "omp_num_threads")
        omp_num_threads_elem.text = str(self.options.options['omp_num_threads'])

    def _add_user_parameters(self, root: ET.Element) -> None:
        if self.user_parameters:
            user_params_elem = ET.SubElement(root, "user_parameters")
            for name, param in self.user_parameters.items():
                param_elem = ET.SubElement(user_params_elem, name)
                param_elem.set("type", param['type'])
                param_elem.set("units", param['units'])
                param_elem.set("description", param['description'])
                param_elem.text = str(param['value'])

    def generate_xml(self) -> str:
        """Generate XML without modifying the source configuration."""
        return self.copy()._generate_xml()

    def _generate_xml(self) -> str:
        """Normalize an isolated configuration and serialize it."""
        # Ensure default substrate exists if no substrates are defined
        self._add_default_substrate_if_needed()
        
        # Update all cell types to reflect current substrate configuration
        # This must happen after substrate setup
        for cell_type_name in self.cell_types.cell_types.keys():
            self.cell_types._update_secretion_for_all_substrates(cell_type_name)

        # Populate interaction/transformation rates for all defined cell types
        self.cell_types.update_all_cell_types_for_interactions()
        
        # Create root element
        root = ET.Element("PhysiCell_settings")
        root.attrib.update(self.xml_attributes)
        
        # Add elements in the correct order
        for section in self.xml_order:
            if section == 'domain':
                self.domain.add_to_xml(root)
            elif section == 'overall':
                self._add_overall_settings(root)
            elif section == 'parallel':
                self._add_parallel_settings(root)
            elif section == 'save':
                self.save_options.add_to_xml(root)
            elif section == 'options':
                self.options.add_to_xml(root)
            elif section == 'microenvironment_setup':
                self.substrates.add_to_xml(root)
            elif section == 'cell_definitions':
                self.cell_types.add_to_xml(root)
            elif section == 'initial_conditions':
                self.initial_conditions.add_to_xml(root)
            elif section == 'cell_rules':
                self.cell_rules.add_to_xml(root)
            elif section == 'user_parameters':
                self._add_user_parameters(root)
        
        for xpath, attributes in self._element_attributes:
            elements = root.findall(xpath)
            if not elements:
                raise ValueError(f'No generated XML element matches {xpath!r}')
            for element in elements:
                element.attrib.update(attributes)
        if self._xml_layout is not None:
            root = apply_layout(root, self._xml_layout)

        # Check the final shape: layouts/attribute selection must not undo native ordering.
        cells = root.findall('./cell_definitions/cell_definition')
        defaults = [cell for cell in cells if cell.get('name') == 'default' or cell.get('ID') == '0']
        if len(defaults) > 1:
            raise ValueError('Final XML has ambiguous native default cells')
        if defaults and cells[0] is not defaults[0]:
            raise ValueError("Final XML must emit the native default cell '%s' first; adjust the XML layout" % defaults[0].get('name'))

        self.roadrunner.check_emitted_maps(root)

        # Convert to pretty XML string
        rough_string = ET.tostring(root, 'unicode')
        reparsed = minidom.parseString(rough_string)
        pretty_xml = reparsed.toprettyxml(indent="    ")

        # Remove XML declaration if present (to match PhysiCell examples)
        if pretty_xml.startswith('<?xml'):
            pretty_xml = pretty_xml.split('\n', 1)[1]

        # Add blank line after root element opening tag (PhysiCell style)
        first_newline = pretty_xml.index('\n')
        pretty_xml = pretty_xml[:first_newline + 1] + '\n' + pretty_xml[first_newline + 1:]

        # Add extra newlines between top-level elements to match PhysiCell style
        # We iterate through the expected order and add newlines before sections (except the first one)
        for i, section in enumerate(self.xml_order):
            if i > 0:
                # Most sections map directly to tag names
                tag_name = section

                # Perform replacement for the opening tag with correct indentation
                # This handles both <tag> and <tag ...>
                pretty_xml = pretty_xml.replace(f'\n    <{tag_name}', f'\n\n    <{tag_name}')

        # Add space before /> in self-closing tags to match PhysiCell style
        pretty_xml = re.sub(r'(?<! )/>', ' />', pretty_xml)

        return pretty_xml
    
    def save_xml(self, filename: str) -> None:
        """Save the XML configuration to a file."""
        xml_content = self.generate_xml()
        
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(filename) if os.path.dirname(filename) else '.', exist_ok=True)
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(xml_content)
    
    # ===========================================
    # Information and validation methods
    # ===========================================
    
    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the current configuration."""
        return {
            'domain': self.domain.get_info(),
            'substrates': list(self.substrates.get_substrates().keys()),
            'cell_types': list(self.cell_types.get_cell_types().keys()),
            'user_parameters': list(self.user_parameters.keys()),
            'num_rules': len(self.cell_rules.get_rules()),
            'num_rulesets': len(self.cell_rules.get_rulesets()),
            'physiboss_enabled': self.physiboss.is_enabled(),
            'roadrunner_enabled': 'roadrunner' in self.intracellular.get_backends().values(),
            'intracellular_backends': self.intracellular.get_backends(),
            'initial_conditions': len(self.initial_conditions.get_conditions()),
            'options': self.options.get_options(),
            'save_options': self.save_options.get_save_options()
        }
    
    def validate(self) -> List[str]:
        """Validate the configuration and return list of issues."""
        issues = []
        
        # Check if we have at least one substrate
        if not self.substrates.get_substrates():
            issues.append("No substrates defined")
        
        # Check if we have at least one cell type
        if not self.cell_types.get_cell_types():
            issues.append("No cell types defined")
        
        def numeric(value, path):
            try:
                number = float(value)
                if isinstance(value, bool) or not math.isfinite(number):
                    raise ValueError()
                return number
            except (ValueError, TypeError, OverflowError):
                issues.append(f'{path} must be a finite number')
                return None

        domain_info = self.domain.get_info()
        for axis in ('x', 'y', 'z'):
            lower = numeric(domain_info[axis + '_min'], 'domain.' + axis + '_min')
            upper = numeric(domain_info[axis + '_max'], 'domain.' + axis + '_max')
            if lower is not None and upper is not None and lower >= upper:
                issues.append(f'Domain {axis}_min must be less than {axis}_max')
        for field in ('dx', 'dy', 'dz'):
            value = numeric(domain_info[field], 'domain.' + field)
            if value is not None and value <= 0:
                issues.append(f'{field} mesh spacing must be positive')
        options = self.options.get_options()
        for field in ('dt_diffusion', 'dt_mechanics', 'dt_phenotype', 'max_time'):
            value = numeric(options[field], 'options.' + field)
            if value is not None and value <= 0:
                issues.append(f'{field} must be positive')
        threads = options['omp_num_threads']
        if isinstance(threads, bool) or not isinstance(threads, int) or threads < 1:
            issues.append('omp_num_threads must be a positive integer')

        def check_finite(value, path):
            if isinstance(value, dict):
                for key, child in value.items():
                    check_finite(child, f'{path}.{key}')
            elif isinstance(value, (list, tuple)):
                for index, child in enumerate(value):
                    check_finite(child, f'{path}[{index}]')
            elif isinstance(value, float) and not math.isfinite(value):
                issues.append(f'{path} must be finite')

        check_finite(self.substrates.substrates, 'substrates')
        check_finite(self.cell_types.cell_types, 'cell_types')
        known_substrates = set(self.substrates.substrates)
        for name, substrate in self.substrates.substrates.items():
            for field in ('diffusion_coefficient', 'decay_rate'):
                try:
                    self.substrates._validate_non_negative_number(substrate[field], field)
                except ValueError as exc:
                    issues.append(f"Substrate '{name}': {exc}")
        cell_ids = [data['ID'] for data in self.cell_types.cell_types.values()]
        substrate_ids = [data['id'] for data in self.substrates.substrates.values()]
        if len(cell_ids) != len(set(cell_ids)):
            issues.append('Cell IDs must be unique')
        if len(substrate_ids) != len(set(substrate_ids)):
            issues.append('Substrate IDs must be unique')
        for name, data in self.cell_types.cell_types.items():
            phenotype = data['phenotype']
            for substrate in phenotype['secretion']:
                if substrate not in known_substrates and substrate != 'substrate':
                    issues.append(f"Cell '{name}' secretion references unknown substrate '{substrate}'")
            motility = phenotype['motility']
            basic = motility.get('chemotaxis', {})
            if basic.get('enabled') and basic.get('substrate') not in known_substrates:
                issues.append(f"Cell '{name}' chemotaxis references unknown substrate '{basic.get('substrate')}'")
            advanced = motility.get('advanced_chemotaxis', {})
            if advanced.get('enabled'):
                for substrate in advanced.get('chemotactic_sensitivities', {}):
                    if substrate not in known_substrates:
                        issues.append(f"Cell '{name}' advanced chemotaxis references unknown substrate '{substrate}'")
            containers = [phenotype['cell_interactions'].get(field, {})
                          for field in ('attack_rates', 'fusion_rates', 'live_phagocytosis_rates')]
            containers.append(phenotype['cell_transformations'].get('transformation_rates', {}))
            for rates in containers:
                for target, rate in rates.items():
                    if target not in self.cell_types.cell_types and not (target == 'default' and rate == 0):
                        issues.append(f"Cell '{name}' interaction references unknown cell '{target}'")
            model = phenotype.get('intracellular', {})
            if model.get('type') == 'maboss':
                for field in ('bnd_filename', 'cfg_filename'):
                    if not str(model.get(field, '')).strip():
                        issues.append(f"PhysiBoSS cell '{name}': missing {field}")
                settings = model.get('settings', {})
                for field in ('intracellular_dt', 'scaling', 'time_stochasticity', 'start_time'):
                    if field in settings:
                        validator = (self.physiboss._validate_positive_number
                                     if field in ('intracellular_dt', 'scaling')
                                     else self.physiboss._validate_non_negative_number)
                        try:
                            validator(settings[field], field)
                        except ValueError as exc:
                            issues.append(f"PhysiBoSS cell '{name}': {exc}")
            elif model and model.get('type') != 'roadrunner':
                issues.append(f"Cell '{name}' uses unsupported intracellular backend '{model.get('type')}'; XML is preserved")
        issues.extend(self.cell_rules.validate_rules())
        issues.extend(self.roadrunner.validate())
        return issues



    # ===========================================
    # Parallel settings
    # ===========================================
    
    def set_parallel_settings(self, omp_num_threads: int = 4) -> None:
        """Set parallel processing settings."""
        if omp_num_threads < 1:
            raise ValueError("omp_num_threads must be at least 1")
        self.options.options['omp_num_threads'] = omp_num_threads


# Create a convenient alias for backward compatibility
Config = PhysiCellConfig
