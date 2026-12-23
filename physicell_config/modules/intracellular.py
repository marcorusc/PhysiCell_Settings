"""Dispatch intracellular XML by backend without coercing unknown types."""

from copy import deepcopy


class IntracellularModule:
    def __init__(self, config):
        self._config = config

    def parse_model(self, phenotype, element):
        backend = element.get('type', 'maboss')
        if backend == 'maboss':
            self._config.cell_types._parse_maboss(phenotype, element)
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
            self._config.roadrunner.add_model_xml(parent, model)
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
