"""Opt-in native regression for the unmodified PhysiCell 1.14.2 ODE energy sample.

Requires an already built upstream ``ode_energy`` executable and native SDK.
Runs the complete example, a repeat control, and a deterministic one-thread pair.
No simulation code, SBML, duration, seed, mesh, or scientific rates are changed.
"""

import argparse
from array import array
import ctypes
from decimal import Decimal, InvalidOperation
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import time
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audit.native_run_manifest import (MANIFEST, complete_manifest, execution_identity,
                                       save_manifest, start_manifest, validate_manifest)
spec = importlib.util.spec_from_file_location('ode_energy_example', ROOT / 'examples/generate_ode_energy.py')
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)

RELEASE_COMMIT = 'dbd3499250141b27600e91e501c54c46f68f2763'
WALL_TIME = re.compile(r'^\d+ days, \d+ hours, \d+ minutes, and [\d.eE+-]+ seconds$')


def semantic(element):
    """Compare every tag, attribute, value and child position; normalize numbers."""
    value = (element.text or '').strip()
    try:
        value = Decimal(value)
    except InvalidOperation:
        pass
    return element.tag, element.attrib, value, [semantic(child) for child in element]


def normalized_output_xml(path):
    root = ET.parse(path).getroot()
    if root.tag == 'MultiCellDS':
        metadata = root.find('metadata')
        for tag in ('current_runtime', 'created', 'last_modified'):
            for element in list(metadata.findall(tag)):
                metadata.remove(element)
    elif root.tag == '{http://www.w3.org/2000/svg}svg':
        for element in root.iter('{http://www.w3.org/2000/svg}text'):
            if WALL_TIME.fullmatch((element.text or '').strip()):
                element.text = 'WALL_CLOCK_RUNTIME'
    return semantic(root)


def read_mat4(path):
    """Read PhysiCell's real, little-endian double MAT-v4 matrices, without SciPy."""
    matrices = []
    with Path(path).open('rb') as stream:
        while True:
            header = stream.read(20)
            if not header:
                break
            if len(header) != 20:
                raise ValueError('Truncated MAT header: ' + str(path))
            kind, rows, columns, imaginary, name_length = struct.unpack('<5i', header)
            if kind != 0 or imaginary or min(rows, columns) < 0 or name_length < 1:
                raise ValueError('Unsupported MAT-v4 encoding: ' + str(path))
            name = stream.read(name_length).rstrip(b'\0').decode('ascii')
            count = rows * columns
            data = stream.read(count * 8)
            if len(data) != count * 8:
                raise ValueError('Truncated MAT values: ' + str(path))
            values = array('d')
            values.frombytes(data)
            if sys.byteorder != 'little':
                values.byteswap()
            if not all(math.isfinite(value) for value in values):
                raise ValueError('Non-finite simulation state: ' + str(path))
            matrices.append((name, rows, columns, values))
    if not matrices:
        raise ValueError('No MAT matrices: ' + str(path))
    return matrices


def compare_outputs(left, right):
    """Strict numerical/artifact comparison; exclude only wall-clock metadata."""
    left, right = Path(left), Path(right)
    names = sorted(p.name for p in left.iterdir() if p.is_file())
    other = sorted(p.name for p in right.iterdir() if p.is_file())
    differences = []
    matrices = scalars = byte_identical = byte_identical_mats = 0
    for name in sorted(set(names) | set(other)):
        a, b = left / name, right / name
        if not a.exists() or not b.exists():
            differences.append(name)
            continue
        raw_equal = a.read_bytes() == b.read_bytes()
        byte_identical += int(raw_equal)
        if a.suffix == '.mat':
            aa, bb = read_mat4(a), read_mat4(b)
            matrices += len(aa)
            byte_identical_mats += int(raw_equal)
            scalars += sum(len(item[3]) for item in aa)
            equal = aa == bb
        elif a.suffix in ('.xml', '.svg'):
            equal = normalized_output_xml(a) == normalized_output_xml(b)
        else:
            equal = a.read_bytes() == b.read_bytes()
        if not equal:
            differences.append(name)
    return dict(equal=not differences, files=len(names), matrices=matrices,
                byte_identical_files=byte_identical, byte_identical_mat_files=byte_identical_mats,
                numerical_values=scalars, differing_files=len(differences),
                first_differences=differences[:12])


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(block)
    return checksum.hexdigest()


def sdk_version(library):
    native = ctypes.CDLL(str(library))
    native.getVersionStr.restype = ctypes.c_char_p
    return native.getVersionStr().decode('utf-8')


def run_summary(run):
    output = run / 'output'
    stems = ['initial', 'final'] + ['output{:08d}'.format(i) for i in range(49)]
    suffixes = ('.xml', '_cells.mat', '_microenvironment0.mat',
                '_attached_cells_graph.txt', '_cell_neighbor_graph.txt',
                '_spring_attached_cells_graph.txt')
    required = {stem + suffix for stem in stems for suffix in suffixes}
    required.update('snapshot{:08d}.svg'.format(i) for i in range(49))
    required.update(('initial.svg', 'final.svg', 'initial_mesh0.mat', 'random_seed.txt'))
    missing = sorted(name for name in required if not (output / name).is_file())
    if missing:
        raise ValueError('Missing full-duration outputs: ' + ', '.join(missing[:5]))
    for index in range(49):
        path = output / 'output{:08d}.xml'.format(index)
        timestamp = float(ET.parse(path).findtext('./metadata/current_time'))
        if abs(timestamp - 30 * index) > 0.02:
            raise ValueError('Incorrect saved simulation time: ' + str(path))
    initial = read_mat4(output / 'initial_cells.mat')[0]
    final = read_mat4(output / 'final_cells.mat')[0]
    final_xml = ET.parse(output / 'final.xml')
    final_time = float(final_xml.findtext('./metadata/current_time'))
    snapshots = len(list(output.glob('output*.xml')))
    if not 1440 <= final_time <= 1440.02 or snapshots != 49:
        raise ValueError('Incomplete full-duration simulation: ' + str(run))
    if initial[2] != 144:
        raise ValueError('Incorrect initial population: ' + str(run))
    if (output / 'random_seed.txt').read_text().strip() != '0':
        raise ValueError('Unexpected random seed: ' + str(run))
    labels = {label.text: int(label.get('index')) for label in final_xml.findall('.//labels/label')}
    intracellular = {}
    for name in ('intra_oxy', 'intra_glu', 'intra_lac', 'intra_energy'):
        index = labels[name]
        first, last = initial[3][index::initial[1]], final[3][index::final[1]]
        intracellular[name] = dict(initial_min=min(first), initial_max=max(first),
                                   final_min=min(last), final_max=max(last))
    energy = intracellular['intra_energy']
    if energy['initial_min'] == energy['initial_max'] == energy['final_min'] == energy['final_max']:
        raise ValueError('No intracellular energy evolution observed: ' + str(run))
    return dict(final_time_minutes=final_time, saved_time_points=snapshots,
                initial_cells=initial[2], final_cells=final[2],
                intracellular_ranges=intracellular,
                settings_sha256=digest(run / 'config/PhysiCell_settings.xml'))


def prepare_and_run(source, executable, sdk_lib, run, xml, identity):
    if run.exists():
        raise FileExistsError('Use a fresh --work-dir or --reuse-runs: ' + str(run))
    run.mkdir(parents=True)
    shutil.copytree(source / 'sample_projects_intracellular/ode/ode_energy/config', run / 'config')
    (run / 'config/PhysiCell_settings.xml').write_text(xml, encoding='utf-8')
    (run / 'output').mkdir()
    environment = os.environ.copy()
    environment['LD_LIBRARY_PATH'] = str(sdk_lib) + os.pathsep + environment.get('LD_LIBRARY_PATH', '')
    threads = int(ET.fromstring(xml).findtext('./parallel/omp_num_threads'))
    manifest = start_manifest(run, identity, threads)
    start = time.monotonic()
    try:
        with (run / 'simulation.log').open('w') as log:
            subprocess.run([str(executable), 'config/PhysiCell_settings.xml'], cwd=run,
                           env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
        if execution_identity(source, executable, sdk_lib, identity['versions'], ROOT) != identity:
            raise ValueError('Execution inputs changed during simulation: ' + str(run))
        complete_manifest(run, manifest, run_summary(run))
    except Exception as exc:
        manifest.update(status='failed', error=str(exc),
                        finished_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
        save_manifest(run, manifest)
        raise
    print('{} finished in {:.2f}s'.format(run.name, time.monotonic() - start), flush=True)


def deterministic_verdict(single_equal, parallel_equal, repeat_equal):
    """Call only after all five runs pass completeness and integrity checks."""
    return dict(passed=bool(single_equal),
                multithreaded_variability_observed=not repeat_equal,
                investigate_multithreaded_discrepancy=not parallel_equal and repeat_equal)


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--physicell-source', type=Path, required=True)
    parser.add_argument('--executable', type=Path, required=True)
    parser.add_argument('--sdk-lib-dir', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--reuse-runs', action='store_true', help='Validate and compare five existing runs')
    return parser


def asset_hashes(directory):
    """Inventory every runtime asset recursively, including nested settings names."""
    return {str(path.relative_to(directory)): digest(path)
            for path in sorted(directory.rglob('*')) if path.is_file()}


def check_run_assets(assets, run):
    expected = asset_hashes(assets)
    actual = asset_hashes(run / 'config')
    # Only the generated top-level settings have a separate semantic comparison.
    expected.pop('PhysiCell_settings.xml', None)
    actual.pop('PhysiCell_settings.xml', None)
    changed = sorted(name for name in expected.keys() | actual.keys()
                     if expected.get(name) != actual.get(name))
    if changed:
        raise ValueError('Run asset inventory differs for ' + str(run) + ': ' + ', '.join(changed))


def verify(args):
    source, executable = args.physicell_source.resolve(), args.executable.resolve()
    sdk_lib, work = args.sdk_lib_dir.resolve(), args.work_dir.resolve()
    native_version = sdk_version(sdk_lib / 'libroadrunner_c_api.so')
    if native_version != '2.12.0':
        raise ValueError('This pinned regression requires RoadRunner 2.12.0, got ' + native_version)
    if (source / 'VERSION.txt').read_text().strip() != '1.14.2':
        raise ValueError('This pinned regression requires PhysiCell 1.14.2')
    assets = source / 'sample_projects_intracellular/ode/ode_energy/config'
    original = (assets / 'PhysiCell_settings.xml').read_text()
    expected = ET.fromstring(original)
    if semantic(expected) != semantic(ET.parse(example.REFERENCE).getroot()):
        raise ValueError('Upstream sample differs from the pinned 1.14.2 fixture')
    for node in expected.findall('.//intracellular/sbml_filename'):
        filename = (node.text or '').strip()
        if not filename or not (assets.parent / filename).is_file():
            raise ValueError('Required upstream SBML asset is missing: ' + filename)
    config = example.create_ode_energy_config()
    generated = config.generate_xml()
    if semantic(ET.fromstring(generated)) != semantic(expected):
        raise ValueError('Python reconstruction differs from the upstream model')
    configurations = {'reference': original, 'generated': generated, 'reference-repeat': original}
    one_thread = {}
    for name, text in [('reference-single', original), ('generated-single', generated)]:
        tree = ET.fromstring(text)
        tree.find('./parallel/omp_num_threads').text = '1'
        one_thread[name] = ET.tostring(tree, encoding='unicode')
    configurations.update(one_thread)
    identity = execution_identity(source, executable, sdk_lib,
                                  dict(physicell='1.14.2', native_sdk=native_version,
                                       python=platform.python_version(), platform=platform.platform()), ROOT)
    summaries = {}
    manifests = {}
    run_directories = {}
    run_ids = {}
    for name, xml in configurations.items():
        run = work / 'runs' / name
        resolved = run.resolve()
        if resolved in run_directories:
            raise ValueError('Run roles ' + run_directories[resolved] + ' and ' + name +
                             ' share the same resolved directory: ' + str(resolved))
        run_directories[resolved] = name
        if not args.reuse_runs:
            prepare_and_run(source, executable, sdk_lib, run, xml, identity)
        if semantic(ET.parse(run / 'config/PhysiCell_settings.xml').getroot()) != semantic(ET.fromstring(xml)):
            raise ValueError('Run settings changed: ' + name)
        check_run_assets(assets, run)
        manifests[name] = validate_manifest(run, identity, int(ET.fromstring(xml).findtext('./parallel/omp_num_threads')))
        run_id = manifests[name]['run_id']
        if run_id in run_ids:
            raise ValueError('Run roles ' + run_ids[run_id] + ' and ' + name +
                             ' share execution run_id: ' + run_id)
        run_ids[run_id] = name
        summaries[name] = run_summary(run)
        if manifests[name]['completion'] != summaries[name]:
            raise ValueError('Run completion summary changed: ' + name)
    comparisons = {}
    for name, left, right in (
            ('original_threads_reference_vs_generated', 'reference', 'generated'),
            ('original_threads_repeat_control', 'reference', 'reference-repeat'),
            ('single_thread_reference_vs_generated', 'reference-single', 'generated-single')):
        comparisons[name] = compare_outputs(work / 'runs' / left / 'output', work / 'runs' / right / 'output')
    # An unequal multithreaded pair is reported, never declared trajectory-equivalent.
    # The single-thread pair is the deterministic acceptance gate.
    verdict = deterministic_verdict(
        comparisons['single_thread_reference_vs_generated']['equal'],
        comparisons['original_threads_reference_vs_generated']['equal'],
        comparisons['original_threads_repeat_control']['equal'])
    passed = verdict['passed']
    report = dict(schema_version=2, provenance_verified=True, verdict=verdict, passed=passed,
        tested_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        reused_existing_runs=args.reuse_runs,
        example='sample_projects_intracellular/ode/ode_energy',
        physicell_version=(source / 'VERSION.txt').read_text().strip(),
        expected_release_commit=RELEASE_COMMIT, source_identity=identity['source_identity'],
        platform=platform.platform(),
        native_sdk_version=native_version, executable_sha256=identity['executable_sha256'],
        native_library_sha256=identity['native_libraries_sha256']['libroadrunner_c_api.so'],
        native_libraries_sha256=identity['native_libraries_sha256'],
        settings_package_sources_sha256=identity['settings_package_sources_sha256'],
        run_manifests=manifests,
        upstream_assets_sha256=asset_hashes(assets),
        sample_sources_sha256={str(p.relative_to(source)): digest(p)
                               for p in sorted(assets.parent.rglob('*'))
                               if p.is_file() and p.suffix in ('.cpp', '.h')},
        settings_elements=sum(1 for _ in expected.iter()), settings_semantically_equal=True,
        normalization=['XML comments/formatting and numeric text notation',
                       'MultiCellDS metadata/current_runtime, created, last_modified',
                       'SVG elapsed-wall-time footer only'],
        runs=summaries, comparisons=comparisons,
        acceptance='Exact equality of every saved numerical value and remaining artifact in the one-thread pair; original 10-thread comparisons reported separately.')
    write_report(args.report, report)
    print(json.dumps(comparisons, indent=2))
    return 0 if passed else 1


def write_report(path, report):
    """Replace success/failure reports atomically after the full JSON is written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=str(path.parent),
                                         prefix=path.name + '.', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2)
            stream.write('\n')
        temporary.replace(path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main(argv=None):
    args = argument_parser().parse_args(argv)
    try:
        return verify(args)
    except (OSError, ValueError, KeyError, ET.ParseError, subprocess.CalledProcessError) as exc:
        failure = dict(schema_version=2, passed=False, provenance_verified=False,
                       error=str(exc), reused_existing_runs=args.reuse_runs,
                       tested_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
        write_report(args.report, failure)
        print('Native verification failed: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
