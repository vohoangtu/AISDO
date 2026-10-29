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
import hashlib
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional, Tuple

from app.storage import project_storage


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
        auto_resolve_contradiction: bool = False
    ) -> Dict[str, Any]:
        """Stores a new memory. Supports belief revision / contradiction resolution."""
        tags = tags or []
        metadata = metadata or {}
        now_iso = datetime.now().isoformat()
        mem_hash = hashlib.sha256(f"{bank_id}:{title}:{now_iso}".encode("utf-8")).hexdigest()[:12]
        mem_id = f"mem_{mem_hash}"

        # 1. Explicit invalidation / superseding
        if supersedes_id:
            project_storage.invalidate_memory(
                supersedes_id,
                reason=f"Superseded by memory '{title}' ({mem_id})"
            )

        # 2. Automatic belief contradiction resolution
        if auto_resolve_contradiction and title:
            # Find existing active memories with the same title or exact topic in this bank
            existing = project_storage.search_memories(
                bank_id=bank_id,
                query=title,
                memory_type=memory_type,
                limit=3,
                only_active=True
            )
            for ex in existing:
                if ex["title"].strip().lower() == title.strip().lower() and ex["id"] != mem_id:
                    project_storage.invalidate_memory(
                        ex["id"],
                        reason=f"Auto-resolved contradiction: updated belief registered in {mem_id}"
                    )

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
        return project_storage.upsert_memory(payload)

    def recall(
        self,
        bank_id: Optional[str] = None,
        query: str = "",
        memory_type: Optional[str] = None,
        agent_role: Optional[str] = None,
        limit: int = 5,
        only_active: bool = True
    ) -> List[Dict[str, Any]]:
        """Recalls relevant memories using hybrid FTS5 and confidence ranking."""
        return project_storage.search_memories(
            bank_id=bank_id,
            query=query,
            memory_type=memory_type,
            agent_role=agent_role,
            limit=limit,
            only_active=only_active
        )

    def reflect(
        self,
        bank_id: str = "global",
        query: str = "",
        agent_role: Optional[str] = None,
        context: str = "",
        limit: int = 3
    ) -> Dict[str, Any]:
        """Synthesizes recalled memories into an actionable prompt guidance block.
        Allows cross-agent learning (e.g. Alex benefits from Bob's architecture and Charlie's QA rules).
        """
        memories = self.recall(
            bank_id=bank_id,
            query=query,
            agent_role=None,  # Cross-agent reflection across the bank
            limit=limit,
            only_active=True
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
        into persistent cross-project memories.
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
                confidence=0.95
            )
            retained.append(mem)

        # 2. Extract Architecture & Subsystem patterns into 'architecture' bank
        arch_mem = self.retain(
            bank_id="architecture",
            memory_type=MemoryType.MENTAL_MODEL,
            agent_role="Bob (Architect)",
            title=f"Mô hình thiết kế kiến trúc chuẩn cho: {project_name}",
            content=(
                f"Dự án '{project_name}' ({idea}) đã hoàn tất vòng đời chuẩn. "
                f"Đặc điểm kiến trúc: Thiết kế phân rã {len(tasks)} modules theo Bounded Contexts, "
                f"đảm bảo zero-coupling giữa các phân hệ, giao tiếp hợp đồng thuần qua JSON/REST DTO."
            ),
            tags=["architecture", "bounded_context", "design_pattern"],
            project_id=project_id,
            metadata={"total_tasks": len(tasks), "verified": True},
            confidence=0.90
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
            confidence=0.95
        )
        retained.append(qa_mem)

        return retained

    def consolidate_memories(
        self,
        bank_id: Optional[str] = None,
        min_group_size: int = 2
    ) -> Dict[str, Any]:
        """Consolidates recurring experiences/observations into unified Mental Models (Sleep/Consolidation routine)."""
        active_memories = project_storage.list_memories(bank_id=bank_id, limit=200, only_active=True)
        # Filter for candidates: EXPERIENCE or OBSERVATION that have not been consolidated
        candidates = [
            m for m in active_memories
            if m.get("memory_type") in (MemoryType.EXPERIENCE, MemoryType.OBSERVATION)
            and not m.get("consolidated_into")
        ]

        # Group candidates by tags
        tag_groups: Dict[str, List[Dict[str, Any]]] = {}
        for c in candidates:
            tags = c.get("tags") or []
            # Find primary meaningful tag (skip generic ones)
            meaningful_tags = [t for t in tags if t not in ("manual_input", "self_healing", "tdd")]
            key_tag = meaningful_tags[0] if meaningful_tags else (tags[0] if tags else "general")
            tag_groups.setdefault(key_tag, []).append(c)

        created_models: List[Dict[str, Any]] = []
        unified_count = 0

        for tag, items in tag_groups.items():
            if len(items) >= min_group_size:
                target_bank = items[0].get("bank_id", bank_id or "dev_patterns")
                model_title = f"Consolidated Mental Model: Chuẩn hóa thực hành `{tag}` ({len(items)} ca thực nghiệm)"

                synthesis_lines = [
                    f"Tổng hợp từ {len(items)} ca thực nghiệm và phát hiện liên quan đến `{tag}`:",
                ]
                for idx, it in enumerate(items, 1):
                    synthesis_lines.append(f"{idx}. [{it.get('memory_type')}] {it.get('title')}: {it.get('content')[:140]}...")
                synthesis_lines.append(f"Nguyên tắc bất biến: Áp dụng phương án giải quyết chuẩn và phòng ngừa các lỗi lặp lại đối với phân hệ/module `{tag}`.")

                new_model = self.retain(
                    bank_id=target_bank,
                    memory_type=MemoryType.MENTAL_MODEL,
                    agent_role="Cognitive Memory Consolidator",
                    title=model_title,
                    content="\n".join(synthesis_lines),
                    tags=[tag, "consolidated", "mental_model"],
                    confidence=0.98
                )

                # Invalidate constituent items and mark as consolidated
                for it in items:
                    it["is_active"] = False
                    it["invalidation_reason"] = f"Consolidated into {new_model['id']}"
                    it["consolidated_into"] = new_model["id"]
                    project_storage.upsert_memory(it)
                    unified_count += 1

                created_models.append(new_model)

        return {
            "status": "success",
            "consolidated_models_created": len(created_models),
            "memories_unified": unified_count,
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

    def list_banks(self) -> List[Dict[str, Any]]:
        return project_storage.list_memory_banks()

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

    def invalidate(self, memory_id: str, reason: str = "") -> bool:
        return project_storage.invalidate_memory(memory_id, reason=reason)

    def delete(self, memory_id: str) -> bool:
        return project_storage.delete_memory(memory_id)


cognitive_memory = CognitiveMemoryEngine()
