"""Explicit XML shape selection without borrowing a template's model values."""

from pathlib import Path
import xml.etree.ElementTree as ET


IDENTITY_ATTRIBUTES = ('name', 'ID', 'code', 'index', 'start_index', 'end_index',
                       'substrate', 'PC_substrate', 'PC_custom_data', 'PC_phenotype',
                       'physicell_name', 'intracellular_name', 'type')


def capture_layout(template):
    """Capture tags, identities, attribute names, and child order; discard text."""
    if isinstance(template, ET.Element):
        root = template
    elif isinstance(template, str) and template.lstrip().startswith('<'):
        root = ET.fromstring(template)
    else:
        root = ET.parse(Path(template)).getroot()
    if root.tag != 'PhysiCell_settings':
        raise ValueError('An XML layout must describe PhysiCell_settings')

    def capture(element):
        return {
            'tag': element.tag,
            'identity': {key: element.get(key) for key in IDENTITY_ATTRIBUTES if key in element.attrib},
            'attributes': tuple(element.attrib),
            'children': [capture(child) for child in element],
        }
    return capture(root)


def apply_layout(source, layout, path=''):
    """Select generated nodes/attributes in layout order, failing on missing data.

    No template text or scientific attribute values are retained or supplied.
    Omitted generated nodes are deliberately excluded from this export.
    """
    path += '/' + layout['tag']
    for name in layout['attributes']:
        if name not in source.attrib:
            raise ValueError(f'XML layout needs an unconfigured attribute: {path}@{name}')
    result = ET.Element(source.tag, {name: source.get(name) for name in layout['attributes']})
    result.text = source.text
    available = list(source)
    for child in layout['children']:
        match = next((element for element in available if element.tag == child['tag']
                      and all(element.get(key) == value for key, value in child['identity'].items())), None)
        if match is None:
            raise ValueError(f"XML layout needs an unconfigured element: {path}/{child['tag']} {child['identity']}")
        available.remove(match)
        result.append(apply_layout(match, child, path))
    return result
