import asyncio
import os
import hmac
import hashlib
import logging
import re
import secrets
import tempfile
import threading
import time
import stat
import errno
from urllib.parse import urlsplit
from datetime import datetime
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse, Response
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List, Literal

from app.process_security import protect_process_credentials_from_ptrace
from app.privacy import set_project_privacy_mode, reset_project_privacy_mode
from app.async_work import run_blocking_operation

protect_process_credentials_from_ptrace()

from app.storage import project_storage
from app.generation_errors import GenerationError
from app.orchestrator import orchestrator, activity_tracker, GateAuthenticationError
from app.live_stream import live_stream
from app.real_runner import (
    real_runner, RELEASES_ROOT, WorkspaceFileTooLargeError, validate_git_remote_url
)
from app.templates import STAGE_SECTIONS
from app.delivery_scenarios import list_delivery_scenarios

app = FastAPI(title="AISDO Enterprise Platform — Company Production Edition", version="3.0.0")


class RequestBodyLimitMiddleware:
    """Bound API request buffering before FastAPI parses JSON bodies."""

    BODY_READ_TIMEOUT_SECONDS = 60
    LOGIN_BODY_READ_TIMEOUT_SECONDS = 10
    MAX_CONCURRENT_BUFFERED_REQUESTS = 4
    MAX_CONCURRENT_LOGIN_BUFFERED_REQUESTS = 2

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes
        self._buffer_lock = threading.Lock()
        self._buffered_requests = 0
        self._buffered_login_requests = 0

    async def __call__(self, scope, receive, send):
        if (scope.get("type") != "http" or not scope.get("path", "").startswith("/api/")
                or scope.get("method") not in {"POST", "PUT", "PATCH", "DELETE"}):
            await self.app(scope, receive, send)
            return

        # The per-request byte limit does not bound aggregate memory use.
        # Reject excess readers before buffering so unauthenticated clients
        # cannot multiply the body ceiling across many concurrent requests.
        is_login = scope.get("path") == "/api/auth/login"
        with self._buffer_lock:
            if is_login:
                admitted = (
                    self._buffered_login_requests
                    < self.MAX_CONCURRENT_LOGIN_BUFFERED_REQUESTS
                )
                if admitted:
                    self._buffered_login_requests += 1
            else:
                admitted = self._buffered_requests < self.MAX_CONCURRENT_BUFFERED_REQUESTS
                if admitted:
                    self._buffered_requests += 1
        if not admitted:
            await self._too_many_buffered_requests(send)
            return

        try:
            await self._buffer_and_dispatch(scope, receive, send)
        finally:
            with self._buffer_lock:
                if is_login:
                    self._buffered_login_requests -= 1
                else:
                    self._buffered_requests -= 1

    async def _buffer_and_dispatch(self, scope, receive, send):

        # Login is intentionally reachable without a session, so keep its
        # pre-authentication buffering ceiling close to the token schema size.
        max_bytes = 4096 if scope.get("path") == "/api/auth/login" else self.max_bytes

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        declared_length = headers.get(b"content-length", b"")
        try:
            if declared_length and int(declared_length) > max_bytes:
                await self._too_large(send)
                return
        except ValueError:
            # Let the ASGI body parser reject malformed lengths while the stream
            # limit below still applies to chunked requests.
            pass

        buffered = bytearray()
        body_timeout = (
            self.LOGIN_BODY_READ_TIMEOUT_SECONDS
            if scope.get("path") == "/api/auth/login"
            else self.BODY_READ_TIMEOUT_SECONDS
        )
        deadline = time.monotonic() + body_timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                await self._request_timeout(send)
                return
            try:
                message = await asyncio.wait_for(receive(), timeout=remaining)
            except asyncio.TimeoutError:
                await self._request_timeout(send)
                return
            if message["type"] == "http.disconnect":
                return
            buffered.extend(message.get("body", b""))
            if len(buffered) > max_bytes:
                await self._too_large(send)
                return
            if not message.get("more_body", False):
                break

        body = bytes(buffered)
        replayed = False

        async def replay_receive():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)

    async def _too_many_buffered_requests(self, send):
        body = b'{"detail":"Too many request bodies are being processed"}'
        await send({
            "type": "http.response.start",
            "status": 503,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"retry-after", b"1"),
                (b"connection", b"close"),
            ],
        })
        await send({"type": "http.response.body", "body": body, "more_body": False})

    async def _too_large(self, send):
        body = b'{"detail":"Request body exceeds the 32 MiB limit"}'
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"connection", b"close"),
            ],
        })
        await send({"type": "http.response.body", "body": body, "more_body": False})

    async def _request_timeout(self, send):
        body = b'{"detail":"Request body read timed out"}'
        await send({
            "type": "http.response.start",
            "status": 408,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"connection", b"close"),
            ],
        })
        await send({"type": "http.response.body", "body": body, "more_body": False})


app.add_middleware(RequestBodyLimitMiddleware, max_bytes=32 * 1024 * 1024)

_logger = logging.getLogger("aisdo.auth")
_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
_ADMIN_TOKEN_PATH = os.path.join(_DATA_DIR, ".aisdo_admin_token")


def _load_admin_token() -> str:
    configured = os.getenv("AISDO_ADMIN_TOKEN", "fox@123").strip()
    if configured:
        if len(configured.encode("utf-8")) < 6:
            raise RuntimeError("AISDO_ADMIN_TOKEN must contain at least 6 bytes")
        if len(configured.encode("utf-8")) > 4096:
            raise RuntimeError("AISDO_ADMIN_TOKEN must not exceed 4096 bytes")
        return configured

    if os.name == "nt":
        raise RuntimeError(
            "Set AISDO_ADMIN_TOKEN on Windows; AISDO cannot verify owner-only ACLs "
            "for an automatically generated token file."
        )

    if os.path.islink(_DATA_DIR):
        raise RuntimeError("AISDO data directory must not be a symlink")
    os.makedirs(_DATA_DIR, mode=0o700, exist_ok=True)
    if os.name == "posix":
        directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            directory_fd = os.open(_DATA_DIR, directory_flags)
        except OSError as exc:
            raise RuntimeError("Could not safely open the AISDO data directory") from exc
        try:
            directory_stat = os.fstat(directory_fd)
            current_uid = os.geteuid() if hasattr(os, "geteuid") else directory_stat.st_uid
            if not stat.S_ISDIR(directory_stat.st_mode) or directory_stat.st_uid != current_uid:
                raise RuntimeError("AISDO data directory must be owned by the service user")
            if directory_stat.st_mode & 0o077:
                try:
                    os.fchmod(directory_fd, 0o700)
                except OSError as exc:
                    raise RuntimeError("Could not restrict AISDO data directory permissions") from exc
                directory_stat = os.fstat(directory_fd)
                if directory_stat.st_mode & 0o077:
                    raise RuntimeError("AISDO data directory permissions are not private")
        finally:
            os.close(directory_fd)
    try:
        if os.path.islink(_ADMIN_TOKEN_PATH):
            raise RuntimeError("Stored admin token must not be a symlink")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(_ADMIN_TOKEN_PATH, flags)
    except FileNotFoundError:
        generated = secrets.token_urlsafe(32)
        temp_fd, temp_path = tempfile.mkstemp(prefix=".aisdo-admin-token.", dir=_DATA_DIR)
        try:
            with os.fdopen(temp_fd, "w", encoding="utf-8") as token_file:
                token_file.write(generated)
                token_file.flush()
                os.fsync(token_file.fileno())
            try:
                os.link(temp_path, _ADMIN_TOKEN_PATH)
            except FileExistsError:
                pass
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        if os.path.islink(_ADMIN_TOKEN_PATH):
            raise RuntimeError("Stored admin token must not be a symlink")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(_ADMIN_TOKEN_PATH, flags)

    with os.fdopen(fd, "r", encoding="utf-8") as token_file:
        token_stat = os.fstat(token_file.fileno())
        if not stat.S_ISREG(token_stat.st_mode):
            raise RuntimeError("Stored admin token must be a regular file")
        if os.name == "posix":
            current_uid = os.geteuid() if hasattr(os, "geteuid") else token_stat.st_uid
            if token_stat.st_uid != current_uid or token_stat.st_nlink != 1:
                raise RuntimeError(
                    "Stored admin token must be owned by the service user and have no hard links"
                )
            if token_stat.st_mode & 0o077:
                try:
                    os.fchmod(token_file.fileno(), 0o600)
                except OSError as exc:
                    raise RuntimeError("Could not restrict stored admin token permissions") from exc
                token_stat = os.fstat(token_file.fileno())
                if token_stat.st_mode & 0o077:
                    raise RuntimeError("Stored admin token permissions are not private")
        token = token_file.read(4097).strip()
    if len(token.encode("utf-8")) > 4096:
        raise RuntimeError("Stored admin token is too large")
    if len(token.encode("utf-8")) < 6:
        raise RuntimeError("Stored admin token is invalid; configure AISDO_ADMIN_TOKEN")
    return token


_admin_token = _load_admin_token()
_admin_auth_epoch = hashlib.sha256(_admin_token.encode("utf-8")).hexdigest()
_SESSION_TTL_SECONDS = 8 * 60 * 60

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def require_admin_session(request: Request, call_next):
    # Match the path FastAPI routes on. Avoid a reconstructed request URL here:
    # Host/request-target parsing bugs in framework versions must not change
    # which paths bypass authentication or body-source checks.
    path = request.scope.get("path", "")
    # Reject arbitrary Host headers before CSRF origin checks. Otherwise a
    # DNS-rebinding host can make its Origin compare equal to the supplied
    # Host even though the request reached this local service. Deployments
    # behind a reverse proxy should explicitly list their public hostnames.
    host_header = request.headers.get("host", "")
    try:
        parsed_host = urlsplit(f"//{host_header}")
        request_host = parsed_host.hostname
        # Accessing .port also validates malformed/out-of-range ports.
        _request_port = parsed_host.port
        if (parsed_host.username is not None or parsed_host.password is not None
                or parsed_host.path or parsed_host.query or parsed_host.fragment):
            request_host = None
    except ValueError:
        request_host = None
    allowed_hosts = {"localhost", "127.0.0.1", "::1"}
    allowed_hosts.update(
        host.strip().strip("[]").rstrip(".").lower()
        for host in os.getenv("AISDO_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    )
    if not request_host or request_host.rstrip(".").lower() not in allowed_hosts:
        return JSONResponse({"detail": "Unrecognized Host header"}, status_code=400)

    protected_docs = path in {"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}
    if path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        source = origin or referer
        fetch_site = request.headers.get("sec-fetch-site", "").lower()
        if fetch_site not in {"", "same-origin", "none"}:
            return JSONResponse({"detail": "Cross-origin request rejected"}, status_code=403)
        if not source and path != "/api/auth/login":
            return JSONResponse({"detail": "Request origin is required"}, status_code=403)
        if source:
            try:
                source_parts = urlsplit(source)
                host_header = request.headers.get("host", "")
                host_parts = urlsplit(f"//{host_header}")
                request_scheme = request.url.scheme.lower()
                source_scheme = source_parts.scheme.lower()
                source_port = source_parts.port or (443 if source_scheme == "https" else 80)
                request_port = host_parts.port or (443 if request_scheme == "https" else 80)
                same_origin = (
                    source_scheme in {"http", "https"}
                    and source_scheme == request_scheme
                    and source_parts.hostname is not None
                    and source_parts.username is None
                    and source_parts.password is None
                    and source_parts.path in {"", "/"}
                    and not source_parts.query
                    and not source_parts.fragment
                    and source_parts.hostname.lower() == (host_parts.hostname or "").lower()
                    and source_port == request_port
                )
            except ValueError:
                same_origin = False
            if not same_origin:
                return JSONResponse({"detail": "Cross-origin request rejected"}, status_code=403)
    if ((path.startswith("/api/") and path not in {"/api/health", "/api/auth/login"})
            or protected_docs):
        session = request.cookies.get("aisdo_session", "")
        if not project_storage.auth_session_is_valid(session, auth_epoch=_admin_auth_epoch):
            return JSONResponse(
                {"detail": "Authentication required"},
                status_code=401,
                headers={"X-AISDO-Auth": "required"}
            )
    privacy_token = None
    project_path_parts = path.split("/")
    if path.startswith("/api/projects/") and len(project_path_parts) >= 4:
        import urllib.parse, unicodedata
        raw_id = urllib.parse.unquote(project_path_parts[3])
        project_id = unicodedata.normalize("NFC", raw_id)
        if project_id and not re.fullmatch(r"[\w-]{1,128}", project_id, re.UNICODE):
            return JSONResponse({"detail": "Project not found"}, status_code=404)
        if project_id:
            privacy_mode = project_storage.get_project_privacy_mode(project_id)
            if privacy_mode is None:
                return JSONResponse({"detail": "Project not found"}, status_code=404)
            privacy_token = set_project_privacy_mode(privacy_mode, project_id=project_id)
    try:
        return await call_next(request)
    finally:
        if privacy_token is not None:
            reset_project_privacy_mode(privacy_token)


@app.middleware("http")
async def add_browser_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")

    # The generated prototype is intentionally rendered inside a sandboxed
    # iframe. Keep it frameable by the dashboard while preventing every other
    # application page from being embedded by an untrusted origin.
    is_prototype_document = bool(re.fullmatch(r"/api/projects/[^/]+/prototype", request.url.path))
    if is_prototype_document:
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    else:
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Content-Security-Policy", "frame-ancestors 'none'")
    return response


class AdminLoginPayload(BaseModel):
    token: str = Field(min_length=1, max_length=4096)


@app.post("/api/auth/login")
async def admin_login(payload: AdminLoginPayload, request: Request, response: Response):
    client_key = request.client.host if request.client else "unknown"
    allowed, _blocked_until = project_storage.begin_auth_attempt("admin_login", client_key)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many login attempts; try again later")
    if not hmac.compare_digest(payload.token.encode("utf-8"), _admin_token.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Invalid admin token")

    project_storage.clear_auth_failures("admin_login", client_key)
    now = time.time()
    session = secrets.token_urlsafe(32)
    project_storage.create_auth_session(
        session, now + _SESSION_TTL_SECONDS, auth_epoch=_admin_auth_epoch
    )
    response.set_cookie(
        "aisdo_session",
        session,
        max_age=_SESSION_TTL_SECONDS,
        httponly=True,
        secure=os.getenv("AISDO_COOKIE_SECURE", "1").strip().lower() not in {"0", "false", "no", "off"},
        samesite="strict",
        path="/"
    )
    return {"authenticated": True, "expires_in": _SESSION_TTL_SECONDS}


@app.post("/api/auth/logout")
async def admin_logout(request: Request, response: Response):
    project_storage.revoke_auth_session(request.cookies.get("aisdo_session", ""))
    response.delete_cookie("aisdo_session", path="/", httponly=True, samesite="strict")
    return {"authenticated": False}


@app.on_event("startup")
async def on_startup():
    from app.memory_engine import cognitive_memory
    cognitive_memory.seed_baseline_memories_if_empty()


class CreateProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    idea: str = Field(min_length=1, max_length=20000)
    project_type: str = Field(default="enterprise", max_length=64)
    privacy_mode: bool = False
    existing_repo_path: Optional[str] = Field(default="", max_length=4096)
    in_place_repo: bool = False
    tech_stack: str = Field(default="php-laravel13", max_length=128)
    scale_tier: str = Field(default="1k", max_length=32)
    test_command: Optional[str] = Field(default="", max_length=2048)
    strict_production_mode: bool = False
    delivery_scenario: str = Field(default="", max_length=64)
    source_stack: str = Field(default="", max_length=128)
    takeover_notes: str = Field(default="", max_length=4000)


class EngagementMutationPayload(BaseModel):
    action: str = Field(min_length=1, max_length=64)
    payload: Dict[str, Any] = Field(default_factory=dict)
    actor: Optional[str] = Field(default="Fox (CTO)", max_length=128)


class GateDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "CHANGES_REQUESTED", "REJECTED"] = "APPROVED"
    comment: Optional[str] = Field(default=None, max_length=20000)
    actor_name: Optional[str] = Field(default="Fox", max_length=128)
    actor_role: Optional[str] = Field(default="CTO", max_length=64)
    gate_pin: Optional[str] = Field(default=None, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=128)


class ProjectSettingsPayload(BaseModel):
    tech_stack: Optional[str] = Field(default=None, max_length=128)
    scale_tier: Optional[str] = Field(default=None, max_length=32)
    test_command: Optional[str] = Field(default=None, max_length=2048)
    strict_production_mode: Optional[bool] = None
    privacy_mode: Optional[bool] = None
    actor: Optional[str] = Field(default="Fox (CTO)", max_length=128)


class GitBranchPayload(BaseModel):
    branch_name: str = Field(min_length=1, max_length=255)
    create_new: bool = False
    actor: Optional[str] = Field(default="Fox (CTO)", max_length=128)


class GitRemotePayload(BaseModel):
    remote_url: Optional[str] = Field(default="", max_length=2048)
    action: Literal["status", "set_remote", "push", "pull"] = "status"
    branch: Optional[str] = Field(default="", max_length=255)
    actor: Optional[str] = Field(default="Fox (CTO)", max_length=128)


class BreakGlassRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=20000)


class ReviseStageRequest(BaseModel):
    feedback: str = Field(min_length=1, max_length=20000)


class DirectEditStageRequest(BaseModel):
    content: str = Field(max_length=1_000_000)
    commit_note: Optional[str] = Field(default="Chỉnh sửa trực tiếp (Fox)", max_length=512)


class IntakeClarificationPayload(BaseModel):
    answers: Dict[str, str] = Field(default_factory=dict)
    auto_rerun: bool = True


class ConstitutionUpdatePayload(BaseModel):
    constitution: str = Field(max_length=200_000)


class SpecClarificationResolvePayload(BaseModel):
    resolution: str = Field(min_length=1, max_length=10_000)


class ChangeRequestPayload(BaseModel):
    title: str = Field(min_length=1, max_length=256)
    description: str = Field(min_length=1, max_length=20000)
    target_version: Optional[str] = Field(default="", max_length=64)


class WbsTaskPayload(BaseModel):
    task_id: Optional[str] = Field(default="", max_length=128)
    title: str = Field(min_length=1, max_length=512)
    module_name: Optional[str] = Field(default="", max_length=512)
    action_type: Optional[str] = Field(default="CREATE", max_length=32)  # CREATE, MODIFY, BUGFIX, REFACTOR
    depends_on: Optional[str] = Field(default="", max_length=2048)
    assignee: Optional[str] = Field(default="Alex (Dev)", max_length=128)
    priority: Optional[str] = Field(default="P0", max_length=32)
    points: Optional[int] = Field(default=5, ge=0, le=1000)
    sprint_version: Optional[str] = Field(default="", max_length=64)
    status: Optional[str] = Field(default="", max_length=64)
    description: Optional[str] = Field(default="", max_length=20000)
    acceptance_criteria: Optional[str] = Field(default="", max_length=20000)
    subsystem_id: Optional[str] = Field(default="core", max_length=128)
    epic_id: Optional[str] = Field(default="", max_length=128)


class TaskCodeUpdatePayload(BaseModel):
    source_code: str = Field(max_length=5_000_000)
    test_code: str = Field(max_length=5_000_000)
    commit_note: Optional[str] = Field(default="", max_length=512)


class WorkspaceFileUpdatePayload(BaseModel):
    path: str = Field(min_length=1, max_length=4096)
    content: str = Field(max_length=5_000_000)
    commit_msg: Optional[str] = Field(default="", max_length=512)


class WorkspaceRunTestPayload(BaseModel):
    test_path: str = Field(min_length=1, max_length=1024)


class PrototypeGeneratePayload(BaseModel):
    custom_feedback: str = Field(default="", max_length=20000)


class RLTrainerTriggerPayload(BaseModel):
    epochs: int = Field(default=3, ge=1, le=100)
    learning_rate: float = Field(default=5e-5, gt=0, le=1, allow_inf_nan=False)
    adapter_name: Optional[str] = Field(default=None, max_length=64)


class WorkspaceDiscardPayload(BaseModel):
    path: Optional[str] = Field(default="", max_length=4096)


class EngineConfigPayload(BaseModel):
    active_engine: Optional[Literal["antigravity", "openai_compat", "claude_code", "codex", "orca", "mock"]] = None
    antigravity_model: Optional[str] = Field(default=None, max_length=256)
    antigravity_bin: Optional[str] = Field(default=None, max_length=4096)
    openai_base_url: Optional[str] = Field(default=None, max_length=2048)
    openai_api_key: Optional[str] = Field(default=None, max_length=4096)
    openai_model: Optional[str] = Field(default=None, max_length=256)
    claude_bin: Optional[str] = Field(default=None, max_length=4096)
    codex_bin: Optional[str] = Field(default=None, max_length=4096)
    codex_model: Optional[str] = Field(default=None, max_length=256)
    orca_bin: Optional[str] = Field(default=None, max_length=4096)


class EngineTestPayload(BaseModel):
    config: Optional[EngineConfigPayload] = None
    engine_kind: Optional[Literal["antigravity", "openai_compat", "claude_code", "codex", "orca", "mock"]] = None


class TmuxSeatStartPayload(BaseModel):
    seat_id: str = Field(default="alex_dev", min_length=1, max_length=64)
    project_id: str = Field(default="", max_length=128, pattern=r"^[A-Za-z0-9_-]*$")


class TmuxSeatInputPayload(BaseModel):
    command: str = Field(min_length=1, max_length=10000)


class MemoryConsolidatePayload(BaseModel):
    bank_id: Optional[str] = Field(default=None, max_length=128)
    min_group_size: int = Field(default=2, ge=2, le=200, strict=True)


class RetainMemoryPayload(BaseModel):
    bank_id: Optional[str] = Field(default="global", max_length=128)
    memory_type: Optional[str] = Field(default="WORLD_FACT", max_length=64)
    agent_role: Optional[str] = Field(default="User", max_length=128)
    title: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1, max_length=50000)
    tags: Optional[List[str]] = Field(default_factory=list, max_length=100)
    project_id: Optional[str] = Field(default="", max_length=128)
    metadata: Optional[Dict[str, Any]] = {}
    confidence: Optional[float] = Field(default=1.0, ge=0, le=1, allow_inf_nan=False)
    supersedes_id: Optional[str] = Field(default=None, max_length=128)
    auto_resolve_contradiction: Optional[bool] = False


class ReflectMemoryPayload(BaseModel):
    bank_id: Optional[str] = Field(default="global", max_length=128)
    query: str = Field(min_length=1, max_length=2000)
    agent_role: Optional[str] = Field(default=None, max_length=128)
    limit: Optional[int] = Field(default=3, ge=1, le=20)


@app.get("/")
async def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
async def health():
    # This endpoint is intentionally unauthenticated for load balancers and
    # container health checks. Keep it to liveness data; engine selection and
    # installed CLI details are available only through the authenticated
    # /api/settings/engine endpoint.
    return {
        "status": "ok",
        "app": "AISDO Enterprise",
        "version": "3.1.0",
        "sdlc_stages": 9,
        "storage_engine": "SQLite WAL + SHA-256 Hash Chain",
    }


@app.get("/api/settings/engine")
async def get_engine_settings():
    from app.engines.router import engine_router
    return engine_router.get_status()


def build_engine_config(payload: EngineConfigPayload, current_config: Dict[str, Any], *, require_model: bool = True):
    new_cfg = {}
    if payload.active_engine:
        new_cfg["active_engine"] = payload.active_engine
    
    if payload.antigravity_model is not None or payload.antigravity_bin is not None:
        agy = current_config.get("antigravity", {}).copy()
        if payload.antigravity_model is not None:
            agy["model"] = payload.antigravity_model
        if payload.antigravity_bin is not None:
            agy["binary_path"] = payload.antigravity_bin
        new_cfg["antigravity"] = agy

    if payload.openai_base_url is not None or payload.openai_api_key is not None or payload.openai_model is not None:
        oai = current_config.get("openai_compat", {}).copy()
        if payload.openai_base_url is not None:
            oai["base_url"] = payload.openai_base_url
        if payload.openai_api_key is not None and payload.openai_api_key.strip():
            oai["api_key"] = payload.openai_api_key
        if payload.openai_model is not None:
            oai["model"] = payload.openai_model
        new_cfg["openai_compat"] = oai

    if payload.claude_bin is not None:
        cl = current_config.get("claude_code", {}).copy()
        cl["binary_path"] = payload.claude_bin
        new_cfg["claude_code"] = cl

    if payload.codex_bin is not None or payload.codex_model is not None:
        cdx = current_config.get("codex", {}).copy()
        if payload.codex_bin is not None:
            cdx["binary_path"] = payload.codex_bin
        if payload.codex_model is not None:
            cdx["model"] = payload.codex_model
        new_cfg["codex"] = cdx

    if payload.orca_bin is not None:
        orc = current_config.get("orca", {}).copy()
        orc["binary_path"] = payload.orca_bin
        new_cfg["orca"] = orc

    if "openai_compat" in new_cfg:
        from app.engines.openai_compat_engine import OpenAiCompatibleEngine
        error = OpenAiCompatibleEngine._validate_endpoint(new_cfg["openai_compat"].get("base_url", ""))
        if error:
            raise HTTPException(status_code=422, detail=error)
        if require_model and not new_cfg["openai_compat"].get("model", "").strip():
            raise HTTPException(status_code=422, detail="Cần nhập model API.")
    return new_cfg


@app.post("/api/settings/engine")
async def update_engine_settings(payload: EngineConfigPayload):
    from app.engines.router import engine_router
    new_cfg = build_engine_config(payload, engine_router.config)
    engine_router.save_config(new_cfg)
    return {"status": "ok", "settings": engine_router.get_status()}


@app.post("/api/settings/engine/test")
async def test_engine_settings(payload: Optional[EngineTestPayload] = None):
    from app.engines.router import engine_router
    kind = payload.engine_kind if payload else None
    if payload and payload.config:
        import copy
        from app.engines.router import EngineRouter
        # Build an isolated in-memory router; connection tests never persist drafts.
        draft = object.__new__(EngineRouter)
        draft.config = copy.deepcopy(engine_router.config)
        draft.config.update(build_engine_config(payload.config, draft.config))
        draft.engines = {}
        draft._init_engines()
        return await draft.test_connection(kind or draft.config.get("active_engine"))
    return await engine_router.test_connection(kind)


@app.post("/api/settings/engine/models")
async def list_engine_models(payload: EngineTestPayload):
    import copy
    from app.engines.router import engine_router
    from app.engine_models import discover_models
    config = copy.deepcopy(engine_router.config)
    if payload.config:
        config.update(build_engine_config(payload.config, config, require_model=False))
    kind = payload.engine_kind or config.get("active_engine")
    try:
        return await discover_models(kind, config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=503, detail="Không tải được danh sách model. Kiểm tra kết nối, đăng nhập và cấu hình engine.") from None


@app.get("/api/delivery-scenarios")
async def get_delivery_scenarios():
    return list_delivery_scenarios()


@app.get("/api/projects")
async def get_projects():
    return project_storage.list_projects()


@app.get("/api/portfolio")
async def get_portfolio():
    return orchestrator.get_portfolio()


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    p = project_storage.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    orchestrator._ensure_workspace_binding(p)
    return p


def _require_project(project_id: str) -> Dict[str, Any]:
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.post("/api/projects")
async def create_project(req: CreateProjectRequest):
    try:
        return orchestrator.create_project(
            name=req.name,
            idea=req.idea,
            project_type=req.project_type,
            privacy_mode=req.privacy_mode,
            existing_repo_path=req.existing_repo_path or "",
            in_place_repo=req.in_place_repo,
            tech_stack=req.tech_stack,
            scale_tier=req.scale_tier,
            test_command=req.test_command or "",
            strict_production_mode=req.strict_production_mode,
            delivery_scenario=req.delivery_scenario,
            source_stack=req.source_stack,
            takeover_notes=req.takeover_notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        _logger.exception("Failed to create project")
        raise HTTPException(status_code=500, detail=f"Lỗi khởi tạo dự án: {exc}") from exc


@app.get("/api/projects/{project_id}/analysis-board")
async def get_project_analysis_board(project_id: str):
    from app.analysis_board import build_analysis_board
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return build_analysis_board(project)


@app.get("/api/projects/{project_id}/status-report")
async def get_project_status_report(project_id: str):
    try:
        return orchestrator.get_status_report(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/engagement")
async def get_project_engagement(project_id: str):
    try:
        return orchestrator.get_engagement(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/engagement")
async def mutate_project_engagement(project_id: str, req: EngagementMutationPayload):
    try:
        return orchestrator.mutate_engagement(
            project_id=project_id,
            action=req.action,
            payload=req.payload,
            actor=req.actor or "Fox (CTO)",
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    # Wait for local stage/task execution before moving its workspace to trash.
    async with orchestrator._get_lock(project_id):
        res = await run_blocking_operation(orchestrator.delete_project, project_id)
    if not res.get("deleted"):
        raise HTTPException(status_code=404, detail="Project not found")
    return res


@app.get("/api/projects/{project_id}/subsystems")
async def get_project_subsystems(project_id: str):
    return project_storage.get_subsystems(project_id)


@app.get("/api/projects/{project_id}/contracts")
async def get_project_contracts(project_id: str):
    return project_storage.get_contracts(project_id)


@app.get("/api/projects/{project_id}/topology")
async def get_project_topology(project_id: str):
    try:
        return orchestrator.get_subsystems_topology(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/spec-graph")
async def get_project_spec_graph(project_id: str):
    try:
        from app.spec_graph import spec_graph_engine
        return spec_graph_engine.build_project_spec_graph(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/spec-graph/sync-invariants")
async def sync_project_invariants_to_memory(project_id: str):
    """Syncs project Invariants (INV) into Cognitive Memory as immutable WORLD_FACTs."""
    try:
        from app.spec_graph import spec_graph_engine
        synced = spec_graph_engine.sync_invariants_to_cognitive_memory(project_id)
        return {"project_id": project_id, "synced_invariants": len(synced), "memories": synced}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/spec-graph/check-contradictions")
async def check_spec_belief_contradictions(project_id: str, payload: Dict[str, Any]):
    """Checks whether candidate text violates any active Living Invariants or World Facts."""
    try:
        from app.spec_graph import spec_graph_engine
        text = payload.get("text", "")
        return spec_graph_engine.detect_belief_contradictions(project_id, text)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/spec-refinements")
async def propose_spec_refinement(project_id: str, payload: Dict[str, Any]):
    try:
        from app.spec_graph import spec_graph_engine
        return spec_graph_engine.propose_spec_refinement(
            project_id=project_id,
            task_id=payload.get("task_id", "GENERAL"),
            proposal_title=payload.get("proposal_title", "Đề xuất cập nhật đặc tả"),
            details=payload.get("details", ""),
            author=payload.get("author", "Charlie (QA Lead)")
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/ast/symbols")
async def get_project_ast_symbols(project_id: str):
    from app.ast_indexer import ast_symbol_indexer
    ws_path = real_runner.get_workspace_path(project_id)
    return ast_symbol_indexer.index_workspace(ws_path)


# =============================================================================
# COGNITIVE MEMORY API (HINDSIGHT-INSPIRED 3-VERB & 4-TIER REPRESENTATION)
# =============================================================================

@app.get("/api/memory/banks")
async def get_memory_banks():
    """Returns summaries and statistics for all cognitive memory banks."""
    from app.memory_engine import cognitive_memory
    return cognitive_memory.list_banks(project_id=None)


@app.get("/api/memory/search")
async def search_memory(
    bank_id: Optional[str] = Query(default=None, max_length=128),
    query: str = Query(default="", max_length=2000),
    memory_type: Optional[str] = Query(default=None, max_length=64),
    agent_role: Optional[str] = Query(default=None, max_length=128),
    limit: int = Query(default=10, ge=1, le=100),
    only_active: bool = True
):
    """Hybrid lexical (FTS5 BM25) + temporal recall of memories."""
    from app.memory_engine import cognitive_memory
    return cognitive_memory.recall(
        bank_id=bank_id,
        query=query,
        memory_type=memory_type,
        agent_role=agent_role,
        limit=limit,
        only_active=only_active,
        project_id=None,
    )


@app.post("/api/memory/retain")
async def retain_memory(payload: RetainMemoryPayload):
    """Retains a memory item, supporting belief updates and contradiction handling."""
    from app.memory_engine import cognitive_memory
    return cognitive_memory.retain(
        bank_id=payload.bank_id or "global",
        memory_type=payload.memory_type or "WORLD_FACT",
        agent_role=payload.agent_role or "User",
        title=payload.title,
        content=payload.content,
        tags=payload.tags or [],
        project_id=payload.project_id or "",
        metadata=payload.metadata or {},
        confidence=payload.confidence if payload.confidence is not None else 1.0,
        supersedes_id=payload.supersedes_id,
        auto_resolve_contradiction=bool(payload.auto_resolve_contradiction)
    )


@app.post("/api/memory/reflect")
async def reflect_memory(payload: ReflectMemoryPayload):
    """Reflects on memories and synthesizes structured guidance for agent prompts."""
    from app.memory_engine import cognitive_memory
    return cognitive_memory.reflect(
        bank_id=payload.bank_id or "global",
        query=payload.query,
        agent_role=payload.agent_role,
        limit=payload.limit or 3,
        project_id=None,
    )


@app.post("/api/memory/consolidate")
async def consolidate_memory(payload: Optional[MemoryConsolidatePayload] = None):
    """Triggers memory consolidation routine (Sleep/Dreaming cycle to synthesize Mental Models)."""
    from app.memory_engine import cognitive_memory
    p = payload or MemoryConsolidatePayload()
    return cognitive_memory.consolidate_memories(bank_id=p.bank_id, min_group_size=p.min_group_size)


@app.post("/api/memory/{memory_id}/invalidate")
async def invalidate_memory(memory_id: str, payload: Dict[str, Any] = None):
    """Marks a memory as superseded or invalidated due to contradiction."""
    from app.memory_engine import cognitive_memory
    reason = (payload or {}).get("reason", "Manual invalidation via API")
    success = cognitive_memory.invalidate(memory_id, reason=reason)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found or already invalidated")
    return {"status": "ok", "memory_id": memory_id, "invalidated": True}


@app.delete("/api/memory/{memory_id}")
async def delete_memory(memory_id: str):
    from app.memory_engine import cognitive_memory
    success = cognitive_memory.delete(memory_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"status": "ok", "memory_id": memory_id, "deleted": True}


@app.post("/api/mcp")
async def mcp_http_endpoint(req: Dict[str, Any]):
    """Standard Model Context Protocol (MCP) JSON-RPC 2.0 endpoint for external AI IDEs (Cursor, Claude Code)."""
    from app.mcp_server import mcp_server
    return mcp_server.handle_request(req)


# =============================================================================
# PERSISTENT TMUX SEATS & OPENRIG SPEC API
# =============================================================================

@app.get("/api/tmux/status")
async def get_tmux_status(project_id: Optional[str] = None):
    """Returns status of tmux multiplexer and all standard persistent agent seats."""
    from app.tmux_runner import tmux_harness
    if project_id and project_storage.get_project_privacy_mode(project_id) is not False:
        raise HTTPException(
            status_code=403,
            detail="Persistent external agent seats require a confirmed non-private project",
        )
    active_sessions = [
        session for session in tmux_harness.list_active_sessions()
        if not _is_private_project_tmux_session(session.get("session_name"))
    ]
    return {
        "tmux_available": tmux_harness.is_available(),
        "seats": tmux_harness.get_seats_status(project_id=project_id),
        "active_sessions": active_sessions
    }


def _is_private_project_tmux_session(session_name: str) -> bool:
    """Identify a persistent external CLI seat bound to a privacy-mode project."""
    from app.tmux_runner import AGENT_SEAT_ROLES

    if not isinstance(session_name, str):
        return False
    for seat_id in AGENT_SEAT_ROLES:
        suffix = f"_{seat_id}"
        if session_name.startswith("aisdo_") and session_name.endswith(suffix):
            project_id = session_name[len("aisdo_"):-len(suffix)]
            if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", project_id):
                # A removed or unreadable project has no persisted policy to
                # authorize disclosure of a still-running terminal session.
                return project_storage.get_project_privacy_mode(project_id) is not False
            return False
    return False


def _reject_private_project_tmux_session(session_name: str) -> None:
    """Do not expose, modify, or feed data through private-project CLI seats."""
    if _is_private_project_tmux_session(session_name):
        raise HTTPException(
            status_code=403,
            detail="Persistent external agent seats are disabled for projects in privacy mode",
        )


@app.post("/api/tmux/seats/start")
async def start_tmux_seat(payload: TmuxSeatStartPayload):
    """Starts or ensures a persistent tmux seat for an agent."""
    from app.tmux_runner import AGENT_SEAT_ROLES, tmux_harness
    seat_id = payload.seat_id
    if not isinstance(seat_id, str) or seat_id not in AGENT_SEAT_ROLES:
        raise HTTPException(status_code=400, detail="Unknown AISDO agent seat")
    project_id = payload.project_id
    if project_id and project_storage.get_project_privacy_mode(project_id) is not False:
        raise HTTPException(
            status_code=403,
            detail="Persistent external agent seats require a confirmed non-private project",
        )
    try:
        cwd = real_runner.get_workspace_path(project_id) if project_id else None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        _logger.exception("Failed to start tmux seat")
        raise HTTPException(status_code=500, detail=f"Lỗi khởi động tmux seat: {exc}") from exc
    s_name = tmux_harness.build_session_name(seat_id, project_id)
    success = tmux_harness.ensure_session(s_name, cwd=cwd)
    return {
        "success": success,
        "session_name": s_name,
        "attach_command": f"tmux attach -t {s_name}"
    }


@app.get("/api/tmux/seats/{session_name}/output")
async def get_tmux_seat_output(session_name: str, lines: int = Query(default=100, ge=1, le=1000)):
    """Captures the live terminal buffer of an active agent seat."""
    from app.tmux_runner import tmux_harness
    _reject_private_project_tmux_session(session_name)
    output = tmux_harness.capture_pane(session_name, lines=lines)
    return {
        "session_name": session_name,
        "output": output,
        "timestamp": datetime.now().isoformat()
    }


@app.post("/api/tmux/seats/{session_name}/send")
async def send_tmux_seat_input(session_name: str, payload: TmuxSeatInputPayload):
    """Sends keystrokes or a prompt into an active agent seat."""
    from app.tmux_runner import tmux_harness
    _reject_private_project_tmux_session(session_name)
    cmd = payload.command
    success = tmux_harness.send_keys(session_name, cmd, enter=True)
    return {"session_name": session_name, "sent": success}


@app.delete("/api/tmux/seats/{session_name}")
async def kill_tmux_seat(session_name: str):
    from app.tmux_runner import tmux_harness
    _reject_private_project_tmux_session(session_name)
    success = tmux_harness.kill_session(session_name)
    return {"session_name": session_name, "killed": success}


@app.post("/api/tmux/snapshot")
async def snapshot_tmux_seats():
    """Captures a snapshot of all active tmux sessions and buffers."""
    from app.tmux_runner import tmux_harness
    active_sessions = [
        session for session in tmux_harness.list_active_sessions()
        if not _is_private_project_tmux_session(session.get("session_name"))
    ]
    return tmux_harness.snapshot_seats(active_sessions=active_sessions)


@app.get("/api/openrig/spec")
async def get_openrig_spec(project_id: Optional[str] = None):
    """Generates a declarative RigSpec (rig.yaml) for OpenRig multi-agent harness."""
    from app.tmux_runner import tmux_harness
    pid = project_id or "aisdo_enterprise"
    p = project_storage.get_project(pid) if pid else None
    if p is not None and project_storage.get_project_privacy_mode(pid) is not False:
        raise HTTPException(
            status_code=403,
            detail="External OpenRig specifications require a confirmed non-private project",
        )
    if project_id and p is None:
        raise HTTPException(status_code=404, detail="Project not found")
    p_name = p.get("name", pid) if p else pid
    ws = real_runner.get_workspace_path(pid) if p else ""
    yaml_text = tmux_harness.generate_openrig_spec(pid, p_name, ws)
    return Response(content=yaml_text, media_type="text/yaml")


@app.get("/api/projects/{project_id}/stages/{stage_id}/diff")
async def get_stage_diff(project_id: str, stage_id: int, from_ver: str = "", to_ver: str = ""):
    try:
        return orchestrator.get_stage_version_diff(project_id, stage_id, from_ver, to_ver)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/intake/clarifications")
async def get_intake_clarifications(project_id: str):
    from app.intake_service import get_project_clarifications
    try:
        return get_project_clarifications(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/intake/clarifications")
async def submit_intake_clarifications(project_id: str, payload: IntakeClarificationPayload):
    from app.intake_service import reexecute_intake, save_project_clarifications
    try:
        if payload.auto_rerun:
            return await reexecute_intake(project_id, payload.answers)
        else:
            return save_project_clarifications(project_id, payload.answers)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/stages/{stage_id}/run")
async def run_stage(project_id: str, stage_id: int):
    try:
        return await orchestrator.run_stage(project_id, stage_id)
    except GenerationError as e:
        raise HTTPException(status_code=503, detail=e.as_dict())
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/generate-baseline")
async def generate_baseline_docs(project_id: str):
    try:
        return await orchestrator.generate_baseline_docs(project_id)
    except GenerationError as e:
        raise HTTPException(status_code=503, detail=e.as_dict())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/phases/{stage_id}/revise")
@app.post("/api/projects/{project_id}/stages/{stage_id}/revise")
async def revise_stage(project_id: str, stage_id: int, req: ReviseStageRequest):
    try:
        return await orchestrator.revise_stage_with_feedback(project_id, stage_id, req.feedback)
    except GenerationError as e:
        raise HTTPException(status_code=503, detail=e.as_dict())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/phases/{stage_id}/sections/{section_key}/regenerate")
@app.post("/api/projects/{project_id}/stages/{stage_id}/sections/{section_key}/regenerate")
async def regenerate_section(project_id: str, stage_id: int, section_key: str, req: ReviseStageRequest):
    try:
        return await orchestrator.regenerate_single_section(project_id, stage_id, section_key, req.feedback)
    except GenerationError as e:
        raise HTTPException(status_code=503, detail=e.as_dict())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/stages/sections")
async def get_all_stage_sections():
    return STAGE_SECTIONS


@app.get("/api/projects/{project_id}/prototype")
async def get_project_prototype(project_id: str):
    from app.ui_prototyper import PrototypeFileTooLargeError, ui_prototyper
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        html_content = ui_prototyper.read_prototype_file(project_id)
    except PrototypeFileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail="Prototype has not been generated") from e
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    return Response(
        content=html_content,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": (
                "sandbox allow-scripts; default-src 'none'; "
                # Prototype HTML is agent-generated and runs with scripts in
                # an opaque-origin sandbox. Do not let it issue authenticated
                # same-origin subresource requests (for example, via img/src).
                "script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "font-src data:; img-src data:; media-src data:; "
                "connect-src 'none'; frame-ancestors 'self'; "
                "frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
            )
        }
    )


@app.post("/api/projects/{project_id}/prototype/ensure")
async def ensure_project_prototype(project_id: str):
    from app.ui_prototyper import PrototypeFileTooLargeError, ui_prototyper
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        try:
            html_content = ui_prototyper.read_prototype_file(project_id)
        except FileNotFoundError:
            html_content = await ui_prototyper.generate_prototype(project)
    except PrototypeFileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e)) from e
    return {"status": "READY", "project_id": project_id, "file_size": len(html_content)}


@app.post("/api/projects/{project_id}/prototype/generate")
async def generate_project_prototype(project_id: str, req: Optional[PrototypeGeneratePayload] = None):
    from app.ui_prototyper import PrototypeFileTooLargeError, ui_prototyper
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    custom_feedback = req.custom_feedback if req else ""

    try:
        html_content = await ui_prototyper.generate_prototype(project, custom_feedback=custom_feedback)
    except PrototypeFileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e)) from e
    return {
        "status": "SUCCESS",
        "project_id": project_id,
        "prototype_url": f"/api/projects/{project_id}/prototype",
        "file_size": len(html_content),
        "custom_feedback": custom_feedback
    }


@app.post("/api/projects/{project_id}/prototype/scaffold-react")
async def scaffold_project_react(project_id: str):
    from app.ui_prototyper import ui_prototyper
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    def scaffold():
        return ui_prototyper.scaffold_react_project(project_storage.get_project(project_id))

    return await _mutate_project_workspace(project_id, scaffold, whole_workspace=False)


@app.post("/api/projects/{project_id}/stages/advance")
async def advance_stage(project_id: str):
    try:
        return await orchestrator.advance_stage(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/gates/{gate_key}/decision")
async def decide_gate(project_id: str, gate_key: str, req: GateDecisionRequest, request: Request):
    client_key = request.client.host if request.client else "unknown"
    allowed, _blocked_until = project_storage.begin_auth_attempt("gate_approval", client_key)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many invalid gate credentials; try again later")
    try:
        result = await orchestrator.approve_gate(
            project_id=project_id,
            gate_key=gate_key,
            decision=req.decision,
            comment=req.comment or "",
            actor_name=req.actor_name or "Fox",
            actor_role=req.actor_role or "CTO",
            gate_pin=req.gate_pin or "",
            totp_code=req.totp_code or ""
        )
        project_storage.clear_auth_failures("gate_approval", client_key)
        return result
    except GateAuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/projects/{project_id}/settings")
async def update_project_settings(project_id: str, req: ProjectSettingsPayload):
    try:
        return orchestrator.update_project_settings(
            project_id=project_id,
            settings=req.model_dump(exclude_unset=True),
            actor=req.actor or "Fox (CTO)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/git")
async def get_project_git_info(project_id: str):
    try:
        return orchestrator.get_project_git_info(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/git/branch")
async def switch_or_create_git_branch(project_id: str, req: GitBranchPayload):
    try:
        return await _mutate_project_workspace(
            project_id, orchestrator.switch_or_create_git_branch, whole_workspace=True,
            project_id=project_id,
            branch_name=req.branch_name,
            create_new=req.create_new,
            actor=req.actor or "Fox (CTO)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/git/remote")
async def sync_project_git_remote(project_id: str, req: GitRemotePayload):
    try:
        operation = _mutate_project_workspace if req.action == "pull" else _run_project_git_operation
        return await operation(
            project_id, orchestrator.sync_project_git_remote,
            project_id=project_id,
            remote_url=req.remote_url or "",
            action=req.action,
            branch=req.branch or "",
            actor=req.actor or "Fox (CTO)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class MultiRepoSyncPayload(BaseModel):
    remote_urls: Optional[Dict[str, str]] = Field(default=None, max_length=100)  # subsystem_id -> remote URL
    action: Literal["status", "push", "pull"] = "status"
    actor: Optional[str] = Field(default="Fox (CTO)", max_length=128)


class SubsystemRepoPayload(BaseModel):
    repo_url: str = Field(min_length=1, max_length=2048)


class CutoverReviewPayload(BaseModel):
    subsystem_ids: List[str] = Field(default_factory=list, max_length=100)
    wave_assignments: Dict[str, str] = Field(default_factory=dict)
    materialize: bool = False
    confirm: bool = False
    actor: Optional[str] = Field(default="Fox (CTO)", max_length=128)


@app.post("/api/projects/{project_id}/subsystems/{subsystem_id}/repo")
async def update_subsystem_repo(project_id: str, subsystem_id: str, req: SubsystemRepoPayload):
    try:
        repo_url = validate_git_remote_url(req.repo_url)
        project_storage.set_subsystem_repo_url(project_id, subsystem_id, repo_url)
        return {"status": "SUCCESS", "subsystem_id": subsystem_id, "repo_url": repo_url}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/cutover/preview")
async def preview_project_cutover(project_id: str):
    try:
        return orchestrator.review_cutover(project_id, materialize=False, confirm=False)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/cutover")
async def apply_project_cutover(project_id: str, req: CutoverReviewPayload):
    try:
        if req.materialize:
            return await _mutate_project_workspace(
                project_id, orchestrator.review_cutover, whole_workspace=False,
                project_id=project_id,
                subsystem_ids=req.subsystem_ids,
                wave_assignments=req.wave_assignments,
                materialize=True,
                confirm=req.confirm,
                actor=req.actor or "Fox (CTO)",
            )
        return orchestrator.review_cutover(
            project_id,
            subsystem_ids=list(req.subsystem_ids),
            wave_assignments=req.wave_assignments,
            materialize=False,
            confirm=False,
            actor=req.actor or "Fox (CTO)",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/repos/split")
async def split_project_repos(project_id: str):
    try:
        return await _mutate_project_workspace(
            project_id, orchestrator.split_project_into_repos, whole_workspace=False,
            project_id=project_id,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/repos/sync")
async def sync_project_repos(project_id: str, req: MultiRepoSyncPayload):
    try:
        remote_urls = {
            sid: validate_git_remote_url(url)
            for sid, url in (req.remote_urls or {}).items()
        }
        operation = _mutate_project_workspace if req.action == "pull" else _run_project_git_operation
        return await operation(
            project_id, orchestrator.sync_project_multirepo,
            project_id=project_id, remote_urls=remote_urls, action=req.action, actor=req.actor or "Fox (CTO)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/repos/monorepo-tooling")
async def setup_monorepo_tooling_api(project_id: str):
    try:
        return await _mutate_project_workspace(
            project_id, orchestrator.setup_monorepo_tooling, whole_workspace=False,
            project_id=project_id,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class ContractAuditPayload(BaseModel):
    proposed_contracts: Optional[List[Dict[str, Any]]] = Field(default=None, max_length=1000)


class ContractDiffPayload(BaseModel):
    old_contract: Dict[str, Any]
    new_contract: Dict[str, Any]


@app.post("/api/projects/{project_id}/contracts/audit")
async def audit_contracts_api(project_id: str, req: Optional[ContractAuditPayload] = None):
    try:
        proposed = req.proposed_contracts if req else None
        return orchestrator.audit_contract_breaking_changes(project_id, proposed_contracts=proposed)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/contracts/diff")
async def diff_contracts_api(project_id: str, req: ContractDiffPayload):
    try:
        from app.contract_sentinel import contract_sentinel
        subsystems = [s["subsystem_id"] for s in project_storage.get_subsystems(project_id)]
        return contract_sentinel.compare_contracts(req.old_contract, req.new_contract, consumer_list=subsystems)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl/evaluate")
async def evaluate_rl_rewards(project_id: str):
    try:
        return orchestrator.evaluate_project_rewards(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/rl/trajectories")
async def get_rl_trajectories(project_id: str, limit: int = Query(default=50, ge=1, le=1000)):
    try:
        _require_project(project_id)
        return orchestrator.get_rl_trajectories(project_id, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl/export")
async def export_rl_dataset(project_id: str):
    try:
        _require_project(project_id)
        return orchestrator.export_rl_training_dataset(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/rl-trainer/status")
async def get_rl_trainer_status(project_id: str):
    try:
        _require_project(project_id)
        from app.rl_trainer import rl_trainer_engine
        return rl_trainer_engine.get_trainer_status(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl-trainer/trigger")
async def trigger_rl_trainer(project_id: str, payload: Optional[RLTrainerTriggerPayload] = None):
    try:
        from app.rl_trainer import rl_trainer_engine
        p = payload or RLTrainerTriggerPayload()
        async with orchestrator._get_lock(project_id):
            _require_project(project_id)
            return await rl_trainer_engine.trigger_training_job(
                project_id=project_id,
                total_epochs=p.epochs,
                learning_rate=p.learning_rate,
                target_adapter_name=p.adapter_name
            )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl-trainer/activate-adapter")
async def activate_rl_adapter(project_id: str, payload: Dict[str, Any]):
    try:
        _require_project(project_id)
        from app.rl_trainer import rl_trainer_engine
        adapter_id = payload.get("adapter_id", "BASE_MODEL")
        return rl_trainer_engine.activate_adapter(project_id, adapter_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/break-glass")
async def break_glass(project_id: str, req: BreakGlassRequest):
    try:
        return await orchestrator.trigger_hotfix_break_glass(project_id, req.reason)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/circuit-breaker/reset")
async def reset_circuit_breaker(project_id: str):
    from app.circuit_breaker import circuit_breaker
    circuit_breaker.manual_reset(project_id)
    p = project_storage.get_project(project_id)
    if p:
        p["circuit_breaker"]["failure_count"] = 0
        p["circuit_breaker"]["is_tripped"] = False
        p["circuit_breaker"]["state"] = "CLOSED"
        project_storage.save_project(p)
        return project_storage.get_project(project_id)
    raise HTTPException(status_code=404, detail="Project not found")


@app.get("/api/projects/{project_id}/activity")
async def get_activity(project_id: str):
    return activity_tracker.get(project_id)


@app.get("/api/projects/{project_id}/stream")
async def stream_project_events(project_id: str, request: Request):
    """Server-Sent Events (SSE) stream for real-time activity, logs, and stage transitions."""
    return StreamingResponse(
        live_stream.event_generator(
            project_id,
            request,
            auth_check=lambda: project_storage.auth_session_is_valid(
                request.cookies.get("aisdo_session", ""),
                auth_epoch=_admin_auth_epoch,
            ),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/api/projects/{project_id}/compliance-pack")
async def get_compliance_pack(project_id: str, format: str = "json"):
    """Xuất bộ hồ sơ kiểm toán và nghiệm thu tuân thủ chuẩn Enterprise (Compliance Pack)."""
    try:
        data = orchestrator.export_compliance_dossier(project_id)
        if format.lower() in ("markdown", "md"):
            return PlainTextResponse(data["markdown"], media_type="text/markdown")
        return data
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/workspace")
async def get_workspace_overview(project_id: str):
    return await run_blocking_operation(real_runner.list_workspace_files, project_id)


@app.get("/api/projects/{project_id}/workspace/file")
async def get_workspace_file(project_id: str, path: str = Query(..., min_length=1, max_length=4096)):
    try:
        return real_runner.read_workspace_file(project_id, path)
    except WorkspaceFileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))


async def _run_project_git_operation(context_project_id: str, operation, **kwargs):
    async with orchestrator._get_lock(context_project_id):
        return await run_blocking_operation(operation, **kwargs)


async def _mutate_project_workspace(
    context_project_id: str, operation, *, affected_path: str = "", whole_workspace: bool = True, **kwargs,
):
    """Commit proof revocation before starting a potentially partial workspace write."""
    from app.templates import STAGE_DOC_REGISTRY
    earliest_stage = 1 if whole_workspace else 4
    if affected_path:
        canonical_path = "/".join(real_runner._workspace_file_components(affected_path))
        for stage_id in (1, 2, 3):
            if canonical_path == f"docs/{STAGE_DOC_REGISTRY[stage_id]['filename']}":
                earliest_stage = min(earliest_stage, stage_id)
                break
    async with orchestrator._get_lock(context_project_id):
        orchestrator.invalidate_workspace_evidence(
            context_project_id,
            reason=f"Workspace sẽ thay đổi: {affected_path or getattr(operation, '__name__', 'workspace operation')}",
            from_stage=earliest_stage,
        )
        return await run_blocking_operation(operation, **kwargs)


@app.put("/api/projects/{project_id}/workspace/file")
async def update_workspace_file(project_id: str, req: WorkspaceFileUpdatePayload):
    try:
        return await _mutate_project_workspace(
            project_id, real_runner.write_workspace_file, affected_path=req.path, whole_workspace=False,
            project_id=project_id,
            rel_path=req.path,
            content=req.content,
            commit_msg=req.commit_msg or ""
        )
    except WorkspaceFileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/projects/{project_id}/workspace/file")
async def delete_workspace_file_endpoint(
    project_id: str,
    path: str = Query(..., min_length=1, max_length=4096),
    commit_msg: Optional[str] = Query(default=None, max_length=512),
):
    try:
        return await _mutate_project_workspace(
            project_id, real_runner.delete_workspace_file, affected_path=path, whole_workspace=False,
            project_id=project_id, rel_path=path, commit_msg=commit_msg or f"delete {path}",
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/workspace/run-test")
async def run_workspace_test(project_id: str, payload: WorkspaceRunTestPayload):
    try:
        return await _mutate_project_workspace(
            project_id, real_runner.run_single_test_file, affected_path=payload.test_path, whole_workspace=False,
            project_id=project_id, test_filename=payload.test_path,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/workspace/git-details")
async def get_workspace_git_details_endpoint(
    project_id: str,
    commit: Optional[str] = Query(default=None, max_length=64),
    path: Optional[str] = Query(default=None, max_length=4096),
):
    try:
        return real_runner.get_workspace_git_details(project_id, commit_hash=commit or "", rel_path=path or "")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/workspace/search")
async def search_workspace_endpoint(project_id: str, q: str = Query(..., min_length=2, max_length=1000)):
    try:
        return real_runner.search_workspace_content(project_id, query=q)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/workspace/discard")
async def discard_workspace_endpoint(project_id: str, payload: WorkspaceDiscardPayload):
    try:
        return await _mutate_project_workspace(
            project_id, real_runner.discard_workspace_changes,
            affected_path=payload.path or "", whole_workspace=not bool(payload.path),
            project_id=project_id, rel_path=payload.path or "",
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/audit/verify")
async def verify_project_audit_chain(project_id: str):
    return project_storage.verify_audit_chain(project_id)


@app.post("/api/projects/{project_id}/sast")
async def run_project_sast(project_id: str):
    return await run_blocking_operation(real_runner.run_sast_and_secret_scan, project_id)


@app.post("/api/projects/{project_id}/stages/{stage_id}/stress-test")
async def run_stage_stress_test(project_id: str, stage_id: int):
    try:
        return await orchestrator.stress_test_stage(project_id, stage_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/stages/{stage_id}/debate")
async def run_stage_multi_agent_debate(project_id: str, stage_id: int):
    """Kích hoạt phiên Tranh biện Kỹ thuật Đa tác nhân (Bob vs Charlie vs Alex) cho giai đoạn."""
    try:
        return await orchestrator.debate_stage(project_id, stage_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/auth/totp/setup")
async def get_totp_setup():
    """Report whether TOTP is configured without exposing its secret or live code."""
    configured = bool(os.getenv("AISDO_TOTP_SECRET", "").strip())
    return {
        "issuer": "AISDO Enterprise",
        "account": "fox@nextech.corp",
        "configured": configured,
        "step_seconds": 30,
        "message": "Set AISDO_TOTP_SECRET on the server to enable TOTP." if not configured else "TOTP is configured."
    }


@app.get("/api/projects/{project_id}/traceability")
async def get_project_traceability(project_id: str):
    try:
        return orchestrator.get_project_traceability(project_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/projects/{project_id}/spec/items")
async def get_project_spec_items(project_id: str, item_type: Optional[str] = None):
    try:
        items = project_storage.get_spec_items(project_id, item_type=item_type)
        return {
            "project_id": project_id,
            "total_items": len(items),
            "items": items
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}/spec/matrix")
async def get_project_spec_matrix(project_id: str):
    try:
        matrix = project_storage.get_spec_traceability_matrix(project_id)
        return matrix
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/spec/sync")
async def sync_project_spec_items(project_id: str):
    try:
        project = project_storage.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        prd_content = project.get("stages", {}).get("2", {}).get("content", "")
        if not prd_content:
            try:
                prd_content = real_runner.read_workspace_file(project_id, "docs/02_PRD_SPECIFICATION.md").get("content", "")
            except FileNotFoundError:
                pass
            except WorkspaceFileTooLargeError as e:
                raise HTTPException(status_code=413, detail=str(e)) from e
        if not prd_content:
            raise HTTPException(status_code=400, detail="No PRD content found for Stage 02")
        from app.spec_registry import extract_spec_items
        items = extract_spec_items(prd_content)
        saved = project_storage.save_spec_items(project_id, items, version=1)
        return {
            "status": "SUCCESS",
            "project_id": project_id,
            "saved_items": saved,
            "breakdown": {t: sum(1 for it in items if it["item_type"] == t) for t in set(it["item_type"] for it in items)}
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}/constitution")
async def get_project_constitution_endpoint(project_id: str):
    try:
        content = project_storage.get_project_constitution(project_id)
        return {"project_id": project_id, "constitution": content}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/projects/{project_id}/constitution")
async def update_project_constitution_endpoint(project_id: str, payload: ConstitutionUpdatePayload):
    try:
        updated = project_storage.update_project_constitution(project_id, payload.constitution)
        real_runner.sync_speckit_to_workspace(updated)
        return {"status": "SUCCESS", "project_id": project_id, "constitution": payload.constitution}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}/clarifications")
async def get_project_clarifications_endpoint(project_id: str):
    try:
        items = project_storage.get_project_clarifications(project_id)
        return {"project_id": project_id, "clarifications": items}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/clarifications/{item_id}/resolve")
async def resolve_project_clarification_endpoint(project_id: str, item_id: str, payload: SpecClarificationResolvePayload):
    try:
        updated = project_storage.resolve_spec_clarification(project_id, item_id, payload.resolution)
        return {"status": "SUCCESS", "project_id": project_id, "item_id": item_id, "resolution": payload.resolution}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/speckit/sync")
async def sync_speckit_workspace_endpoint(project_id: str):
    try:
        project = project_storage.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        res = real_runner.sync_speckit_to_workspace(project)
        return {"status": "SUCCESS", "project_id": project_id, "result": res}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}/documents")
async def get_project_documents(project_id: str):
    try:
        return orchestrator.get_document_register(project_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.put("/api/projects/{project_id}/stages/{stage_id}/content")
async def direct_edit_stage_content(project_id: str, stage_id: int, req: DirectEditStageRequest):
    try:
        return await orchestrator.update_stage_content_directly(
            project_id=project_id,
            stage_id=stage_id,
            new_content=req.content,
            commit_note=req.commit_note or "Chỉnh sửa trực tiếp (Fox)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/change-request")
async def create_change_request(project_id: str, req: ChangeRequestPayload):
    try:
        return await orchestrator.submit_change_request(
            project_id=project_id,
            cr_title=req.title,
            cr_description=req.description,
            target_version=req.target_version or ""
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/tasks")
async def add_or_update_project_task(project_id: str, req: WbsTaskPayload):
    try:
        return orchestrator.add_or_update_wbs_task(project_id, req.model_dump(exclude_unset=True))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/projects/{project_id}/tasks/{task_id}")
async def update_project_task(project_id: str, task_id: str, req: WbsTaskPayload):
    try:
        payload = req.model_dump(exclude_unset=True)
        payload["task_id"] = task_id
        return orchestrator.add_or_update_wbs_task(project_id, payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/projects/{project_id}/tasks/{task_id}")
async def delete_project_task(project_id: str, task_id: str, trash_files: bool = Query(False)):
    try:
        return orchestrator.remove_wbs_task(project_id, task_id, trash_files=trash_files)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/tasks/run-pending")
async def run_pending_project_tasks(project_id: str, sprint_version: str = Query(""), subsystem_id: str = Query("")):
    try:
        return await orchestrator.run_pending_wbs_tasks(project_id, sprint_version=sprint_version, subsystem_id=subsystem_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/tasks/{task_id}/run")
async def run_single_project_task(project_id: str, task_id: str):
    try:
        return await orchestrator.run_single_wbs_task(project_id, task_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/tasks/{task_id}/code")
async def get_single_task_code(project_id: str, task_id: str):
    try:
        return orchestrator.get_task_code(project_id, task_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.put("/api/projects/{project_id}/tasks/{task_id}/code")
async def update_single_task_code(project_id: str, task_id: str, req: TaskCodeUpdatePayload):
    try:
        async with orchestrator._get_lock(project_id):
            return await run_blocking_operation(
                orchestrator.update_task_code,
                project_id=project_id,
                task_id=task_id,
                source_code=req.source_code,
                test_code=req.test_code,
                commit_note=req.commit_note or ""
            )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/export-blueprint")
async def export_project_blueprint(project_id: str):
    try:
        _require_project(project_id)
        md_text = orchestrator.export_solution_blueprint(project_id)
        safe_project_id = re.sub(r"[^A-Za-z0-9_-]", "_", project_id)[:128] or "project"
        headers = {"Content-Disposition": f'attachment; filename="{safe_project_id}_solution_blueprint.md"'}
        return PlainTextResponse(content=md_text, headers=headers, media_type="text/markdown; charset=utf-8")
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/projects/{project_id}/releases/{filename}")
async def download_release_artifact(project_id: str, filename: str):
    _require_project(project_id)
    if not re.fullmatch(
        re.escape(project_id) + r"(?:_[A-Za-z0-9][A-Za-z0-9._+-]{0,63}"
        r"|\.release-[A-Za-z0-9][A-Za-z0-9._+-]{0,63}-[a-f0-9]{32})\.tar\.gz", filename,
    ):
        raise HTTPException(status_code=404, detail="Release artifact not found")
    release_root = os.path.realpath(RELEASES_ROOT)
    if os.path.islink(RELEASES_ROOT) or not os.path.isdir(release_root):
        raise HTTPException(status_code=404, detail="Release artifact not found")
    file_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    directory_fd = None
    file_fd = None
    try:
        if os.open in getattr(os, "supports_dir_fd", set()) and getattr(os, "O_DIRECTORY", 0):
            directory_fd = os.open(
                release_root,
                os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0),
            )
            file_fd = os.open(filename, file_flags, dir_fd=directory_fd)
        else:
            full_path = os.path.join(release_root, filename)
            if os.path.islink(full_path):
                raise FileNotFoundError
            file_fd = os.open(full_path, file_flags)
        artifact_stat = os.fstat(file_fd)
        if (not stat.S_ISREG(artifact_stat.st_mode) or artifact_stat.st_nlink > 1):
            raise FileNotFoundError
    except (OSError, ValueError) as exc:
        if file_fd is not None:
            os.close(file_fd)
        if isinstance(exc, OSError) and exc.errno not in (None, errno.ELOOP, errno.ENOENT, errno.ENOTDIR):
            raise HTTPException(status_code=404, detail="Release artifact not found") from exc
        raise HTTPException(status_code=404, detail="Release artifact not found") from exc
    finally:
        if directory_fd is not None:
            os.close(directory_fd)

    artifact_file = os.fdopen(file_fd, "rb")

    def stream_artifact():
        try:
            while chunk := artifact_file.read(64 * 1024):
                yield chunk
        finally:
            artifact_file.close()

    safe_filename = re.sub(r"[^A-Za-z0-9._+-]", "_", filename)[:255]
    return StreamingResponse(
        stream_artifact(),
        media_type="application/gzip",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_filename}"',
            "Content-Length": str(artifact_stat.st_size),
        },
        background=BackgroundTask(artifact_file.close),
    )
