"""Cognitive Memory Engine for AISDO Enterprise (Hindsight-inspired Architecture).

Implements biomimetic 4-tier memory representation:
- WORLD_FACT: Objective environment & architectural truths
- EXPERIENCE: Concrete historical actions, bug fixes & self-healing traces
- OBSERVATION: Consolidated recurring findings across runs
- MENTAL_MODEL: High-level principles, design patterns & user/team preferences

Provides the 3 cognitive verbs:
- retain(): Ingests, categorizes, and handles belief updates/contradictions
- recall(): Hybrid multi-strategy retrieval (FTS5 BM25 + temporal/confidence ranking)
- reflect(): Synthesizes memory context into actionable prompt advice
"""
import os
import re
import json
import secrets
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional, Tuple

from app.storage import MemoryConsolidationConflict, project_storage


class MemoryType(str, Enum):
    WORLD_FACT = "WORLD_FACT"
    EXPERIENCE = "EXPERIENCE"
    OBSERVATION = "OBSERVATION"
    MENTAL_MODEL = "MENTAL_MODEL"


class CognitiveMemoryEngine:
    """Enterprise Cognitive Memory Engine for Multi-Agent Collaboration."""

    def __init__(self):
        pass

    def retain(
        self,
        bank_id: str = "global",
        memory_type: str = MemoryType.WORLD_FACT,
        agent_role: str = "System",
        title: str = "",
        content: str = "",
        tags: Optional[List[str]] = None,
        project_id: str = "",
        metadata: Optional[Dict[str, Any]] = None,
        confidence: float = 1.0,
        supersedes_id: Optional[str] = None,
        auto_resolve_contradiction: bool = False,
        consolidation_sources: Optional[List[Dict[str, Any]]] = None,
        significance: str = "normal",
        caused_by: Optional[List[str]] = None,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Stores a new memory. Supports belief revision / contradiction resolution."""
        if not isinstance(bank_id, str) or not bank_id or len(bank_id) > 128:
            raise ValueError("bank_id must be a non-empty string of at most 128 characters")
        if not isinstance(title, str) or not title.strip() or len(title) > 512:
            raise ValueError("title must be a non-empty string of at most 512 characters")
        if not isinstance(content, str) or not content.strip() or len(content) > 50000:
            raise ValueError("content must be a non-empty string of at most 50000 characters")
        if isinstance(memory_type, Enum):
            memory_type = memory_type.value
        if not isinstance(memory_type, str) or memory_type not in {item.value for item in MemoryType}:
            raise ValueError("memory_type is not supported")
        if not isinstance(agent_role, str) or len(agent_role) > 128:
            raise ValueError("agent_role must be a string of at most 128 characters")
        if not isinstance(project_id, str) or len(project_id) > 128:
            raise ValueError("project_id must be a string of at most 128 characters")
        tags = tags or []
        if not isinstance(tags, list) or len(tags) > 100 or any(not isinstance(tag, str) or len(tag) > 128 for tag in tags):
            raise ValueError("tags must be a list of at most 100 strings, each at most 128 characters")
        metadata = dict(metadata or {})
        if not isinstance(metadata, dict) or len(json.dumps(metadata, ensure_ascii=False).encode("utf-8")) > 100_000:
            raise ValueError("metadata must be a JSON object no larger than 100 KB")
        from app.memory_ledger import (
            content_fingerprint,
            reinforce,
            significance_intensity,
        )
        fingerprint = content_fingerprint(title, content, str(memory_type.value if isinstance(memory_type, Enum) else memory_type))
        existing = project_storage.list_memories(
            bank_id=bank_id, project_id=project_id, limit=200, only_active=True,
        )
        same = next((item for item in existing if (item.get("metadata") or {}).get("fingerprint") == fingerprint), None)
        if same is not None and consolidation_sources is None and not supersedes_id:
            return same
        repeated = next((item for item in existing if item.get("title") == title.strip() and significance == "warning"), None)
        if repeated is not None and consolidation_sources is None and not supersedes_id:
            return self._lower_intensity(repeated, significance="repeated_warning")
        metadata.setdefault("intensity", significance_intensity(significance))
        metadata.setdefault("tier", "gist" if str(memory_type.value if isinstance(memory_type, Enum) else memory_type) == "MENTAL_MODEL" else "episode")
        metadata["fingerprint"] = fingerprint
        metadata["significance"] = significance
        if caused_by:
            metadata["caused_by"] = [str(item) for item in caused_by if str(item).strip()][:20]
        if evidence:
            metadata["evidence"] = {key: str(evidence.get(key) or "")[:500] for key in ("commit", "test", "trace") if evidence.get(key)}
        now_iso = datetime.now().isoformat()
        mem_id = f"mem_{secrets.token_hex(16)}"

        if supersedes_id is not None and (
            not isinstance(supersedes_id, str) or len(supersedes_id) > 128
        ):
            raise ValueError("supersedes_id must be a memory ID string of at most 128 characters")

        payload = {
            "id": mem_id,
            "bank_id": bank_id,
            "project_id": project_id,
            "agent_role": agent_role,
            "memory_type": memory_type,
            "title": title,
            "content": content,
            "tags": tags,
            "metadata": metadata,
            "confidence": confidence,
            "is_active": True,
            "created_at": now_iso,
            "updated_at": now_iso
        }
        saved = project_storage.upsert_memory(
            payload,
            supersedes_id=supersedes_id,
            resolve_contradictions=auto_resolve_contradiction,
            consolidation_sources=consolidation_sources,
        )
        gists = [item for item in existing if item.get("memory_type") == "MENTAL_MODEL"]
        for gist_id in reinforce(gists, {**saved, "tags": tags, "caused_by": metadata.get("caused_by") or []}):
            gist = next(item for item in gists if item.get("id") == gist_id)
            project_storage.upsert_memory(gist)
        return saved

    def _lower_intensity(self, memory: Dict[str, Any], significance: str = "repeated_warning") -> Dict[str, Any]:
        from app.memory_ledger import significance_intensity
        meta = dict(memory.get("metadata") or {})
        current = float(meta.get("intensity") or significance_intensity("warning"))
        meta["intensity"] = round(min(current, significance_intensity(significance)), 4)
        meta["significance"] = significance
        memory = dict(memory)
        memory["metadata"] = meta
        return project_storage.upsert_memory(memory)

    def recall(
        self,
        bank_id: Optional[str] = None,
        query: str = "",
        memory_type: Optional[str] = None,
        agent_role: Optional[str] = None,
        limit: int = 5,
        only_active: bool = True,
        project_id: Optional[str] = "",
        project_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Recall within the requested project scope; omitted scope means global-only."""
        try:
            limit = max(1, min(int(limit), 100))
        except (TypeError, ValueError, OverflowError):
            limit = 5
        query = query[:2000] if isinstance(query, str) else ""
        return project_storage.search_memories(
            bank_id=bank_id,
            query=query,
            memory_type=memory_type,
            agent_role=agent_role,
            limit=limit,
            only_active=only_active,
            project_id=project_id,
            project_ids=project_ids,
        )

    def reflect(
        self,
        bank_id: str = "global",
        query: str = "",
        agent_role: Optional[str] = None,
        context: str = "",
        limit: int = 3,
        project_id: Optional[str] = "",
        project_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Synthesize memories from the requested scope into actionable prompt guidance.

        Cross-agent learning is allowed within the selected project scope. An omitted
        scope is deliberately limited to globally shareable memories.
        """
        try:
            limit = max(1, min(int(limit), 20))
        except (TypeError, ValueError, OverflowError):
            limit = 3
        query = query[:2000] if isinstance(query, str) else ""
        memories = self.recall(
            bank_id=bank_id,
            query=query,
            agent_role=None,  # Cross-agent reflection across the bank
            limit=limit,
            only_active=True,
            project_id=project_id,
            project_ids=project_ids,
        )

        if not memories:
            return {"memories": [], "text": "", "count": 0}

        lines = [
            "--- COGNITIVE MEMORY & REUSABLE LESSONS (Reflected from Enterprise Memory Bank) ---"
        ]
        for idx, m in enumerate(memories, 1):
            m_type = m.get("memory_type", "WORLD_FACT")
            m_title = m.get("title", "")
            m_content = m.get("content", "").strip()
            lines.append(f"[{idx}. {m_type}] {m_title}:")
            lines.append(f"   {m_content}")

        lines.append("--- ÁP DỤNG: Tuân thủ các nguyên tắc và tránh lặp lại lỗi từ các bài học kinh nghiệm trên. ---")
        reflection_text = "\n".join(lines)
        return {
            "memories": memories,
            "text": reflection_text,
            "count": len(memories)
        }

    def extract_learnings_from_stage9(
        self,
        project_id: str,
        project_name: str,
        idea: str,
        tasks: List[Dict[str, Any]],
        qa_report: Dict[str, Any],
        audit_count: int = 0
    ) -> List[Dict[str, Any]]:
        """Stage 09 (Close & Learn) cognitive extractor:

        Transforms completed project evidence (self-healed tasks, SAST insights, architecture patterns)
        into project-scoped memories. Only explicitly global memories are shared
        across projects.
        """
        retained: List[Dict[str, Any]] = []

        # 1. Extract Self-Healing experiences into 'dev_patterns' bank
        self_healed_tasks = [t for t in tasks if t.get("self_healed") or t.get("evidence", "").find("Self-Healed") != -1]
        for t in self_healed_tasks:
            mod_name = t.get("module_name", "unknown")
            t_id = t.get("task_id", "TSK")
            t_title = t.get("title") or t.get("task_name") or mod_name
            t_stack = t.get("tech_stack", "python")
            ev = t.get("evidence", "")
            if not str(ev).strip():
                continue

            mem = self.retain(
                bank_id="dev_patterns",
                memory_type=MemoryType.EXPERIENCE,
                agent_role="Alex (Senior Dev)",
                title=f"Kinh nghiệm Self-Healing: {mod_name} ({t_stack})",
                content=(
                    f"Trong task `{t_id}` ({t_title}), module `{mod_name}` đã từng gặp lỗi kiểm thử "
                    f"hoặc không khớp đặc tả. Giải pháp tự vá thành công: Tuân thủ chặt chẽ chữ ký kiểu "
                    f"và assertion trong unit test của Charlie mà không dùng thư viện ngoài trái phép.\n"
                    f"Bằng chứng: {ev[:200]}"
                ),
                tags=["self_healing", mod_name, t_stack, "tdd"],
                project_id=project_id,
                metadata={"task_id": t_id, "module": mod_name, "tech_stack": t_stack},
                confidence=0.8,
                significance="incident",
                caused_by=[t_id],
                evidence={"trace": ev[:200], "test": "self-healed unit test"},
            )
            retained.append(mem)

        # Architecture is recorded only when this close cites a real change.
        arch_evidence = qa_report.get("architecture_evidence") if isinstance(qa_report, dict) else None
        if isinstance(arch_evidence, dict) and any(arch_evidence.get(key) for key in ("commit", "test", "trace")):
            arch_mem = self.retain(
                bank_id="architecture",
                memory_type=MemoryType.MENTAL_MODEL,
                agent_role="Bob (Architect)",
                title=f"Mô hình thiết kế kiến trúc chuẩn cho: {project_name}",
                content=(
                    f"Dự án '{project_name}' ({idea}) đổi kiến trúc trong lần đóng này. "
                    f"Bằng chứng commit `{arch_evidence.get('commit') or ''}`, "
                    f"test `{str(arch_evidence.get('test') or '')[:180]}`, "
                    f"trace `{str(arch_evidence.get('trace') or '')[:180]}`."
                ),
                tags=["architecture", "bounded_context", "design_pattern"],
                project_id=project_id,
                metadata={"total_tasks": len(tasks), "verified": True},
                confidence=0.75,
                significance="learning",
                caused_by=[str(arch_evidence.get("caused_by") or "")],
                evidence=arch_evidence,
            )
            retained.append(arch_mem)

        # 3. Extract QA & SAST Security Observations into 'qa_guidelines' bank
        sast_summary = qa_report.get("sast_scan", {}) if isinstance(qa_report, dict) else {}
        clean_sast = sast_summary.get("total_issues", 0) == 0
        qa_mem = self.retain(
            bank_id="qa_guidelines",
            memory_type=MemoryType.OBSERVATION,
            agent_role="Charlie (QA Lead)",
            title=f"Tiêu chuẩn QA & SAST nghiệm thu: {project_name}",
            content=(
                f"Dự án '{project_name}' đã vượt qua kiểm định an ninh mã nguồn AST SAST "
                f"với kết quả: {'0 LỖI BẢO MẬT (Clean)' if clean_sast else 'Có cảnh báo đã kiểm soát'}. "
                f"Quy tắc bất biến: Tuyệt đối không dùng eval/exec/shell=True, mã hóa HMAC-SHA256 "
                f"cho toàn bộ chuỗi sự kiện kiểm toán ({audit_count} bản ghi đã xác thực)."
            ),
            tags=["sast", "security", "qa", "zero_trust"],
            project_id=project_id,
            metadata={"clean_sast": clean_sast, "audit_count": audit_count},
            confidence=0.7,
            significance="learning" if clean_sast else "warning",
            caused_by=[project_id],
            evidence={"trace": f"sast total_issues={sast_summary.get('total_issues', 0)}", "test": "SAST"},
        )
        retained.append(qa_mem)

        return retained

    def consolidate_memories(
        self,
        bank_id: Optional[str] = None,
        min_group_size: int = 2
    ) -> Dict[str, Any]:
        """Consolidates recurring experiences/observations into unified Mental Models (Sleep/Consolidation routine)."""
        if isinstance(min_group_size, bool) or not isinstance(min_group_size, int) or not 2 <= min_group_size <= 200:
            raise ValueError("min_group_size must be an integer between 2 and 200")
        active_memories = project_storage.list_memories(bank_id=bank_id, limit=200, only_active=True)
        # Filter for candidates: EXPERIENCE or OBSERVATION that have not been consolidated
        candidates = [
            m for m in active_memories
            if m.get("memory_type") in (MemoryType.EXPERIENCE, MemoryType.OBSERVATION)
            and not m.get("consolidated_into")
        ]

        # Never merge project-scoped memories into a global memory or across
        # project boundaries. MCP and other external consumers can read the
        # global bank, so dropping project_id here would disclose private data.
        tag_groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
        for c in candidates:
            tags = c.get("tags") or []
            # Find primary meaningful tag (skip generic ones)
            meaningful_tags = [t for t in tags if t not in ("manual_input", "self_healing", "tdd")]
            key_tag = meaningful_tags[0] if meaningful_tags else (tags[0] if tags else "general")
            scope = c.get("project_id") or ""
            tag_groups.setdefault((scope, c.get("bank_id") or "global", key_tag), []).append(c)

        created_models: List[Dict[str, Any]] = []
        unified_count = 0
        skipped_groups = 0

        for (scope, target_bank, tag), items in tag_groups.items():
            if len(items) >= min_group_size:
                model_title = f"Consolidated Mental Model: Chuẩn hóa thực hành `{tag}` ({len(items)} ca thực nghiệm)"

                synthesis_lines = [
                    f"Tổng hợp từ {len(items)} ca thực nghiệm và phát hiện liên quan đến `{tag}`:",
                ]
                for idx, it in enumerate(items, 1):
                    synthesis_lines.append(f"{idx}. [{it.get('memory_type')}] {it.get('title')}: {it.get('content')[:140]}...")
                synthesis_lines.append(f"Nguyên tắc bất biến: Áp dụng phương án giải quyết chuẩn và phòng ngừa các lỗi lặp lại đối với phân hệ/module `{tag}`.")

                try:
                    new_model = self.retain(
                        bank_id=target_bank,
                        memory_type=MemoryType.MENTAL_MODEL,
                        agent_role="Cognitive Memory Consolidator",
                        title=model_title,
                        content="\n".join(synthesis_lines),
                        tags=[tag, "consolidated", "mental_model"],
                        confidence=0.98,
                        project_id=scope,
                        consolidation_sources=items,
                    )
                except MemoryConsolidationConflict:
                    skipped_groups += 1
                    continue
                unified_count += len(items)

                created_models.append(new_model)

        return {
            "status": "success",
            "consolidated_models_created": len(created_models),
            "memories_unified": unified_count,
            "groups_skipped": skipped_groups,
            "models": created_models
        }

    def integrate_rl_reward(
        self,
        project_id: str,
        task: Dict[str, Any],
        reward_breakdown: Dict[str, Any],
        source_code: str = "",
        test_code: str = ""
    ) -> Optional[Dict[str, Any]]:
        """Evaluates RL Reward Breakdown and retains Gold Standards or Anti-Patterns accordingly."""
        total_reward = float(reward_breakdown.get("total_reward", 0.0))
        verdict = str(reward_breakdown.get("verdict", "SUBOPTIMAL")).upper()
        penalties = reward_breakdown.get("penalties") or []
        mod_name = task.get("module_name", "module")
        t_id = task.get("task_id", "TSK")
        t_title = task.get("title", "")
        t_stack = task.get("tech_stack", "python")

        # 1. OPTIMAL (Score >= 0.85) -> Retain as Gold Standard Experience
        if verdict == "OPTIMAL" and total_reward >= 0.85:
            return self.retain(
                bank_id="dev_patterns",
                memory_type=MemoryType.EXPERIENCE,
                agent_role="RL Reward Sentinel",
                title=f"Gold Standard Solution: {t_id} ({mod_name})",
                content=(
                    f"Task `{t_id}`: {t_title}\n"
                    f"Tech Stack: {t_stack} • Điểm thưởng RL: {total_reward:.2f} (OPTIMAL)\n"
                    f"Giải pháp đạt chuẩn: Unit test pass 100%, 0 vi phạm bảo mật SAST, "
                    f"0 coupling liên phân hệ, đáp ứng hoàn toàn Interface Contracts."
                ),
                tags=["gold_standard", "rl_optimal", mod_name, t_stack],
                project_id=project_id,
                metadata={"reward": total_reward, "task_id": t_id, "verdict": verdict},
                confidence=1.0
            )

        # 2. REJECTED or Heavy Penalties -> Retain as Anti-Pattern in qa_guidelines
        if verdict == "REJECTED" or (penalties and total_reward < 0.0):
            penalty_str = "; ".join(penalties)
            return self.retain(
                bank_id="qa_guidelines",
                memory_type=MemoryType.OBSERVATION,
                agent_role="RL Reward Sentinel",
                title=f"Anti-Pattern Cần Tránh: {t_id} ({mod_name})",
                content=(
                    f"Cảnh báo vi phạm trong task `{t_id}` ({t_title}) [Tech Stack: {t_stack}]:\n"
                    f"Các lỗi bị phạt nghiêm trọng: {penalty_str}\n"
                    f"Hệ quả: Điểm thưởng RL âm ({total_reward:.2f}). "
                    f"Quy tắc: Tuyệt đối không sinh mã vi phạm các tiêu chí trên."
                ),
                tags=["anti_pattern", "rl_rejected", "sast_penalty", mod_name, t_stack],
                project_id=project_id,
                metadata={"reward": total_reward, "penalties": penalties, "verdict": verdict},
                confidence=0.95
            )

        return None

    def list_banks(self, project_id: Optional[str] = "") -> List[Dict[str, Any]]:
        return project_storage.list_memory_banks(project_id=project_id)

    def seed_baseline_memories_if_empty(self) -> int:
        """Seeds standard enterprise cognitive memories if database has no memories."""
        existing = project_storage.list_memories(limit=1, only_active=False)
        if existing:
            return 0

        seeds = [
            {
                "bank_id": "global",
                "memory_type": MemoryType.WORLD_FACT,
                "agent_role": "Security Officer",
                "title": "Quy chuẩn Mã nguồn Độc lập & Zero-Trust Sandbox",
                "content": "Các module trong workspace phải tự chứa (self-contained), tuyệt đối không dùng eval/exec/shell=True, và luôn tương thích Python 3.10+.",
                "tags": ["sandbox", "security", "zero_trust"]
            },
            {
                "bank_id": "architecture",
                "memory_type": MemoryType.MENTAL_MODEL,
                "agent_role": "Bob (Architect)",
                "title": "Kiến trúc Phân rã Bounded Contexts & API Contracts DTO",
                "content": "Các phân hệ (subsystems) không được import chéo mã nguồn nội bộ trực tiếp. Mọi giao tiếp liên phân hệ phải thông qua JSON DTO hoặc REST/OpenAPI Contracts.",
                "tags": ["architecture", "subsystems", "dto", "contracts"]
            },
            {
                "bank_id": "dev_patterns",
                "memory_type": MemoryType.EXPERIENCE,
                "agent_role": "Alex (Senior Dev)",
                "title": "Kinh nghiệm vá lỗi import namespace & TDD Two-Agent",
                "content": "Khi tạo module mới trong src/, luôn đảm bảo có __init__.py ở các thư mục con và class/function khớp chính xác với assertions trong test của Charlie.",
                "tags": ["tdd", "namespace", "self_healing"]
            },
            {
                "bank_id": "qa_guidelines",
                "memory_type": MemoryType.OBSERVATION,
                "agent_role": "Charlie (QA Lead)",
                "title": "Mẫu kiểm thử toàn diện: Happy Path + Validation + Tampering Integrity",
                "content": "Bộ test của Charlie phải luôn kiểm tra 4 khía cạnh: (1) Happy path nghiệp vụ; (2) Boundary / invalid input raise ngoại lệ; (3) Tampering checksum verification; (4) Summary metrics.",
                "tags": ["qa", "unittest", "ecc_integrity"]
            }
        ]

        count = 0
        for s in seeds:
            self.retain(**s)
            count += 1
        return count

    def tick(self, project_id: str) -> Dict[str, Any]:
        """Decay one project's memory rows. Writes a row only when intensity or activity changes."""
        from app.memory_ledger import apply_decay, memory_index
        rows = project_storage.list_memories(project_id=project_id, limit=1000, only_active=True)
        items = []
        for row in rows:
            meta = row.get("metadata") or {}
            items.append({
                "id": row["id"],
                "title": row.get("title"),
                "gist": row.get("title"),
                "memory_type": row.get("memory_type"),
                "tier": meta.get("tier"),
                "intensity": meta.get("intensity"),
                "active": True,
                "tags": row.get("tags") or [],
                "caused_by": meta.get("caused_by") or [],
                "metadata": meta,
            })
        decayed = apply_decay(items)
        written = 0
        for item in decayed:
            if str(item["id"]).startswith("gist_"):
                self.retain(
                    bank_id="global",
                    memory_type=MemoryType.MENTAL_MODEL,
                    agent_role="Memory Ledger",
                    title=str(item.get("gist") or item["id"])[:180],
                    content=str(item.get("gist") or item["id"]),
                    project_id=project_id,
                    tags=["gist", "promoted"],
                    metadata={"intensity": item["intensity"], "tier": "gist"},
                    significance="learning",
                    caused_by=item.get("caused_by") or [],
                )
                written += 1
                continue
            if self._set_decay_state(item):
                written += 1
        return {"written": written, "index": memory_index(decayed)}

    def _set_decay_state(self, item: Dict[str, Any]) -> bool:
        current = project_storage.get_memory(item["id"])
        if not current:
            return False
        meta = dict(current.get("metadata") or {})
        same = (
            float(meta.get("intensity", -1)) == float(item["intensity"])
            and bool(current.get("is_active")) == bool(item["active"])
            and (current.get("consolidated_into") or "") == (item.get("consolidated_into") or "")
        )
        if same and item.get("kind") != "fact":
            return False
        meta["intensity"] = item["intensity"]
        meta["tier"] = item["tier"]
        current["metadata"] = meta
        current["is_active"] = bool(item["active"])
        current["consolidated_into"] = item.get("consolidated_into") or ""
        if not item["active"] and not current.get("invalidation_reason"):
            current["invalidation_reason"] = "Faded below intensity floor"
        project_storage.upsert_memory(current)
        return True

    def correct(
        self,
        project_id: str,
        target_ref: str,
        statement: str,
        evidence: Optional[Dict[str, Any]] = None,
        bank_id: str = "global",
    ) -> Dict[str, Any]:
        """Record a measurement that refutes a decision or fact, and point at what it replaces."""
        linked = ""
        for row in project_storage.list_memories(project_id=project_id, limit=200, only_active=True):
            if (row.get("metadata") or {}).get("ref") == target_ref:
                linked = row["id"]
                break
        return self.retain(
            bank_id=bank_id,
            memory_type=MemoryType.EXPERIENCE,
            agent_role="Evidence Correction",
            title=f"Đính chính {target_ref}",
            content=statement,
            project_id=project_id,
            tags=["correction", target_ref],
            metadata={"supersedes_ref": target_ref, "ref": target_ref},
            significance="overturned",
            caused_by=[target_ref],
            supersedes_id=linked or None,
            evidence=evidence or {},
        )

    def diffuse_company_gists(self, source: Dict[str, Any], catalog: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Copy gist lines to opted-in sibling projects. Private projects neither send nor receive."""
        from app.company_followups import diffuse_gists, related_hops, share_view
        from app.memory_ledger import memory_config
        src = share_view(source)
        if src["private"] or not src["allow"]:
            return {"diffused": 0, "reason": "Dự án riêng tư hoặc chưa bật khuếch tán gist."}
        hops = related_hops(src, [share_view(item) for item in catalog])
        gists = []
        for row in project_storage.list_memories(project_id=src["id"], memory_type="MENTAL_MODEL", limit=100, only_active=True):
            gists.append({
                "id": row["id"],
                "gist": row.get("title") or "",
                "intensity": (row.get("metadata") or {}).get("intensity", 0.55),
            })
        for row in (source.get("project_context") or {}).get("gists") or []:
            gists.append(row)
        delivered = diffuse_gists(gists, hops, floor=float(memory_config()["floor"]))
        for item in delivered:
            self.retain(
                bank_id="company_gists",
                memory_type=MemoryType.MENTAL_MODEL,
                agent_role="Company Gist Diffusion",
                title=item["gist"],
                content=item["gist"],
                project_id=item["target_project_id"],
                tags=["diffused_gist", src["company_id"]],
                metadata={"intensity": item["intensity"], "tier": "gist", "origin_project_id": src["id"], "hop": item["hop"]},
                significance="learning",
                caused_by=item["caused_by"],
            )
        return {"diffused": len(delivered), "reason": ""}

    def invalidate(self, memory_id: str, reason: str = "") -> bool:
        return project_storage.invalidate_memory(memory_id, reason=reason)

    def delete(self, memory_id: str) -> bool:
        return project_storage.delete_memory(memory_id)


cognitive_memory = CognitiveMemoryEngine()
