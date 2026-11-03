"""Discover model identifiers from the configured connection, without static catalogs."""
import json
import tempfile
import httpx
from app.engines.openai_compat_engine import OpenAiCompatibleEngine
from app.engines.codex_engine import CodexEngine, _isolated_codex_home
from app.engines.process_runner import run_bounded_process
from app.process_env import agent_process_environment


async def discover_models(kind, config):
    if kind == 'openai_compat':
        cfg = config.get(kind, {})
        engine = OpenAiCompatibleEngine(cfg.get('base_url'), cfg.get('api_key'), cfg.get('model'))
        if engine.configuration_error:
            raise ValueError(engine.configuration_error)
        headers = {'Accept-Encoding': 'identity'}
        if cfg.get('api_key'):
            headers['Authorization'] = 'Bearer ' + cfg['api_key']
        async with httpx.AsyncClient(timeout=20, trust_env=False, follow_redirects=False) as client:
            async with client.stream('GET', engine.base_url + '/models', headers=headers) as response:
                if response.status_code != 200:
                    raise ValueError(f'Không tải được danh sách model: HTTP {response.status_code}. Kiểm tra URL và API key.')
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 8_000_000:
                        raise ValueError('Danh sách model vượt giới hạn dung lượng.')
        data = json.loads(body)
        rows = data.get('data') if isinstance(data, dict) else None
        field = 'id'
    elif kind == 'codex':
        cfg = config.get(kind, {})
        engine = CodexEngine(cfg.get('binary_path'), cfg.get('model'))
        if not engine.is_available():
            raise ValueError('Không tìm thấy Codex CLI. Kiểm tra đường dẫn binary.')
        with _isolated_codex_home() as home, tempfile.TemporaryDirectory(prefix='aisdo-models-') as cwd:
            env = agent_process_environment('codex')
            env['CODEX_HOME'] = home
            code, out, err = await run_bounded_process(
                [engine.binary_path, 'debug', 'models'], cwd=cwd, env=env, timeout=25)
        if code:
            raise ValueError('Không tải được model từ Codex CLI. Kiểm tra đăng nhập và phiên bản CLI hỗ trợ codex debug models.')
        data = json.loads(out)
        rows = data.get('models') if isinstance(data, dict) else None
        field = 'slug'
    else:
        raise ValueError('Engine này chưa hỗ trợ tải danh sách model; hãy nhập tên model trực tiếp.')
    if not isinstance(rows, list):
        raise ValueError('Kết nối không trả về danh sách model hợp lệ.')
    models = sorted({row[field] for row in rows if isinstance(row, dict)
                     and isinstance(row.get(field), str) and row[field].strip()
                     and len(row[field]) <= 256 and row.get('visibility') != 'hide'})
    if not models:
        raise ValueError('Kết nối không trả về model nào. Kiểm tra quyền truy cập hoặc cấu hình router.')
    return {'models': models, 'engine': kind}
