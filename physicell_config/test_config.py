"""Installed configuration validation command and no-argument smoke check."""

import argparse
import sys
import xml.etree.ElementTree as ET

from . import PhysiCellConfig, __version__
from .xml_loader import XMLLoadingError


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validate PhysiCell settings.')
    parser.add_argument('filename', nargs='?', help='PhysiCell settings XML; omit for a package smoke check')
    args = parser.parse_args(argv)
    try:
        if args.filename:
            config = PhysiCellConfig.from_xml(args.filename)
        else:
            config = PhysiCellConfig()
            config.substrates.add_substrate('oxygen')
            config.cell_types.add_cell_type('default')
            ET.fromstring(config.generate_xml())
        issues = config.validate()
        if issues:
            for issue in issues:
                print(issue, file=sys.stderr)
            return 1
        print(f'Configuration checks passed (physicell-settings {__version__}).')
        return 0
    except (OSError, ValueError, XMLLoadingError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
