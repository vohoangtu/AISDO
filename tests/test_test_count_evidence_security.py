import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.real_runner import RealExecutionRunner


class TestCountEvidenceSecurityTests(unittest.TestCase):
    def test_supported_runner_reports_count_executed_tests(self):
        reports = {
            'Ran 2 tests in 0.01s\nOK': 2,
            'Ran 2 tests in 0.01s\nOK (skipped=2)': 0,
            'Ran 3 tests in 0.01s\nOK (skipped=1)': 2,
            'test result: ok. 0 passed; 0 failed; 2 ignored;': 0,
            'test result: ok. 3 passed; 0 failed;\ntest result: ok. 0 passed; 0 failed;': 3,
            '--- PASS: TestModule (0.01s)\nPASS\nok example 0.1s': 1,
            '? example [no test files]': 0,
            'OK (2 tests, 3 assertions)': 2,
            'Tests: 2 passed, 2 total': 2,
            'Tests  2 passed (2)': 2,
            '# tests 2\n# pass 2': 2,
            '== 2 passed in 0.01s ==': 2,
            'OK': 0,
            '': 0,
        }
        for report, expected in reports.items():
            with self.subTest(report=report):
                self.assertEqual(RealExecutionRunner._executed_test_count(report), expected)

    def test_single_file_early_exit_is_not_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tests = root / 'project' / 'tests'
            tests.mkdir(parents=True)
            (tests / 'test_module.py').write_text('raise SystemExit(0)\n')
            runner = RealExecutionRunner(str(root))
            with patch('app.sandbox.run_workspace_command', return_value=SimpleNamespace(
                returncode=0, stdout='', stderr='',
            )):
                result = runner.run_single_test_file('project', 'tests/test_module.py')
            self.assertIsNot(result['passed'], True)

    def test_noop_custom_qa_command_cannot_fabricate_one_test(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'project').mkdir()
            runner = RealExecutionRunner(str(root))
            with patch('app.sandbox.run_workspace_command', return_value=SimpleNamespace(
                returncode=0, stdout='', stderr='',
            )), patch.object(runner, 'run_sast_and_secret_scan', return_value={
                'passed': True, 'files_scanned': 0,
            }), patch.object(runner, 'verify_contracts_conformance', return_value={
                'passed': True, 'contracts_checked': 0,
            }), patch.object(runner, 'verify_subsystem_isolation', return_value={'passed': True}), \
                 patch('app.storage.project_storage.get_contracts', return_value=[]), \
                 patch.object(runner, '_run_git', return_value='abcdef'):
                result = runner.qa_run_tests('project', custom_test_command='python -c pass')
            self.assertEqual(result['status'], 'FAILED')
            self.assertEqual(result['tests_run'], 0)
