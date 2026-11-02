import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.real_runner import RealExecutionRunner


class SmokeEvidenceSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.src = root / 'workspaces' / 'project' / 'src'
        self.src.mkdir(parents=True)
        self.runner = RealExecutionRunner(str(root / 'workspaces'), str(root / 'releases'))

    def test_empty_source_cannot_pass_by_running_zero_imports(self):
        with patch('app.sandbox.run_workspace_command') as command:
            result = self.runner.deploy_smoke_test('project')
        self.assertEqual(result['status'], 'UNHEALTHY')
        self.assertFalse(result['smoke_test_passed'])
        command.assert_not_called()

    def test_nested_modules_are_actually_requested_from_sandbox(self):
        (self.src / 'domain').mkdir()
        (self.src / 'domain' / 'broken.py').write_text('raise RuntimeError("broken")\n')
        with patch('app.sandbox.run_workspace_command', return_value=SimpleNamespace(
            returncode=1, stdout='', stderr='RuntimeError: broken',
        )) as command:
            result = self.runner.deploy_smoke_test('project')
        self.assertEqual(result['modules_verified'], ['domain.broken'])
        self.assertIn('domain.broken', command.call_args.args[0])
        self.assertEqual(result['status'], 'UNHEALTHY')
        self.assertIn('không đạt', result['details'])

    def test_symlink_cannot_hide_unverified_module_tree(self):
        (self.src / 'good.py').write_text('value = 1\n')
        (self.src / 'hidden').symlink_to(self.src, target_is_directory=True)
        with patch('app.sandbox.run_workspace_command') as command:
            result = self.runner.deploy_smoke_test('project')
        self.assertFalse(result['smoke_test_passed'])
        command.assert_not_called()

    def test_success_requires_a_nonempty_import_command_and_zero_exit(self):
        (self.src / 'module.py').write_text('value = 1\n')
        with patch('app.sandbox.run_workspace_command', return_value=SimpleNamespace(
            returncode=0, stdout='Verified 1 domain modules OK', stderr='',
        )) as command:
            result = self.runner.deploy_smoke_test('project')
        self.assertEqual(result['status'], 'HEALTHY')
        self.assertEqual(command.call_args.args[0][-1], 'module')

    def test_early_zero_exit_cannot_claim_all_imports_completed(self):
        (self.src / 'module.py').write_text('raise SystemExit(0)\n')
        with patch('app.sandbox.run_workspace_command', return_value=SimpleNamespace(
            returncode=0, stdout='', stderr='',
        )):
            result = self.runner.deploy_smoke_test('project')
        self.assertEqual(result['status'], 'UNHEALTHY')
