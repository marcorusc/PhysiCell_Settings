"""Deterministic success is independent of the parallel control outcome."""
import itertools
import pytest

from audit.verify_ode_energy import deterministic_verdict


@pytest.mark.parametrize('single,parallel,repeat', list(itertools.product([False, True], repeat=3)))
def test_acceptance_decision_table(single, parallel, repeat):
    verdict = deterministic_verdict(single, parallel, repeat)
    assert verdict['passed'] is single
    assert verdict['investigate_multithreaded_discrepancy'] == (not parallel and repeat)
    assert verdict['multithreaded_variability_observed'] == (not repeat)


@pytest.fixture
def synthetic_runs(tmp_path, monkeypatch):
    import shutil
    import xml.etree.ElementTree as ET
    from audit import verify_ode_energy as runner
    from audit.native_run_manifest import start_manifest, complete_manifest
    source, sdk, work = [tmp_path / name for name in ('source', 'sdk', 'work')]
    assets = source / 'sample_projects_intracellular/ode/ode_energy/config'
    assets.mkdir(parents=True)
    sdk.mkdir()
    (source / 'VERSION.txt').write_text('1.14.2')
    (source / 'ode_energy').write_text('synthetic executable')
    (sdk / 'libroadrunner_c_api.so').write_text('synthetic library')
    shutil.copyfile(runner.example.REFERENCE, assets / 'PhysiCell_settings.xml')
    (assets / 'Toy_Metabolic_Model.xml').write_text('synthetic SBML asset')
    (assets / 'nested').mkdir()
    (assets / 'nested/PhysiCell_settings.xml').write_text('nested asset is not exempt')
    monkeypatch.setattr(runner, 'sdk_version', lambda path: '2.12.0')
    monkeypatch.setattr(runner, 'run_summary', lambda run: {'final_time_minutes': 1440.01})
    def execute(source, executable, sdk, run, xml, identity):
        shutil.copytree(assets, run / 'config')
        (run / 'config/PhysiCell_settings.xml').write_text(xml)
        (run / 'output').mkdir()
        (run / 'output/final.xml').write_text('synthetic output')
        manifest = start_manifest(run, identity, int(ET.fromstring(xml).findtext('./parallel/omp_num_threads')))
        complete_manifest(run, manifest, runner.run_summary(run))
    monkeypatch.setattr(runner, 'prepare_and_run', execute)
    monkeypatch.setattr(runner, 'compare_outputs', lambda left, right: {'equal': True})
    report = tmp_path / 'report.json'
    args = ['--physicell-source', str(source), '--executable', str(source / 'ode_energy'),
            '--sdk-lib-dir', str(sdk), '--work-dir', str(work), '--report', str(report)]
    return runner, args, assets, work, report


@pytest.mark.parametrize('single,parallel,repeat', list(itertools.product([False, True], repeat=3)))
def test_runner_exit_and_report_agree_with_verdict(synthetic_runs, monkeypatch, single, parallel, repeat):
    import json
    runner, args, assets, work, report = synthetic_runs
    def compare(left, right):
        equal = single if left.parent.name.endswith('single') else repeat if right.parent.name == 'reference-repeat' else parallel
        return {'equal': equal}
    monkeypatch.setattr(runner, 'compare_outputs', compare)
    assert runner.main(args) == (0 if single else 1)
    data = json.loads(report.read_text())
    assert data['passed'] is single
    assert data['verdict'] == deterministic_verdict(single, parallel, repeat)
    assert runner.main(args + ['--reuse-runs']) == (0 if single else 1)
    (work / 'runs/generated/output/final.xml').write_text('altered')
    assert runner.main(args + ['--reuse-runs']) == 1
    data = json.loads(report.read_text())
    assert data['passed'] is False and 'manifest mismatch' in data['error']


@pytest.mark.parametrize('side', ['source', 'run'])
@pytest.mark.parametrize('change', ['delete', 'rename', 'extra', 'content', 'nested-delete', 'nested-extra', 'nested-content'])
def test_reuse_compares_recursive_assets_both_directions(synthetic_runs, side, change):
    import json
    runner, args, assets, work, report = synthetic_runs
    assert runner.main(args) == 0
    directory = assets if side == 'source' else work/'runs/generated/config'
    target = directory/('nested/PhysiCell_settings.xml' if change.startswith('nested') else 'Toy_Metabolic_Model.xml')
    if change.endswith('delete'):
        target.unlink()
    elif change == 'rename':
        target.rename(target.with_name('renamed.xml'))
    elif change.endswith('extra'):
        target = directory/('nested/extra.xml' if change.startswith('nested') else 'extra.xml')
        target.write_text('extra asset')
    else:
        target.write_text('changed asset')
    assert runner.main(args + ['--reuse-runs']) == 1
    data = json.loads(report.read_text())
    assert data['passed'] is False and data['provenance_verified'] is False
    assert str(target.relative_to(directory)) in data['error']


def test_reuse_requires_referenced_sbml_even_if_removed_from_both_inventories(synthetic_runs):
    import json
    runner, args, assets, work, report = synthetic_runs
    assert runner.main(args) == 0
    (assets/'Toy_Metabolic_Model.xml').unlink()
    for run in (work/'runs').iterdir():
        (run/'config/Toy_Metabolic_Model.xml').unlink()
    assert runner.main(args + ['--reuse-runs']) == 1
    data = json.loads(report.read_text())
    assert not data['passed'] and 'Toy_Metabolic_Model.xml' in data['error']


@pytest.mark.parametrize('corruption', ['null', '[]', '1', 'true', '"text"', '{',
    'missing:execution', 'missing:config_inventory', 'missing:output_inventory',
    'missing:run_id', 'missing:run_directory', 'missing:threads',
    'type:run_id', 'type:started_at_utc', 'type:finished_at_utc', 'type:completion',
    'type:execution', 'type:config_inventory', 'type:output_inventory', 'type:threads',
    'type:schema_version', 'type:status', 'bad-inventory'])
def test_invalid_manifest_replaces_previous_success_atomically(synthetic_runs, corruption):
    import json
    from audit.native_run_manifest import MANIFEST
    runner, args, assets, work, report = synthetic_runs
    assert runner.main(args) == 0
    old = json.loads(report.read_text())
    old['tested_at_utc'] = '2000-01-01T00:00:00Z'
    report.write_text(json.dumps(old))
    manifest = work/'runs/generated'/MANIFEST
    data = json.loads(manifest.read_text())
    if corruption.startswith('missing:'):
        data.pop(corruption.split(':')[1])
        payload = json.dumps(data)
    elif corruption.startswith('type:'):
        data[corruption.split(':')[1]] = []
        payload = json.dumps(data)
    elif corruption == 'bad-inventory':
        data['config_inventory']['PhysiCell_settings.xml'] = None
        payload = json.dumps(data)
    else:
        payload = corruption
    manifest.write_text(payload)
    assert runner.main(args + ['--reuse-runs']) == 1
    failure = json.loads(report.read_text())
    assert failure['passed'] is False and failure['provenance_verified'] is False
    assert failure['tested_at_utc'] != old['tested_at_utc']
    assert 'generated' in failure['error'] and 'manifest' in failure['error'].lower()
    assert manifest.read_text() == payload



def test_report_replacement_preserves_previous_json_if_serialization_fails(tmp_path):
    import json
    from audit.verify_ode_energy import write_report
    report = tmp_path/'report.json'
    write_report(report, {'passed': False, 'error': 'previous result'})
    previous = report.read_bytes()
    with pytest.raises(TypeError):
        write_report(report, {'invalid': object()})
    assert report.read_bytes() == previous
    assert json.loads(report.read_text())['passed'] is False
    assert list(tmp_path.glob('report.json.*.tmp')) == []
    write_report(report, {'passed': True})
    assert json.loads(report.read_text()) == {'passed': True}


@pytest.mark.parametrize('roles', [('reference-single', 'generated-single'), ('reference', 'reference-repeat')])
@pytest.mark.parametrize('case', ['directory-alias', 'duplicate-run-id', 'distinct-identical'])
def test_reuse_requires_five_distinct_runs(synthetic_runs, case, roles):
    import json
    from audit.native_run_manifest import MANIFEST
    runner, args, _, work, report = synthetic_runs
    assert runner.main(args) == 0
    left, right = roles
    reference, generated = work/'runs'/left, work/'runs'/right
    if case == 'directory-alias':
        generated.rename(work/('saved-' + right))
        try:
            generated.symlink_to(reference, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            pytest.skip('Directory symlinks unavailable: ' + str(exc))
    elif case == 'duplicate-run-id':
        path = generated/MANIFEST
        data = json.loads(path.read_text())
        data['run_id'] = json.loads((reference/MANIFEST).read_text())['run_id']
        path.write_text(json.dumps(data))
    before = (generated/MANIFEST).read_bytes()
    assert runner.main(args + ['--reuse-runs']) == (0 if case == 'distinct-identical' else 1)
    assert (generated/MANIFEST).read_bytes() == before
    result = json.loads(report.read_text())
    if case == 'distinct-identical':
        assert result['passed'] and result['provenance_verified']
    else:
        assert result['passed'] is False and result['provenance_verified'] is False
        assert left in result['error'] and right in result['error']


@pytest.mark.parametrize('final_time', [10**400, -(10**400), float('inf'), float('nan')])
def test_invalid_manifest_time_replaces_success_without_overflow(synthetic_runs, final_time):
    import json
    from audit.native_run_manifest import MANIFEST
    runner, args, _, work, report = synthetic_runs
    assert runner.main(args) == 0
    path = work/'runs/generated'/MANIFEST
    data = json.loads(path.read_text())
    data['completion']['final_time_minutes'] = final_time
    path.write_text(json.dumps(data))
    before = path.read_bytes()
    assert runner.main(args + ['--reuse-runs']) == 1
    failure = json.loads(report.read_text())
    assert failure['passed'] is False and failure['provenance_verified'] is False
    assert 'completion.final_time_minutes' in failure['error'] and 'generated' in failure['error']
    assert path.read_bytes() == before
