"""Installed configuration validation command and no-argument smoke check."""

import argparse
import sys
import xml.etree.ElementTree as ET

from . import PhysiCellConfig, __version__
from .sbml import OptionalDependencyError
from .xml_loader import XMLLoadingError, XMLLoader


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validate PhysiCell settings and optional SBML assets.')
    parser.add_argument('filename', nargs='?', help='PhysiCell settings XML; omit for a package smoke check')
    parser.add_argument('--project-dir', help='Directory used to resolve SBML paths')
    parser.add_argument('--sbml-files', action='store_true', help='Inspect referenced SBML files')
    parser.add_argument('--solver', action='store_true', help='Also load SBML in optional libRoadRunner')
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
        if args.sbml_files or args.solver:
            issues.extend(config.roadrunner.validate(
                project_dir=args.project_dir, check_files=True, check_solver=args.solver))
        if issues:
            for issue in issues:
                print(issue, file=sys.stderr)
            return 1
        print(f'Configuration checks passed (physicell-settings {__version__}).')
        if args.filename:
            for warning in XMLLoader.source_order_warnings(ET.parse(args.filename).getroot()):
                print('Compatibility warning: ' + warning)
            for warning in config.roadrunner.compatibility_warnings():
                print('Compatibility warning: ' + warning)
        return 0
    except (OSError, ValueError, XMLLoadingError, OptionalDependencyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
