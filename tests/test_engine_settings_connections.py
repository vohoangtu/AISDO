import copy
import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from app.main import EngineConfigPayload, EngineTestPayload, build_engine_config, test_engine_settings
from app.engines.router import EngineRouter, engine_router
from app.engines.base import EngineKind, EngineOutput


class EngineConnectionSettingsTests(unittest.IsolatedAsyncioTestCase):
    def test_codex_settings_and_blank_model(self):
        config = build_engine_config(EngineConfigPayload(active_engine='codex', codex_bin='/opt/codex', codex_model=''), {})
        self.assertEqual(config['codex'], {'binary_path': '/opt/codex', 'model': ''})

    def test_router_api_keeps_saved_key_when_blank(self):
        current = {'openai_compat': {'api_key': 'private-key', 'model': 'old'}}
        config = build_engine_config(EngineConfigPayload(active_engine='openai_compat',
            openai_base_url='http://127.0.0.1:9999/v1', openai_api_key='', openai_model='my-router-alias'), current)
        self.assertEqual(config['openai_compat']['api_key'], 'private-key')
        self.assertEqual(config['openai_compat']['model'], 'my-router-alias')
        self.assertEqual(current['openai_compat']['model'], 'old')

    def test_invalid_url_or_missing_model_rejected(self):
        for url, model in [('not-a-url', 'alias'), ('https://api.example.com/v1', '')]:
            with self.subTest(url=url), self.assertRaises(HTTPException):
                build_engine_config(EngineConfigPayload(openai_base_url=url, openai_model=model), {})

    async def test_connection_uses_unsaved_form_without_mutating_saved_config(self):
        original = copy.deepcopy(engine_router.config)
        captured = []
        async def test(draft, kind):
            captured.append((copy.deepcopy(draft.config), kind))
            return {'success': True}
        payload = EngineTestPayload(engine_kind='openai_compat', config=EngineConfigPayload(
            active_engine='openai_compat', openai_base_url='http://localhost:9999/v1',
            openai_api_key='new-secret', openai_model='draft-alias'))
        with patch.object(EngineRouter, 'test_connection', test), patch.object(engine_router, 'save_config') as save:
            result = await test_engine_settings(payload)
        self.assertTrue(result['success'])
        self.assertEqual(captured[0][0]['openai_compat']['model'], 'draft-alias')
        self.assertEqual(engine_router.config, original)
        save.assert_not_called()

    async def test_connection_failure_is_not_success_and_does_not_echo_provider_error(self):
        output = EngineOutput('partial output', exit_code=1, engine_used='codex', error='private-key provider error')
        with patch.object(engine_router, 'dispatch', AsyncMock(return_value=output)):
            result = await engine_router.test_connection('codex')
        self.assertFalse(result['success'])
        self.assertNotIn('private-key', result['error'])

    async def test_codex_passes_selected_model_to_cli(self):
        import tempfile
        from app.engines.codex_engine import CodexEngine
        from app.engines.base import EngineInput
        engine = CodexEngine(default_model="configured-model")
        with patch.object(engine, "is_available", return_value=True), \
             patch("app.engines.codex_engine.codex_is_authenticated", return_value=True), \
             patch("app.engines.codex_engine._isolated_codex_home", side_effect=lambda: tempfile.TemporaryDirectory()), \
             patch("app.engines.codex_engine.run_bounded_process", AsyncMock(return_value=(0, b"OK", b""))) as run:
            result = await engine.execute(EngineInput(prompt_or_command="Reply OK"))
        self.assertEqual(result.exit_code, 0)
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "configured-model")
