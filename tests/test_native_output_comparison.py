"""The native regression must detect trajectory changes and missing outputs."""

import importlib.util
from pathlib import Path
import struct

import pytest


spec = importlib.util.spec_from_file_location(
    'verify_ode_energy', Path(__file__).resolve().parents[1] / 'audit/verify_ode_energy.py')
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


def matrix(path, values):
    path.write_bytes(struct.pack('<5i', 0, 2, 2, 0, 6) + b'cells\0' + struct.pack('<4d', *values))


def test_matrix_changes_fail_without_a_numerical_tolerance(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    matrix(a / 'cells.mat', [1, 2, 3, 4])
    matrix(b / 'cells.mat', [1, 2, 3, 4])
    result = verify.compare_outputs(a, b)
    assert result['equal'] and result['numerical_values'] == 4
    matrix(b / 'cells.mat', [1, 2, 3, 4.000000000001])
    assert not verify.compare_outputs(a, b)['equal']


def test_missing_output_fails(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    matrix(a / 'cells.mat', [1, 2, 3, 4])
    assert verify.compare_outputs(a, b)['first_differences'] == ['cells.mat']


def test_incomplete_run_is_not_a_successful_integration(tmp_path):
    (tmp_path / 'output').mkdir()
    with pytest.raises(ValueError, match='Missing full-duration outputs'):
        verify.run_summary(tmp_path)


def test_nonfinite_state_is_rejected(tmp_path):
    path = tmp_path / 'bad.mat'
    matrix(path, [1, 2, float('nan'), 4])
    with pytest.raises(ValueError, match='Non-finite simulation state'):
        verify.read_mat4(path)


@pytest.mark.parametrize('data', [b'partial', struct.pack('<5i', 0, 2, 2, 0, 6) + b'cells\0'])
def test_truncated_matrix_rejected(tmp_path, data):
    path = tmp_path / 'bad.mat'
    path.write_bytes(data)
    with pytest.raises(ValueError, match='Truncated'):
        verify.read_mat4(path)


def test_only_wall_clock_metadata_is_ignored(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    template = ('<MultiCellDS><metadata><current_time>1440</current_time>'
                '<current_runtime>{runtime}</current_runtime><created>{created}</created>'
                '<last_modified>{created}</last_modified></metadata></MultiCellDS>')
    (a / 'final.xml').write_text(template.format(runtime=10, created='yesterday'))
    (b / 'final.xml').write_text(template.format(runtime=20, created='today'))
    assert verify.compare_outputs(a, b)['equal']
    (b / 'final.xml').write_text(template.format(runtime=20, created='today').replace('1440', '1439'))
    assert not verify.compare_outputs(a, b)['equal']


def test_svg_preserves_simulated_time_and_cell_geometry(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    svg = ('<svg xmlns="http://www.w3.org/2000/svg"><text>Current time: 1440</text>'
           '<circle cx="5" cy="6" r="3"/><text>0 days, 0 hours, 0 minutes, and {s} seconds</text></svg>')
    (a / 'final.svg').write_text(svg.format(s=10))
    (b / 'final.svg').write_text(svg.format(s=20))
    assert verify.compare_outputs(a, b)['equal']
    (b / 'final.svg').write_text(svg.format(s=20).replace('cx="5"', 'cx="6"'))
    assert not verify.compare_outputs(a, b)['equal']
