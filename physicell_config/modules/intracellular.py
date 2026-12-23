"""Dispatch intracellular XML by backend without coercing unknown types."""

from copy import deepcopy


class IntracellularModule:
    def __init__(self, config):
        self._config = config

    def parse_model(self, phenotype, element, partial=False):
        backend = element.get('type', 'maboss')
        if backend == 'maboss':
            self._config.cell_types._parse_maboss(phenotype, element, partial=partial)
        elif backend == 'roadrunner':
            phenotype['intracellular'] = self._config.roadrunner.parse_xml(
                element, previous=phenotype.get('intracellular'))
        else:
            phenotype['intracellular'] = {'type': backend, 'raw_xml': deepcopy(element)}

    def add_model_xml(self, parent, cell_name):
        model = self._config.cell_types.cell_types[cell_name]['phenotype']['intracellular']
        backend = model.get('type', 'maboss')
        if backend == 'maboss':
            self._config.physiboss.add_intracellular_xml(parent, cell_name)
        elif backend == 'roadrunner':
            self._config.roadrunner.add_model_xml(parent, model, cell_name=cell_name)
        elif 'raw_xml' in model:
            parent.append(deepcopy(model['raw_xml']))
        else:
            raise ValueError(f"Unsupported intracellular backend '{backend}'")

    def get_backends(self):
        return {
            name: cell['phenotype']['intracellular'].get('type', 'maboss')
            for name, cell in self._config.cell_types.cell_types.items()
            if 'intracellular' in cell['phenotype']
        }

    def compatibility_warnings(self):
        """Warn when the native reader could initialize a cloned wrong solver."""
        cells = self._config.cell_types.cell_types
        backends = self.get_backends()
        defaults = [name for name, cell in cells.items()
                    if name == 'default' or cell.get('ID') == 0]
        warnings = []
        for name, backend in backends.items():
            parents = []
            explicit = cells[name].get('parent_type')
            if explicit and explicit != name:
                parents.append((explicit, 'configured'))
            # The writer materializes definitions without parent_type, so the
            # emitted child's native parent is still the effective default.
            parents.extend((parent, 'emitted implicit') for parent in defaults if parent != name)
            seen = set()
            for parent, context in parents:
                parent_backend = backends.get(parent)
                if parent in seen or parent_backend is None or parent_backend == backend:
                    continue
                seen.add(parent)
                warnings.append(
                    f"Cell '{name}' ({backend}): mixed backend inheritance from {context} "
                    f"parent '{parent}' ({parent_backend}) can initialize the parent's cloned solver "
                    'in PhysiCell 1.14.2. Use a model-free default; native mixed-addon dispatch is unverified.')
        return warnings
