"""Minimal environment passed to agent and interactive CLI processes."""
import os
from typing import Mapping, Optional


BASE_ENV_KEYS = {
    "PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE",
    "TMPDIR", "TMP", "TEMP", "TERM", "NO_COLOR", "CI", "CODEX_HOME",
    "CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS",
}
ENGINE_ENV_KEYS = {
    "codex": {"OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"},
    "claude": {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"},
    # Antigravity CLI only accepts GEMINI_API_KEY. Passing Google's generic
    # GOOGLE_API_KEY creates unnecessary credential exposure without enabling auth.
    "antigravity": {"GEMINI_API_KEY"},
    "orca": set(),
    "tmux": set(),
}


def agent_process_environment(
    engine: Optional[str] = None,
    source: Mapping[str, str] = os.environ,
) -> dict:
    """Keep runtime basics and only the selected provider's explicit credentials."""
    allowed = BASE_ENV_KEYS | ENGINE_ENV_KEYS.get((engine or "").lower(), set())
    result = {key: value for key, value in source.items() if key in allowed}
    if "HOME" not in result:
        result["HOME"] = os.path.expanduser("~")
    if "PATH" not in result:
        result["PATH"] = os.defpath
    result.setdefault("LANG", "C.UTF-8")
    result.setdefault("TERM", "dumb")
    return result
