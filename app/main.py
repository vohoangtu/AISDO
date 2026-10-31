import os
from datetime import datetime
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse, Response
from pydantic import BaseModel
from typing import Dict, Any, Optional, List

from app.storage import project_storage
from app.orchestrator import orchestrator, activity_tracker
from app.live_stream import live_stream
from app.real_runner import real_runner, RELEASES_ROOT
from app.templates import STAGE_SECTIONS

app = FastAPI(title="AISDO Enterprise Platform — Company Production Edition", version="3.0.0")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
async def on_startup():
    from app.memory_engine import cognitive_memory
    cognitive_memory.seed_baseline_memories_if_empty()


class CreateProjectRequest(BaseModel):
    name: str
    idea: str
    project_type: str = "enterprise"
    privacy_mode: bool = True
    existing_repo_path: Optional[str] = ""
    in_place_repo: bool = False
    tech_stack: str = "php-laravel13"
    scale_tier: str = "1k"
    test_command: Optional[str] = ""
    strict_production_mode: bool = False


class GateDecisionRequest(BaseModel):
    decision: str = "APPROVED"  # APPROVED, CHANGES_REQUESTED, REJECTED
    comment: Optional[str] = None
    signature_ref: Optional[str] = None
    actor_name: Optional[str] = "Fox"
    actor_role: Optional[str] = "CTO"
    gate_pin: Optional[str] = "2026"
    totp_code: Optional[str] = None


class ProjectSettingsPayload(BaseModel):
    tech_stack: Optional[str] = None
    scale_tier: Optional[str] = None
    test_command: Optional[str] = None
    strict_production_mode: Optional[bool] = None
    privacy_mode: Optional[bool] = None
    actor: Optional[str] = "Fox (CTO)"


class GitBranchPayload(BaseModel):
    branch_name: str
    create_new: bool = False
    actor: Optional[str] = "Fox (CTO)"


class GitRemotePayload(BaseModel):
    remote_url: Optional[str] = ""
    action: str = "status"  # status, push, pull
    branch: Optional[str] = ""
    actor: Optional[str] = "Fox (CTO)"


class BreakGlassRequest(BaseModel):
    reason: str


class ReviseStageRequest(BaseModel):
    feedback: str


class DirectEditStageRequest(BaseModel):
    content: str
    commit_note: Optional[str] = "Chỉnh sửa trực tiếp (Fox)"


class ChangeRequestPayload(BaseModel):
    title: str
    description: str
    target_version: Optional[str] = ""


class WbsTaskPayload(BaseModel):
    task_id: Optional[str] = ""
    title: str
    module_name: Optional[str] = ""
    action_type: Optional[str] = "CREATE"  # CREATE, MODIFY, BUGFIX, REFACTOR
    depends_on: Optional[str] = ""
    assignee: Optional[str] = "Alex (Dev)"
    priority: Optional[str] = "P0"
    points: Optional[int] = 5
    sprint_version: Optional[str] = ""
    status: Optional[str] = ""
    description: Optional[str] = ""
    acceptance_criteria: Optional[str] = ""
    subsystem_id: Optional[str] = "core"
    epic_id: Optional[str] = ""


class TaskCodeUpdatePayload(BaseModel):
    source_code: str
    test_code: str
    commit_note: Optional[str] = ""


class EngineConfigPayload(BaseModel):
    active_engine: Optional[str] = None
    antigravity_model: Optional[str] = None
    antigravity_bin: Optional[str] = None
    openai_base_url: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    claude_bin: Optional[str] = None
    codex_bin: Optional[str] = None
    codex_model: Optional[str] = None
    orca_bin: Optional[str] = None


class EngineTestPayload(BaseModel):
    engine_kind: Optional[str] = None


class RetainMemoryPayload(BaseModel):
    bank_id: Optional[str] = "global"
    memory_type: Optional[str] = "WORLD_FACT"
    agent_role: Optional[str] = "User"
    title: str
    content: str
    tags: Optional[List[str]] = []
    project_id: Optional[str] = ""
    metadata: Optional[Dict[str, Any]] = {}
    confidence: Optional[float] = 1.0
    supersedes_id: Optional[str] = None
    auto_resolve_contradiction: Optional[bool] = False


class ReflectMemoryPayload(BaseModel):
    bank_id: Optional[str] = "global"
    query: str
    agent_role: Optional[str] = None
    limit: Optional[int] = 3


@app.get("/")
async def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
async def health():
    from app.engines.router import engine_router
    status = engine_router.get_status()
    return {
        "status": "ok",
        "app": "AISDO Enterprise",
        "version": "3.1.0",
        "sdlc_stages": 9,
        "storage_engine": "SQLite WAL + SHA-256 Hash Chain",
        "active_engine": status.get("active_engine"),
        "available_engines": [k for k, v in status.get("engines", {}).items() if v.get("available")]
    }


@app.get("/api/settings/engine")
async def get_engine_settings():
    from app.engines.router import engine_router
    return engine_router.get_status()


@app.post("/api/settings/engine")
async def update_engine_settings(payload: EngineConfigPayload):
    from app.engines.router import engine_router
    new_cfg = {}
    if payload.active_engine:
        new_cfg["active_engine"] = payload.active_engine
    
    if payload.antigravity_model is not None or payload.antigravity_bin is not None:
        agy = engine_router.config.get("antigravity", {}).copy()
        if payload.antigravity_model is not None:
            agy["model"] = payload.antigravity_model
        if payload.antigravity_bin is not None:
            agy["binary_path"] = payload.antigravity_bin
        new_cfg["antigravity"] = agy

    if payload.openai_base_url is not None or payload.openai_api_key is not None or payload.openai_model is not None:
        oai = engine_router.config.get("openai_compat", {}).copy()
        if payload.openai_base_url is not None:
            oai["base_url"] = payload.openai_base_url
        if payload.openai_api_key is not None:
            oai["api_key"] = payload.openai_api_key
        if payload.openai_model is not None:
            oai["model"] = payload.openai_model
        new_cfg["openai_compat"] = oai

    if payload.claude_bin is not None:
        cl = engine_router.config.get("claude_code", {}).copy()
        cl["binary_path"] = payload.claude_bin
        new_cfg["claude_code"] = cl

    if payload.codex_bin is not None or payload.codex_model is not None:
        cdx = engine_router.config.get("codex", {}).copy()
        if payload.codex_bin is not None:
            cdx["binary_path"] = payload.codex_bin
        if payload.codex_model is not None:
            cdx["model"] = payload.codex_model
        new_cfg["codex"] = cdx

    if payload.orca_bin is not None:
        orc = engine_router.config.get("orca", {}).copy()
        orc["binary_path"] = payload.orca_bin
        new_cfg["orca"] = orc

    engine_router.save_config(new_cfg)
    return {"status": "ok", "settings": engine_router.get_status()}


@app.post("/api/settings/engine/test")
async def test_engine_settings(payload: Optional[EngineTestPayload] = None):
    from app.engines.router import engine_router
    kind = payload.engine_kind if payload else None
    return await engine_router.test_connection(kind)


@app.get("/api/projects")
async def get_projects():
    return project_storage.list_projects()


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    p = project_storage.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    orchestrator._ensure_workspace_binding(p)
    return p


@app.post("/api/projects")
async def create_project(req: CreateProjectRequest):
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
        strict_production_mode=req.strict_production_mode
    )


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    res = orchestrator.delete_project(project_id)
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
    return cognitive_memory.list_banks()


@app.get("/api/memory/search")
async def search_memory(
    bank_id: Optional[str] = None,
    query: str = "",
    memory_type: Optional[str] = None,
    agent_role: Optional[str] = None,
    limit: int = 10,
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
        only_active=only_active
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
        confidence=payload.confidence or 1.0,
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
        limit=payload.limit or 3
    )


@app.post("/api/memory/consolidate")
async def consolidate_memory(payload: Dict[str, Any] = None):
    """Triggers memory consolidation routine (Sleep/Dreaming cycle to synthesize Mental Models)."""
    from app.memory_engine import cognitive_memory
    p = payload or {}
    bank_id = p.get("bank_id")
    min_size = int(p.get("min_group_size") or 2)
    return cognitive_memory.consolidate_memories(bank_id=bank_id, min_group_size=min_size)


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
    return {
        "tmux_available": tmux_harness.is_available(),
        "seats": tmux_harness.get_seats_status(project_id=project_id),
        "active_sessions": tmux_harness.list_active_sessions()
    }


@app.post("/api/tmux/seats/start")
async def start_tmux_seat(payload: Dict[str, Any]):
    """Starts or ensures a persistent tmux seat for an agent."""
    from app.tmux_runner import tmux_harness
    seat_id = payload.get("seat_id", "alex_dev")
    project_id = payload.get("project_id", "")
    cwd = payload.get("cwd") or (real_runner.get_workspace_path(project_id) if project_id else None)
    s_name = tmux_harness.build_session_name(seat_id, project_id)
    success = tmux_harness.ensure_session(s_name, cwd=cwd)
    return {
        "success": success,
        "session_name": s_name,
        "attach_command": f"tmux attach -t {s_name}"
    }


@app.get("/api/tmux/seats/{session_name}/output")
async def get_tmux_seat_output(session_name: str, lines: int = 100):
    """Captures the live terminal buffer of an active agent seat."""
    from app.tmux_runner import tmux_harness
    output = tmux_harness.capture_pane(session_name, lines=lines)
    return {
        "session_name": session_name,
        "output": output,
        "timestamp": datetime.now().isoformat()
    }


@app.post("/api/tmux/seats/{session_name}/send")
async def send_tmux_seat_input(session_name: str, payload: Dict[str, Any]):
    """Sends keystrokes or a prompt into an active agent seat."""
    from app.tmux_runner import tmux_harness
    cmd = payload.get("command", "")
    success = tmux_harness.send_keys(session_name, cmd, enter=True)
    return {"session_name": session_name, "sent": success}


@app.delete("/api/tmux/seats/{session_name}")
async def kill_tmux_seat(session_name: str):
    from app.tmux_runner import tmux_harness
    success = tmux_harness.kill_session(session_name)
    return {"session_name": session_name, "killed": success}


@app.post("/api/tmux/snapshot")
async def snapshot_tmux_seats():
    """Captures a snapshot of all active tmux sessions and buffers."""
    from app.tmux_runner import tmux_harness
    return tmux_harness.snapshot_seats()


@app.get("/api/openrig/spec")
async def get_openrig_spec(project_id: Optional[str] = None):
    """Generates a declarative RigSpec (rig.yaml) for OpenRig multi-agent harness."""
    from app.tmux_runner import tmux_harness
    pid = project_id or "aisdo_enterprise"
    p = project_storage.get_project(pid) if pid else None
    p_name = p.get("name", pid) if p else pid
    ws = real_runner.get_workspace_path(pid) if pid else ""
    yaml_text = tmux_harness.generate_openrig_spec(pid, p_name, ws)
    return Response(content=yaml_text, media_type="text/yaml")


@app.get("/api/projects/{project_id}/stages/{stage_id}/diff")
async def get_stage_diff(project_id: str, stage_id: int, from_ver: str = "", to_ver: str = ""):
    try:
        return orchestrator.get_stage_version_diff(project_id, stage_id, from_ver, to_ver)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/stages/{stage_id}/run")
async def run_stage(project_id: str, stage_id: int):
    try:
        return await orchestrator.run_stage(project_id, stage_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/generate-baseline")
async def generate_baseline_docs(project_id: str):
    try:
        return await orchestrator.generate_baseline_docs(project_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/phases/{stage_id}/revise")
@app.post("/api/projects/{project_id}/stages/{stage_id}/revise")
async def revise_stage(project_id: str, stage_id: int, req: ReviseStageRequest):
    try:
        return await orchestrator.revise_stage_with_feedback(project_id, stage_id, req.feedback)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/phases/{stage_id}/sections/{section_key}/regenerate")
@app.post("/api/projects/{project_id}/stages/{stage_id}/sections/{section_key}/regenerate")
async def regenerate_section(project_id: str, stage_id: int, section_key: str, req: ReviseStageRequest):
    try:
        return await orchestrator.regenerate_single_section(project_id, stage_id, section_key, req.feedback)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/stages/sections")
async def get_all_stage_sections():
    return STAGE_SECTIONS


@app.get("/api/projects/{project_id}/prototype")
async def get_project_prototype(project_id: str):
    from app.ui_prototyper import ui_prototyper
    proto_path = ui_prototyper.get_prototype_file_path(project_id)
    if os.path.exists(proto_path):
        with open(proto_path, "r", encoding="utf-8") as f:
            html_content = f.read()
    else:
        project = project_storage.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        html_content = await ui_prototyper.generate_prototype(project)
    return Response(content=html_content, media_type="text/html; charset=utf-8")


@app.post("/api/projects/{project_id}/prototype/generate")
async def generate_project_prototype(project_id: str, request: Request = None):
    from app.ui_prototyper import ui_prototyper
    project = project_storage.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    custom_feedback = ""
    if request:
        try:
            body = await request.json()
            custom_feedback = body.get("custom_feedback", "")
        except Exception:
            pass

    html_content = await ui_prototyper.generate_prototype(project, custom_feedback=custom_feedback)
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
    res = ui_prototyper.scaffold_react_project(project)
    return res


@app.post("/api/projects/{project_id}/stages/advance")
async def advance_stage(project_id: str):
    try:
        return await orchestrator.advance_stage(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/gates/{gate_key}/decision")
async def decide_gate(project_id: str, gate_key: str, req: GateDecisionRequest):
    try:
        return await orchestrator.approve_gate(
            project_id=project_id,
            gate_key=gate_key,
            decision=req.decision,
            comment=req.comment or "",
            signature_ref=req.signature_ref or "",
            actor_name=req.actor_name or "Fox",
            actor_role=req.actor_role or "CTO",
            gate_pin=req.gate_pin or "2026",
            totp_code=req.totp_code or ""
        )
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
        return orchestrator.switch_or_create_git_branch(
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
        return orchestrator.sync_project_git_remote(
            project_id=project_id,
            remote_url=req.remote_url or "",
            action=req.action,
            branch=req.branch or "",
            actor=req.actor or "Fox (CTO)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class MultiRepoSyncPayload(BaseModel):
    remote_urls: Optional[Dict[str, str]] = None  # subsystem_id -> remote URL
    action: str = "status"  # status, push, pull
    actor: Optional[str] = "Fox (CTO)"


class SubsystemRepoPayload(BaseModel):
    repo_url: str


@app.post("/api/projects/{project_id}/subsystems/{subsystem_id}/repo")
async def update_subsystem_repo(project_id: str, subsystem_id: str, req: SubsystemRepoPayload):
    try:
        project_storage.set_subsystem_repo_url(project_id, subsystem_id, req.repo_url)
        return {"status": "SUCCESS", "subsystem_id": subsystem_id, "repo_url": req.repo_url}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/repos/split")
async def split_project_repos(project_id: str):
    try:
        return orchestrator.split_project_into_repos(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/repos/sync")
async def sync_project_repos(project_id: str, req: MultiRepoSyncPayload):
    try:
        return orchestrator.sync_project_multirepo(
            project_id, remote_urls=req.remote_urls, action=req.action, actor=req.actor or "Fox (CTO)"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/repos/monorepo-tooling")
async def setup_monorepo_tooling_api(project_id: str):
    try:
        return orchestrator.setup_monorepo_tooling(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class ContractAuditPayload(BaseModel):
    proposed_contracts: Optional[List[Dict[str, Any]]] = None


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
async def get_rl_trajectories(project_id: str, limit: int = 50):
    try:
        return orchestrator.get_rl_trajectories(project_id, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl/export")
async def export_rl_dataset(project_id: str):
    try:
        return orchestrator.export_rl_training_dataset(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/projects/{project_id}/rl-trainer/status")
async def get_rl_trainer_status(project_id: str):
    try:
        from app.rl_trainer import rl_trainer_engine
        return rl_trainer_engine.get_trainer_status(project_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl-trainer/trigger")
async def trigger_rl_trainer(project_id: str, payload: Optional[Dict[str, Any]] = None):
    try:
        from app.rl_trainer import rl_trainer_engine
        p = payload or {}
        return await rl_trainer_engine.trigger_training_job(
            project_id=project_id,
            total_epochs=int(p.get("epochs", 3)),
            learning_rate=float(p.get("learning_rate", 5e-5)),
            target_adapter_name=p.get("adapter_name")
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/projects/{project_id}/rl-trainer/activate-adapter")
async def activate_rl_adapter(project_id: str, payload: Dict[str, Any]):
    try:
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
        live_stream.event_generator(project_id, request),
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
    return real_runner.list_workspace_files(project_id)


@app.get("/api/projects/{project_id}/workspace/file")
async def get_workspace_file(project_id: str, path: str = Query(...)):
    try:
        return real_runner.read_workspace_file(project_id, path)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))


@app.get("/api/projects/{project_id}/audit/verify")
async def verify_project_audit_chain(project_id: str):
    return project_storage.verify_audit_chain(project_id)


@app.get("/api/projects/{project_id}/sast")
async def run_project_sast(project_id: str):
    return real_runner.run_sast_and_secret_scan(project_id)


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
    """Lấy thông tin cấu hình 2FA TOTP cho Human Approver (Fox CTO)."""
    from app.totp import get_totp_token
    totp_secret = os.getenv("AISDO_TOTP_SECRET", "JBSWY3DPEHPK3PXP")
    current_code = get_totp_token(totp_secret)
    return {
        "issuer": "AISDO Enterprise",
        "account": "fox@nextech.corp",
        "secret": totp_secret,
        "current_code": current_code,
        "step_seconds": 30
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
            from app.runner import real_runner
            prd_path = os.path.join(real_runner.get_workspace_path(project_id), "docs", "02_PRD_SPECIFICATION.md")
            if os.path.exists(prd_path):
                with open(prd_path, "r", encoding="utf-8") as f:
                    prd_content = f.read()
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
        return orchestrator.add_or_update_wbs_task(project_id, req.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/projects/{project_id}/tasks/{task_id}")
async def update_project_task(project_id: str, task_id: str, req: WbsTaskPayload):
    try:
        payload = req.model_dump()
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
        return orchestrator.update_task_code(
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
        md_text = orchestrator.export_solution_blueprint(project_id)
        headers = {"Content-Disposition": f'attachment; filename="{project_id}_solution_blueprint.md"'}
        return PlainTextResponse(content=md_text, headers=headers, media_type="text/markdown; charset=utf-8")
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/projects/{project_id}/releases/{filename}")
async def download_release_artifact(project_id: str, filename: str):
    safe_name = os.path.basename(filename)
    full_path = os.path.join(RELEASES_ROOT, safe_name)
    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Release artifact not found")
    return FileResponse(full_path, filename=safe_name, media_type="application/gzip")
