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


@pytest.mark.parametrize('single,parallel,repeat', list(itertools.product([False, True], repeat=3)))
def test_runner_exit_and_report_agree_with_verdict(tmp_path, monkeypatch, single, parallel, repeat):
    import json
    import shutil
    from pathlib import Path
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
    (assets / 'model.xml').write_text('synthetic asset')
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
    def compare(left, right):
        equal = single if left.parent.name.endswith('single') else repeat if right.parent.name == 'reference-repeat' else parallel
        return {'equal': equal}
    monkeypatch.setattr(runner, 'compare_outputs', compare)
    report = tmp_path / 'report.json'
    args = ['--physicell-source', str(source), '--executable', str(source / 'ode_energy'),
            '--sdk-lib-dir', str(sdk), '--work-dir', str(work), '--report', str(report)]
    assert runner.main(args) == (0 if single else 1)
    data = json.loads(report.read_text())
    assert data['passed'] is single
    assert data['verdict'] == deterministic_verdict(single, parallel, repeat)
    assert runner.main(args + ['--reuse-runs']) == (0 if single else 1)
    (work / 'runs/generated/output/final.xml').write_text('altered')
    assert runner.main(args + ['--reuse-runs']) == 1
    data = json.loads(report.read_text())
    assert data['passed'] is False and 'manifest mismatch' in data['error']
