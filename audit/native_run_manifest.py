"""Execution-time identities for the optional native ODE regression.

Content inventories attest to files observed by the runner, not a reproducible
build or proof that an archive matches a Git revision.
"""
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
import subprocess
import time
import uuid


MANIFEST = 'run-manifest.json'


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(block)
    return checksum.hexdigest()


def inventory(directory):
    directory = Path(directory)
    return {str(path.relative_to(directory)): dict(bytes=path.stat().st_size, sha256=digest(path))
            for path in sorted(directory.rglob('*')) if path.is_file()}


def git_head(source):
    source = Path(source).resolve()
    try:
        root = subprocess.check_output(['git', '-C', str(source), 'rev-parse', '--show-toplevel'],
                                       stderr=subprocess.DEVNULL, text=True).strip()
        if Path(root).resolve() == source:
            return subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'],
                                                    stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    return None



def source_identity(source):
    source = Path(source).resolve()
    paths = set()
    for folder in ('core', 'BioFVM', 'modules', 'custom_modules',
                   'addons/libRoadrunner/src', 'sample_projects_intracellular/ode/ode_energy'):
        paths.update(path for path in (source / folder).rglob('*')
                     if path.is_file() and path.suffix in ('.cpp', '.h', '.hpp'))
    paths.update(source / name for name in ('main.cpp', 'Makefile', 'VERSION.txt') if (source / name).is_file())
    files = {str(path.relative_to(source)): digest(path) for path in sorted(paths)}
    return dict(kind='observed-content-inventory', observed_git_head=git_head(source),
                release_revision_verified=False, files_sha256=files,
                inventory_sha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())


def execution_identity(source, executable, sdk_lib, versions, package_source):
    libraries = {path.name: digest(path) for path in sorted(Path(sdk_lib).glob('*.so*')) if path.is_file()}
    if not libraries:
        raise ValueError('No native shared libraries found: ' + str(sdk_lib))
    package_files = {str(path.relative_to(package_source)): digest(path)
                     for folder in ('physicell_config', 'audit', 'examples')
                     for path in sorted((package_source / folder).rglob('*.py'))}
    return dict(executable_sha256=digest(executable), native_libraries_sha256=libraries,
                source_identity=source_identity(source), versions=versions,
                settings_package_sources_sha256=package_files)


def save_manifest(run, manifest):
    path = Path(run) / MANIFEST
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def start_manifest(run, identity, threads):
    manifest = dict(schema_version=1, run_id=str(uuid.uuid4()),
                    run_directory=str(Path(run).resolve()),
                    settings_package_git_head=git_head(Path(__file__).resolve().parents[1]),
                    started_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    finished_at_utc=None, status='running', threads=threads,
                    execution=identity, config_inventory=inventory(Path(run) / 'config'))
    save_manifest(run, manifest)
    return manifest


def complete_manifest(run, manifest, completion):
    if inventory(Path(run) / 'config') != manifest['config_inventory']:
        raise ValueError('Run configuration changed during execution: ' + str(run))
    manifest.update(status='complete', completion=completion,
                    output_inventory=inventory(Path(run) / 'output'),
                    finished_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    save_manifest(run, manifest)


def _validate_manifest_schema(manifest, run):
    def invalid(field):
        raise ValueError('Malformed run manifest field ' + field + ': ' + str(run))

    if not isinstance(manifest, dict):
        invalid('root (expected JSON object)')
    fields = dict(schema_version=int, run_id=str, run_directory=str,
                  started_at_utc=str, finished_at_utc=str, status=str, threads=int,
                  execution=dict, completion=dict, config_inventory=dict, output_inventory=dict)
    for field, kind in fields.items():
        value = manifest.get(field)
        if not isinstance(value, kind) or isinstance(value, bool) or not value:
            invalid(field)
    if manifest['schema_version'] != 1 or manifest['status'] != 'complete' or manifest['threads'] < 1:
        invalid('schema_version/status/threads')
    for field in ('started_at_utc', 'finished_at_utc'):
        try:
            datetime.strptime(manifest[field], '%Y-%m-%dT%H:%M:%SZ')
        except ValueError:
            invalid(field)
    if 'settings_package_git_head' not in manifest or not isinstance(manifest['settings_package_git_head'], (str, type(None))):
        invalid('settings_package_git_head')
    final_time = manifest['completion'].get('final_time_minutes')
    try:
        valid_time = (not isinstance(final_time, bool) and isinstance(final_time, (int, float))
                      and math.isfinite(final_time))
    except OverflowError:
        valid_time = False
    if not valid_time:
        invalid('completion.final_time_minutes')
    for field in ('config_inventory', 'output_inventory'):
        for path, record in manifest[field].items():
            if not isinstance(path, str) or not path or not isinstance(record, dict):
                invalid(field + '/' + str(path))
            size, checksum = record.get('bytes'), record.get('sha256')
            if (isinstance(size, bool) or not isinstance(size, int) or size < 0
                    or not isinstance(checksum, str) or len(checksum) != 64
                    or any(char not in '0123456789abcdef' for char in checksum)):
                invalid(field + '/' + path)


def validate_manifest(run, identity, threads):
    run = Path(run).resolve()
    try:
        manifest = json.loads((run / MANIFEST).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('Verified reuse requires an execution-time run manifest: ' + str(run)) from exc
    _validate_manifest_schema(manifest, run)
    checks = dict(run_directory=str(run), execution=identity, threads=threads,
                  config_inventory=inventory(run / 'config'), output_inventory=inventory(run / 'output'))
    for key, expected in checks.items():
        if manifest.get(key) != expected:
            raise ValueError('Run manifest mismatch for ' + key + ': ' + str(run))
    if not checks['output_inventory']:
        raise ValueError('Empty output inventory: ' + str(run))
    return manifest
