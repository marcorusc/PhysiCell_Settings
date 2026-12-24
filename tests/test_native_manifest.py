"""Small provenance fixtures: no SDK or simulations needed."""
import json
import shutil

import pytest

from audit.native_run_manifest import (MANIFEST, complete_manifest, execution_identity,
                                       start_manifest, validate_manifest)


@pytest.fixture
def recorded(tmp_path):
    source, sdk, package, run = [tmp_path / name for name in ('source', 'sdk', 'package', 'run')]
    for path in (source / 'core', sdk, package / 'audit', run / 'config', run / 'output'):
        path.mkdir(parents=True)
    (source / 'VERSION.txt').write_text('1.14.2')
    (source / 'core/cell.cpp').write_text('source')
    executable = source / 'ode_energy'
    executable.write_text('binary')
    (sdk / 'libroadrunner_c_api.so').write_text('library')
    (package / 'audit/runner.py').write_text('runner')
    (run / 'config/settings.xml').write_text('settings')
    (run / 'config/model.xml').write_text('SBML')
    (run / 'output/final.xml').write_text('output')
    def identity():
        return execution_identity(source, executable, sdk, {'native': '2.12.0'}, package)
    manifest = start_manifest(run, identity(), 1)
    complete_manifest(run, manifest, {'final_time_minutes': 1440.01})
    return run, identity, executable, sdk, source


def test_matching_verified_reuse(recorded):
    run, identity, *_ = recorded
    result = validate_manifest(run, identity(), 1)
    assert result['status'] == 'complete'
    assert result['execution']['source_identity']['release_revision_verified'] is False
    assert result['execution']['source_identity']['observed_git_head'] is None


@pytest.mark.parametrize('change', ['binary', 'library', 'asset', 'source', 'missing', 'partial', 'output', 'directory', 'threads'])
def test_changed_or_incomplete_runs_rejected(recorded, change):
    run, identity, executable, sdk, source = recorded
    threads = 1
    if change == 'binary':
        executable.write_text('different binary')
    elif change == 'library':
        (sdk / 'libroadrunner_c_api.so').write_text('different library')
    elif change == 'asset':
        (run / 'config/model.xml').write_text('different SBML')
    elif change == 'source':
        (source / 'core/cell.cpp').write_text('different source')
    elif change == 'missing':
        (run / MANIFEST).unlink()
    elif change == 'partial':
        manifest = json.loads((run / MANIFEST).read_text())
        manifest['status'] = 'running'
        (run / MANIFEST).write_text(json.dumps(manifest))
    elif change == 'output':
        (run / 'output/final.xml').write_text('different output')
    elif change == 'directory':
        shutil.copytree(run, run.parent / 'swapped')
        run = run.parent / 'swapped'
    elif change == 'threads':
        threads = 10
    with pytest.raises(ValueError, match='manifest'):
        validate_manifest(run, identity(), threads)
