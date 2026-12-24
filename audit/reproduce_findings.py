"""Run audit regressions, now part of the normal release test suite.

The 0.6.3 baseline failed these checks. Fixed behavior must pass, without
expected-failure markers. Run with python audit/reproduce_findings.py.
"""
import importlib.util
import unittest
from pathlib import Path

if __name__ == '__main__':
    path = Path(__file__).resolve().parents[1] / 'tests' / 'test_audit_regressions.py'
    spec = importlib.util.spec_from_file_location('audit_regressions', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    unittest.main(module=module, verbosity=2)
