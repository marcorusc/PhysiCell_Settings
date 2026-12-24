"""SBML asset checks and optional libRoadRunner authoring/export helpers.

The standard-library inspection is deliberately a structural check, not full
SBML schema/semantic validation. Solver loading is explicit and optional.
"""

import importlib
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple


class OptionalDependencyError(ImportError):
    """A requested native SBML operation needs the optional sbml extra."""


@dataclass
class SBMLValidationResult:
    path: Path
    issues: List[str] = field(default_factory=list)
    floating_species: Tuple[str, ...] = ()
    solver_checked: bool = False

    @property
    def valid(self):
        return not self.issues


def _roadrunner():
    try:
        return importlib.import_module('roadrunner')
    except ImportError as exc:
        raise OptionalDependencyError(
            'This operation requires libRoadRunner; install physicell-settings[sbml] '
            'in a Python/platform environment supported by libroadrunner.'
        ) from exc


def _sbml_model(root):
    if not root.tag.startswith('{http://www.sbml.org/sbml/') or not root.tag.endswith('}sbml'):
        raise ValueError('Expected a namespaced SBML document, not PhysiCell settings XML')
    namespace = root.tag.split('}', 1)[0] + '}'
    model = root.find(namespace + 'model')
    if model is None:
        raise ValueError('SBML document has no model element')
    return model, namespace


def validate_sbml(filename, species_ids=(), check_solver=False):
    """Inspect SBML and optionally load it in libRoadRunner.

    Mapping targets must be floating species. A successful structural check
    does not certify SBML consistency or PhysiCell execution compatibility.
    Missing optional dependencies raise :class:`OptionalDependencyError`.
    Other model/file failures are returned in ``result.issues``.
    """
    path = Path(filename).resolve()
    result = SBMLValidationResult(path)
    try:
        model, namespace = _sbml_model(ET.parse(path).getroot())
    except (OSError, ET.ParseError, ValueError) as exc:
        result.issues.append(f'Cannot read SBML file {path}: {exc}')
        return result
    species = model.findall(namespace + 'listOfSpecies/' + namespace + 'species')
    compartments = {item.get('id') for item in
                    model.findall(namespace + 'listOfCompartments/' + namespace + 'compartment')}
    ids = []
    floating = []
    for item in species:
        identifier = item.get('id', '')
        ids.append(identifier)
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', identifier) is None:
            result.issues.append(f"Invalid SBML species identifier '{identifier}'")
        if item.get('compartment') not in compartments:
            result.issues.append(f"Species '{identifier}' references an unknown compartment")
        if item.get('boundaryCondition', 'false').lower() not in ('true', '1'):
            floating.append(identifier)
    if len(ids) != len(set(ids)):
        result.issues.append('SBML species identifiers must be unique')
    result.floating_species = tuple(floating)
    if check_solver:
        module = _roadrunner()
        try:
            solver = module.RoadRunner(str(path))
            result.floating_species = tuple(solver.model.getFloatingSpeciesIds())
            result.solver_checked = True
        except Exception as exc:
            result.issues.append(f'libRoadRunner could not load SBML: {exc}')
    for identifier in species_ids:
        if identifier not in result.floating_species:
            result.issues.append(f"Mapping target '{identifier}' is not a floating SBML species")
    return result


def new_sbml_model(model_id='intracellular'):
    """Return a native RoadRunner model for its existing model-editing API.

    Configure units, compartments, species, parameters, and reactions using
    RoadRunner itself. This helper creates no biological assumptions.
    """
    if not isinstance(model_id, str) or re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', model_id) is None:
        raise ValueError('model_id must be a valid SBML identifier')
    document = ('<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">'
                '<model id="' + model_id + '"/></sbml>')
    return _roadrunner().RoadRunner(document)


def export_sbml(model, filename, current_state=False):
    """Write native RoadRunner model SBML, preserving initial values by default.

    Pass ``current_state=True`` only when the simulated state should become
    the exported initial state. Validation and writing precede atomic replace.
    """
    method = 'getCurrentSBML' if current_state else 'getSBML'
    if not callable(getattr(model, method, None)):
        raise TypeError(f'model must provide the RoadRunner {method}() method')
    document = getattr(model, method)()
    _sbml_model(ET.fromstring(document))
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.' + path.name + '.', delete=False) as stream:
            temporary = stream.name
            stream.write(document)
        os.replace(temporary, path)
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.unlink(temporary)
    return path
