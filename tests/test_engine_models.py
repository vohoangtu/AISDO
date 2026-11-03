import unittest
from unittest.mock import patch, AsyncMock
import httpx
from app.engine_models import discover_models
from app.main import list_engine_models, EngineTestPayload, EngineConfigPayload


class EngineModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_api_models_uses_configured_endpoint_and_key(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(200, json={'data': [{'id': 'alias-b'}, {'id': 'alias-a'}, {'id': 'alias-a'}]})
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch('app.engine_models.httpx.AsyncClient', return_value=client):
            result = await discover_models('openai_compat', {'openai_compat': {
                'base_url': 'http://localhost:9999/v1', 'api_key': 'secret'}})
        self.assertEqual(result['models'], ['alias-a', 'alias-b'])
        self.assertEqual(str(requests[0].url), 'http://localhost:9999/v1/models')
        self.assertEqual(requests[0].headers['Authorization'], 'Bearer secret')

    async def test_api_empty_or_bad_response_has_no_static_fallback(self):
        for payload in ({'data': []}, {'unexpected': []}):
            client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)))
            with patch('app.engine_models.httpx.AsyncClient', return_value=client):
                with self.assertRaises(ValueError):
                    await discover_models('openai_compat', {'openai_compat': {'base_url': 'http://localhost/v1'}})

    async def test_discovery_does_not_require_model_already_selected(self):
        payload = EngineTestPayload(engine_kind='openai_compat', config=EngineConfigPayload(
            active_engine='openai_compat', openai_base_url='http://localhost:9999/v1', openai_model=''))
        with patch('app.engine_models.discover_models', AsyncMock(return_value={'models': ['alias']})):
            result = await list_engine_models(payload)
        self.assertEqual(result['models'], ['alias'])

    async def test_codex_returns_cli_catalog(self):
        import tempfile
        with patch('app.engine_models.CodexEngine.is_available', return_value=True), \
             patch('app.engine_models._isolated_codex_home', side_effect=lambda: tempfile.TemporaryDirectory()), \
             patch('app.engine_models.run_bounded_process', AsyncMock(return_value=(0,
                b'{"models":[{"slug":"cli-model","visibility":"list"},{"slug":"hidden","visibility":"hide"}]}', b''))) as run:
            result = await discover_models('codex', {'codex': {}})
        self.assertEqual(result['models'], ['cli-model'])
        self.assertEqual(run.call_args.args[0][-2:], ['debug', 'models'])
