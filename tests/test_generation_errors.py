import asyncio
import copy
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.engines.base import EngineOutput
from app.generation_errors import GenerationError
from app.llm_client import LLMClient
from app.orchestrator import SDCOrchestrator, activity_tracker


class GenerationErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_engine_errors_are_actionable_and_do_not_expose_raw_diagnostics(self):
        cases = [
            ('unavailable secret-token', -1, 'AI_ENGINE_UNAVAILABLE'),
            ('timed out secret-token', 1, 'AI_TIMEOUT'),
            ('privacy mode requires loopback secret-token', -1, 'AI_PRIVACY_ENDPOINT_REQUIRED'),
            ('authentication secret-token', 1, 'AI_REQUEST_FAILED'),
            (None, 0, 'AI_EMPTY_RESPONSE'),
        ]
        client = LLMClient()
        for diagnostic, exit_code, expected in cases:
            with self.subTest(expected=expected):
                output = EngineOutput('', exit_code=exit_code, engine_used='antigravity', error=diagnostic)
                with patch.object(client.router, 'dispatch', AsyncMock(return_value=output)):
                    with self.assertRaises(GenerationError) as raised:
                        await client.chat_completion([{'role': 'user', 'content': 'private prompt'}])
                self.assertEqual(raised.exception.code, expected)
                self.assertNotIn('secret-token', str(raised.exception.as_dict()))
                self.assertNotIn('private prompt', str(raised.exception.as_dict()))
                self.assertTrue(raised.exception.action)

    async def test_failed_stage_persists_error_stops_progress_and_preserves_document(self):
        service = SDCOrchestrator()
        project = {'id': 'failure-test', 'name': 'Tuzy', 'idea': 'Storefront',
                   'circuit_breaker': {}, 'workflow': {'status': 'RUNNING', 'gates': {}},
                   'stages': {'1': {'content': 'previous document', 'status': 'READY', 'needs_execution': True}}}
        storage = MagicMock()
        storage.get_project.side_effect = lambda _: copy.deepcopy(project)
        storage.save_project.side_effect = lambda value, **kw: project.update(copy.deepcopy(value))
        failure = GenerationError('AI_ENGINE_UNAVAILABLE', 'Engine không khả dụng.', 'Kiểm tra Cấu hình AI.', engine='antigravity')
        with patch('app.orchestrator.project_storage', storage), patch('app.orchestrator.real_runner'), \
             patch('app.tmux_runner.tmux_harness.broadcast_stage_event'), \
             patch('app.orchestrator.pm_agent.generate_intake_dossier', AsyncMock(side_effect=failure)):
            with self.assertRaises(GenerationError):
                await service.run_stage('failure-test', 1)
        stage = project['stages']['1']
        self.assertEqual(stage['status'], 'FAILED')
        self.assertTrue(stage['needs_execution'])
        self.assertEqual(stage['content'], 'previous document')
        self.assertEqual(stage['last_error']['code'], 'AI_ENGINE_UNAVAILABLE')
        self.assertEqual(stage['last_error']['stage_id'], 1)
        activity = activity_tracker.get('failure-test')
        self.assertFalse(activity['active'])
        self.assertEqual(activity['status'], 'FAILED')
        self.assertFalse(service._get_lock('failure-test').locked())

    async def test_api_returns_structured_error(self):
        from fastapi import HTTPException
        from app.main import run_stage
        failure = GenerationError('AI_ENGINE_UNAVAILABLE', 'Engine không khả dụng.', 'Kiểm tra Cấu hình AI.', stage_id=1)
        with patch('app.main.orchestrator.run_stage', AsyncMock(side_effect=failure)):
            with self.assertRaises(HTTPException) as raised:
                await run_stage('tuzy', 1)
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(raised.exception.detail['stage_id'], 1)
        self.assertEqual(raised.exception.detail['code'], 'AI_ENGINE_UNAVAILABLE')
