"""Checks the workflow's important controls, rather than every implementation detail."""
import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from main import REQUIREMENT, run
from agents import REFERENCE


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def execute(self, **changes):
        values = dict(requirement=REQUIREMENT, out=str(self.root/'run'), mode='demo',
                      existing=None, scope='feature', clarification='',
                      inject_failure=False, demo_approvals=True)
        values.update(changes)
        with contextlib.redirect_stdout(io.StringIO()):
            return run(argparse.Namespace(**values))

    def test_greenfield(self):
        result = self.execute()
        self.assertEqual(result['status'], 'approved')
        self.assertTrue(result['validation'][0]['passed'])

    def test_brownfield_preserves_input(self):
        original = (REFERENCE/'app.py').read_text().replace('ENABLE_ANALYTICS = True','ENABLE_ANALYTICS = False')
        source = self.root/'existing.py'
        source.write_text(original)
        result = self.execute(existing=str(source))
        self.assertEqual(result['status'], 'approved')
        self.assertEqual(source.read_text(), original)
        self.assertIn('+ENABLE_ANALYTICS = True', (self.root/'run/changes.diff').read_text())

    def test_ambiguity_blocks(self):
        result = self.execute(requirement='Make our URL system better.')
        self.assertEqual(result['status'], 'needs_clarification')
        self.assertFalse((self.root/'run/project/app.py').exists())

    def test_clarification_allows_planning(self):
        result = self.execute(requirement='Make our URL system better.',
            clarification='Build the reference URL shortener with persistence and click counts.')
        self.assertEqual(result['status'], 'approved')
        self.assertTrue((self.root/'run/initial_plan.json').exists())

    def test_repair_runs_once_and_tests_stay_frozen(self):
        result = self.execute(inject_failure=True)
        self.assertEqual(result['status'], 'approved')
        self.assertEqual([x['passed'] for x in result['validation']], [False, True])
        self.assertEqual((self.root/'run/project/test_app.py').read_text(), (REFERENCE/'test_app.py').read_text())

    def test_plan_rejection_stops_generation(self):
        with patch('builtins.input', return_value='no'):
            result = self.execute(demo_approvals=False)
        self.assertEqual(result['status'], 'plan_not_approved')
        self.assertFalse((self.root/'run/project/app.py').exists())

    def test_delivery_rejection_is_recorded(self):
        with patch('builtins.input', side_effect=['approve', 'no']):
            result = self.execute(demo_approvals=False)
        self.assertEqual(result['status'], 'delivery_not_approved')

    def test_setup_failure_does_not_trigger_repair(self):
        with patch('main.run_tests', return_value={'passed':False,'kind':'setup','log':'Docker missing'}):
            result = self.execute()
        self.assertEqual(result['status'], 'validation_failed')
        self.assertEqual(len(result['validation']), 1)
        self.assertFalse(any(x['step']=='Repair' for x in result['steps']))

    def test_docs_scope_preserves_application(self):
        result = self.execute(existing=str(REFERENCE/'app.py'),scope='docs')
        self.assertEqual(result['status'], 'approved')
        self.assertEqual((self.root/'run/project/app.py').read_text(),(REFERENCE/'app.py').read_text())

    def test_live_cannot_simulate_approval(self):
        with self.assertRaises(ValueError):
            self.execute(mode='live')


if __name__ == '__main__':
    unittest.main()
