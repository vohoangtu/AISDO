import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.engines.antigravity_engine import AntigravityEngine
from app.engines.base import EngineOutput
from app.engines.process_runner import run_bounded_process
from app.generation_errors import engine_failure
from app.process_security import MAX_ACCOUNT_PROCESSES


class CLIConnectionLimitTests(unittest.IsolatedAsyncioTestCase):
    async def test_version_check_accepts_bounded_startup_logs_above_4kb(self):
        logs = b'x' * 8000 + b'\nAntigravity 1.4.4\n'
        with patch('app.engines.antigravity_engine.run_bounded_process', AsyncMock(return_value=(0, logs, b''))) as run:
            error = await AntigravityEngine()._sandbox_preflight_error()
        self.assertIsNone(error)
        self.assertGreater(run.call_args.kwargs['max_output_bytes'], len(logs))
        self.assertLessEqual(run.call_args.kwargs['max_output_bytes'], 65536)

    async def test_old_version_still_fails(self):
        with patch('app.engines.antigravity_engine.run_bounded_process', AsyncMock(return_value=(0, b'1.4.3', b''))):
            self.assertIsNotNone(await AntigravityEngine()._sandbox_preflight_error())

    async def test_runner_keeps_finite_process_ceiling_and_other_limits(self):
        process = MagicMock(returncode=0)
        process.stdout = asyncio.StreamReader()
        process.stdout.feed_data(b'OK')
        process.stdout.feed_eof()
        process.stderr = asyncio.StreamReader()
        process.stderr.feed_eof()
        process.wait = AsyncMock(return_value=0)
        with patch('app.engines.process_runner.trusted_system_binary', return_value='/usr/bin/prlimit'), \
             patch('app.engines.process_runner.protect_process_credentials_from_ptrace'), \
             patch('app.engines.process_runner.asyncio.create_subprocess_exec', AsyncMock(return_value=process)) as spawn:
            code, out, err = await run_bounded_process(['codex', '--version'], cwd=None, env={}, timeout=5)
        self.assertEqual(code, 0)
        self.assertIn(f'--nproc={MAX_ACCOUNT_PROCESSES}', spawn.call_args.args)
        self.assertIn('--nofile=256', spawn.call_args.args)
        self.assertIn('--as=8589934592', spawn.call_args.args)
        self.assertGreater(MAX_ACCOUNT_PROCESSES, 256)

    def test_resource_error_is_not_misclassified_as_missing_engine(self):
        error = engine_failure(EngineOutput('', exit_code=1, engine_used='codex',
            error='Error: Resource temporarily unavailable (os error 11)'))
        self.assertEqual(error.code, 'AI_RESOURCE_EXHAUSTED')
        self.assertTrue(error.action)
