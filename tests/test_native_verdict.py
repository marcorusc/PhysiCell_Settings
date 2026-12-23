"""Deterministic success is independent of the parallel control outcome."""
import itertools
import pytest

from audit.verify_ode_energy import deterministic_verdict


@pytest.mark.parametrize('single,parallel,repeat', itertools.product([False, True], repeat=3))
def test_acceptance_decision_table(single, parallel, repeat):
    verdict = deterministic_verdict(single, parallel, repeat)
    assert verdict['passed'] is single
    assert verdict['investigate_multithreaded_discrepancy'] == (not parallel and repeat)
    assert verdict['multithreaded_variability_observed'] == (not repeat)
