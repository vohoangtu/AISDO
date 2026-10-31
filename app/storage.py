import os
import re
import json
import sqlite3
import hashlib
import hmac
from datetime import datetime
from typing import Dict, Any, Optional, List

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
JSON_BACKUP_PATH = os.path.join(DATA_DIR, "projects.json")
SQLITE_DB_PATH = os.path.join(DATA_DIR, "aisdo_enterprise.db")
SIGNING_SECRET = os.getenv("AISDO_SIGNING_SECRET", "aisdo-enterprise-hmac-key-fox-2026").encode("utf-8")


class ProjectStorage:
    """Enterprise SQLite WAL storage with tamper-evident SHA-256 hash-chained Audit Trail."""

    def __init__(self, db_path: str = SQLITE_DB_PATH, json_path: str = JSON_BACKUP_PATH):
        self.db_path = db_path
        self.json_path = json_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._verify_and_repair_db()
        self._init_db()
        self._migrate_from_json_if_needed()

    def _verify_and_repair_db(self):
        """Self-healing SQLite engine: Validates database page integrity and restores from projects.json if corrupted."""
        if not os.path.exists(self.db_path):
            return
        try:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            res = conn.execute("PRAGMA quick_check;").fetchone()
            conn.close()
            if res and res[0] == "ok":
                return
        except Exception:
            pass

        import shutil, time
        ts = int(time.time())
        corrupt_backup = f"{self.db_path}.corrupt.{ts}"
        try:
            shutil.move(self.db_path, corrupt_backup)
            for ext in ("-wal", "-shm"):
                wal_f = self.db_path + ext
                if os.path.exists(wal_f):
                    os.remove(wal_f)
            print(f"[Storage] Corrupted SQLite DB detected and quarantined to {corrupt_backup}. Rebuilt cleanly from JSON.")
        except Exception as e:
            print(f"[Storage] Repair warning: {e}")

    def _get_conn(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            return conn
        except (sqlite3.DatabaseError, sqlite3.OperationalError) as e:
            print(f"[Storage] Runtime SQLite error caught ({e}). Triggering self-healing repair...")
            self._verify_and_repair_db()
            # Direct reconnect without recursing endlessly
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    idea TEXT NOT NULL,
                    project_type TEXT NOT NULL DEFAULT 'enterprise',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS wbs_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    module_name TEXT NOT NULL,
                    assignee TEXT NOT NULL DEFAULT 'Alex (Dev)',
                    priority TEXT NOT NULL DEFAULT 'P0',
                    points INTEGER NOT NULL DEFAULT 5,
                    description TEXT NOT NULL,
                    acceptance_criteria TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, task_id)
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    seq_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_audit_project ON audit_logs(project_id, seq_id);
                CREATE INDEX IF NOT EXISTS idx_wbs_project ON wbs_tasks(project_id);

                CREATE TABLE IF NOT EXISTS subsystems (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    subsystem_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    prefix TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    lead_agent TEXT NOT NULL DEFAULT 'Bob (Architect)',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, subsystem_id)
                );

                CREATE TABLE IF NOT EXISTS contracts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    contract_id TEXT NOT NULL,
                    provider_subsystem TEXT NOT NULL,
                    consumer_subsystem TEXT NOT NULL,
                    contract_type TEXT NOT NULL DEFAULT 'REST_OPENAPI',
                    title TEXT NOT NULL,
                    schema_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, contract_id)
                );

                CREATE INDEX IF NOT EXISTS idx_subsystems_proj ON subsystems(project_id);
                CREATE INDEX IF NOT EXISTS idx_contracts_proj ON contracts(project_id);

                CREATE TABLE IF NOT EXISTS spec_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL DEFAULT '',
                    attrs_json TEXT NOT NULL DEFAULT '{}',
                    source_stage INTEGER NOT NULL DEFAULT 2,
                    version INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'APPROVED',
                    content_hash TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, item_id, version)
                );

                CREATE INDEX IF NOT EXISTS idx_spec_items_proj ON spec_items(project_id, item_id);
                CREATE INDEX IF NOT EXISTS idx_spec_items_type ON spec_items(project_id, item_type);

                CREATE TABLE IF NOT EXISTS spec_links (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    from_id TEXT NOT NULL,
                    to_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    stage INTEGER NOT NULL DEFAULT 0,
                    line_no INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, from_id, to_id, relation)
                );

                CREATE INDEX IF NOT EXISTS idx_spec_links_from ON spec_links(project_id, from_id);
                CREATE INDEX IF NOT EXISTS idx_spec_links_to ON spec_links(project_id, to_id);

                CREATE TABLE IF NOT EXISTS spec_references (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    stage INTEGER NOT NULL,
                    doc_path TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    line_no INTEGER NOT NULL DEFAULT 0,
                    valid INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_spec_refs_proj ON spec_references(project_id, stage);

                CREATE TABLE IF NOT EXISTS agent_memories (
                    id TEXT PRIMARY KEY,
                    bank_id TEXT NOT NULL DEFAULT 'global',
                    project_id TEXT NOT NULL DEFAULT '',
                    agent_role TEXT NOT NULL DEFAULT '',
                    memory_type TEXT NOT NULL DEFAULT 'WORLD_FACT',
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tags TEXT NOT NULL DEFAULT '[]',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    confidence REAL NOT NULL DEFAULT 1.0,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    invalidation_reason TEXT NOT NULL DEFAULT '',
                    consolidated_into TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_memories_bank ON agent_memories(bank_id, memory_type, is_active);
                CREATE INDEX IF NOT EXISTS idx_memories_proj ON agent_memories(project_id);

                CREATE VIRTUAL TABLE IF NOT EXISTS agent_memories_fts USING fts5(
                    id UNINDEXED,
                    bank_id,
                    title,
                    content,
                    tags
                );

                CREATE TRIGGER IF NOT EXISTS trg_agent_memories_ai AFTER INSERT ON agent_memories BEGIN
                    INSERT INTO agent_memories_fts(id, bank_id, title, content, tags)
                    VALUES (new.id, new.bank_id, new.title, new.content, new.tags);
                END;

                CREATE TRIGGER IF NOT EXISTS trg_agent_memories_ad AFTER DELETE ON agent_memories BEGIN
                    DELETE FROM agent_memories_fts WHERE id = old.id;
                END;

                CREATE TRIGGER IF NOT EXISTS trg_agent_memories_au AFTER UPDATE ON agent_memories BEGIN
                    DELETE FROM agent_memories_fts WHERE id = old.id;
                    INSERT INTO agent_memories_fts(id, bank_id, title, content, tags)
                    VALUES (new.id, new.bank_id, new.title, new.content, new.tags);
                END;
            """)
            try:
                conn.execute("ALTER TABLE wbs_tasks ADD COLUMN sprint_version TEXT NOT NULL DEFAULT 'v1.0'")
            except sqlite3.OperationalError:
                pass
            try:
                conn.execute("ALTER TABLE wbs_tasks ADD COLUMN action_type TEXT NOT NULL DEFAULT 'CREATE'")
            except sqlite3.OperationalError:
                pass
            for col_ddl in (
                "ALTER TABLE wbs_tasks ADD COLUMN source_file TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN test_file TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN loc INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE wbs_tasks ADD COLUMN git_commit TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN depends_on TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN subsystem_id TEXT NOT NULL DEFAULT 'core'",
                "ALTER TABLE wbs_tasks ADD COLUMN epic_id TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN tdd_workflow TEXT NOT NULL DEFAULT 'two_agent'",
                "ALTER TABLE subsystems ADD COLUMN repo_url TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE agent_memories ADD COLUMN consolidated_into TEXT NOT NULL DEFAULT ''"
            ):
                try:
                    conn.execute(col_ddl)
                except sqlite3.OperationalError:
                    pass

    @staticmethod
    def compute_audit_hash(prev_hash: str, project_id: str, timestamp: str, actor: str, action: str, details: str) -> str:
        raw = f"{prev_hash}|{project_id}|{timestamp}|{actor}|{action}|{details}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def generate_gate_hmac(project_id: str, gate_key: str, stage_content: str, approver: str, timestamp: str) -> str:
        content_hash = hashlib.sha256((stage_content or "").encode("utf-8")).hexdigest()[:16]
        msg = f"{project_id}:{gate_key}:{content_hash}:{approver}:{timestamp}".encode("utf-8")
        digest = hmac.new(SIGNING_SECRET, msg, hashlib.sha256).hexdigest()[:20].upper()
        return f"SIG-HMAC-{gate_key.upper()}-{digest}"

    def _migrate_from_json_if_needed(self):
        with self._get_conn() as conn:
            count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
            if count > 0:
                return

        if not os.path.exists(self.json_path):
            try:
                from app.seed_data import get_enterprise_seed
                seed = get_enterprise_seed()
                with open(self.json_path, "w", encoding="utf-8") as f:
                    json.dump(seed, f, ensure_ascii=False, indent=2)
            except Exception:
                return

        try:
            with open(self.json_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            for pid, proj in raw_data.items():
                self.save_project(proj, sync_json=False)
        except Exception as e:
            print(f"[Storage] Migration warning: {e}")

    def _sync_audit_chain(self, conn: sqlite3.Connection, project_id: str, audit_entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ensures all audit entries for a project are persisted in audit_logs with cryptographic hash chaining."""
        existing_rows = conn.execute(
            "SELECT timestamp, actor, action, details, prev_hash, entry_hash FROM audit_logs WHERE project_id = ? ORDER BY seq_id ASC",
            (project_id,)
        ).fetchall()

        existing_count = len(existing_rows)
        last_hash = existing_rows[-1]["entry_hash"] if existing_rows else "0" * 64

        enriched_entries: List[Dict[str, Any]] = []
        for idx, entry in enumerate(audit_entries):
            ts = entry.get("timestamp") or datetime.now().isoformat()
            actor = entry.get("actor", "System")
            action = entry.get("action", "EVENT")
            details = entry.get("details", "")

            if idx < existing_count:
                row = existing_rows[idx]
                enriched_entries.append({
                    "timestamp": row["timestamp"],
                    "actor": row["actor"],
                    "action": row["action"],
                    "details": row["details"],
                    "prev_hash": row["prev_hash"],
                    "entry_hash": row["entry_hash"]
                })
            else:
                entry_hash = self.compute_audit_hash(last_hash, project_id, ts, actor, action, details)
                conn.execute(
                    "INSERT INTO audit_logs (project_id, timestamp, actor, action, details, prev_hash, entry_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (project_id, ts, actor, action, details, last_hash, entry_hash)
                )
                enriched_entries.append({
                    "timestamp": ts,
                    "actor": actor,
                    "action": action,
                    "details": details,
                    "prev_hash": last_hash,
                    "entry_hash": entry_hash
                })
                last_hash = entry_hash

        return enriched_entries

    def verify_audit_chain(self, project_id: str) -> Dict[str, Any]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT seq_id, timestamp, actor, action, details, prev_hash, entry_hash FROM audit_logs WHERE project_id = ? ORDER BY seq_id ASC",
                (project_id,)
            ).fetchall()

        prev_hash = "0" * 64
        for r in rows:
            expected = self.compute_audit_hash(
                prev_hash, project_id, r["timestamp"], r["actor"], r["action"], r["details"]
            )
            if r["prev_hash"] != prev_hash or r["entry_hash"] != expected:
                return {
                    "valid": False,
                    "entries_checked": len(rows),
                    "tampered_seq_id": r["seq_id"],
                    "head_hash": r["entry_hash"]
                }
            prev_hash = r["entry_hash"]

        return {
            "valid": True,
            "entries_checked": len(rows),
            "head_hash": prev_hash,
            "storage_engine": "SQLite WAL + SHA-256 Hash Chain"
        }

    def save_wbs_tasks(self, project_id: str, tasks: List[Dict[str, Any]], sprint_version: str = "v1.0"):
        now_iso = datetime.now().isoformat()
        with self._get_conn() as conn:
            for t in tasks:
                s_ver = t.get("sprint_version") or sprint_version or "v1.0"
                act_type = t.get("action_type") or "CREATE"
                dep_on = t.get("depends_on") or ""
                sub_id = t.get("subsystem_id") or "core"
                ep_id = t.get("epic_id") or ""
                tdd_wf = str(t.get("tdd_workflow") or "two_agent").lower()
                conn.execute("""
                    INSERT INTO wbs_tasks (project_id, task_id, title, module_name, assignee, priority, points, description, acceptance_criteria, status, sprint_version, action_type, depends_on, subsystem_id, epic_id, tdd_workflow, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, task_id) DO UPDATE SET
                        title=excluded.title,
                        module_name=excluded.module_name,
                        assignee=excluded.assignee,
                        priority=excluded.priority,
                        points=excluded.points,
                        description=excluded.description,
                        acceptance_criteria=excluded.acceptance_criteria,
                        status=CASE WHEN wbs_tasks.status = 'VERIFIED' AND excluded.status = 'PENDING' THEN 'VERIFIED' ELSE excluded.status END,
                        sprint_version=excluded.sprint_version,
                        action_type=excluded.action_type,
                        depends_on=CASE WHEN excluded.depends_on != '' THEN excluded.depends_on ELSE wbs_tasks.depends_on END,
                        subsystem_id=CASE WHEN excluded.subsystem_id != '' THEN excluded.subsystem_id ELSE wbs_tasks.subsystem_id END,
                        epic_id=CASE WHEN excluded.epic_id != '' THEN excluded.epic_id ELSE wbs_tasks.epic_id END,
                        tdd_workflow=excluded.tdd_workflow,
                        updated_at=excluded.updated_at
                """, (
                    project_id,
                    t.get("task_id", "TSK-01"),
                    t.get("title", "Core Module"),
                    t.get("module_name", "core_module"),
                    t.get("assignee", "Alex (Dev)"),
                    t.get("priority", "P0"),
                    int(t.get("points", 5)),
                    t.get("description", ""),
                    t.get("acceptance_criteria", ""),
                    t.get("status", "PENDING"),
                    s_ver,
                    act_type,
                    dep_on,
                    sub_id,
                    ep_id,
                    tdd_wf,
                    now_iso
                ))

    def upsert_single_wbs_task(self, project_id: str, task: Dict[str, Any]) -> Dict[str, Any]:
        now_iso = datetime.now().isoformat()
        tdd_wf = str(task.get("tdd_workflow") or "two_agent").lower()
        with self._get_conn() as conn:
            conn.execute("""
                INSERT INTO wbs_tasks (
                    project_id, task_id, title, module_name, assignee, priority, points,
                    description, acceptance_criteria, status, sprint_version, action_type,
                    depends_on, source_file, test_file, loc, git_commit, subsystem_id, epic_id, tdd_workflow, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id, task_id) DO UPDATE SET
                    title=excluded.title,
                    module_name=excluded.module_name,
                    assignee=excluded.assignee,
                    priority=excluded.priority,
                    points=excluded.points,
                    description=excluded.description,
                    acceptance_criteria=excluded.acceptance_criteria,
                    status=excluded.status,
                    sprint_version=excluded.sprint_version,
                    action_type=excluded.action_type,
                    depends_on=excluded.depends_on,
                    source_file=CASE WHEN excluded.source_file != '' THEN excluded.source_file ELSE wbs_tasks.source_file END,
                    test_file=CASE WHEN excluded.test_file != '' THEN excluded.test_file ELSE wbs_tasks.test_file END,
                    loc=CASE WHEN excluded.loc > 0 THEN excluded.loc ELSE wbs_tasks.loc END,
                    git_commit=CASE WHEN excluded.git_commit != '' THEN excluded.git_commit ELSE wbs_tasks.git_commit END,
                    subsystem_id=CASE WHEN excluded.subsystem_id != '' THEN excluded.subsystem_id ELSE wbs_tasks.subsystem_id END,
                    epic_id=CASE WHEN excluded.epic_id != '' THEN excluded.epic_id ELSE wbs_tasks.epic_id END,
                    tdd_workflow=excluded.tdd_workflow,
                    updated_at=excluded.updated_at
            """, (
                project_id,
                task["task_id"],
                task.get("title", "Custom Task"),
                task.get("module_name", "custom_module"),
                task.get("assignee", "Alex (Dev)"),
                task.get("priority", "P0"),
                int(task.get("points", 5)),
                task.get("description", ""),
                task.get("acceptance_criteria", ""),
                task.get("status", "PENDING"),
                task.get("sprint_version", "v1.0"),
                task.get("action_type", "CREATE"),
                task.get("depends_on", ""),
                task.get("source_file", ""),
                task.get("test_file", ""),
                int(task.get("loc", 0)),
                task.get("git_commit", ""),
                task.get("subsystem_id", "core"),
                task.get("epic_id", ""),
                tdd_wf,
                now_iso
            ))
        return self.get_single_wbs_task(project_id, task["task_id"]) or task

    def get_single_wbs_task(self, project_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT task_id, title, module_name, assignee, priority, points, description, acceptance_criteria, status, sprint_version, action_type, depends_on, source_file, test_file, loc, git_commit, subsystem_id, epic_id, tdd_workflow, updated_at FROM wbs_tasks WHERE project_id = ? AND task_id = ?",
                (project_id, task_id)
            ).fetchone()
            return dict(row) if row else None

    def delete_single_wbs_task(self, project_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        existing = self.get_single_wbs_task(project_id, task_id)
        if not existing:
            return None
        with self._get_conn() as conn:
            conn.execute(
                "DELETE FROM wbs_tasks WHERE project_id = ? AND task_id = ?",
                (project_id, task_id)
            )
        return existing

    def get_wbs_tasks(self, project_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT task_id, title, module_name, assignee, priority, points, description, acceptance_criteria, status, sprint_version, action_type, depends_on, source_file, test_file, loc, git_commit, subsystem_id, epic_id, tdd_workflow, updated_at FROM wbs_tasks WHERE project_id = ? ORDER BY task_id ASC",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def save_subsystems(self, project_id: str, subsystems: List[Dict[str, Any]]):
        now_iso = datetime.now().isoformat()
        with self._get_conn() as conn:
            for s in subsystems:
                conn.execute("""
                    INSERT INTO subsystems (project_id, subsystem_id, name, prefix, description, lead_agent, status, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, subsystem_id) DO UPDATE SET
                        name=excluded.name,
                        prefix=excluded.prefix,
                        description=excluded.description,
                        lead_agent=excluded.lead_agent,
                        status=excluded.status,
                        updated_at=excluded.updated_at
                """, (
                    project_id,
                    s.get("subsystem_id") or s.get("id", "core"),
                    s.get("name", "Core Subsystem"),
                    s.get("prefix", "CORE"),
                    s.get("description", ""),
                    s.get("lead_agent", "Bob (Architect)"),
                    s.get("status", "ACTIVE"),
                    now_iso
                ))

    def set_subsystem_repo_url(self, project_id: str, subsystem_id: str, repo_url: str) -> None:
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE subsystems SET repo_url = ?, updated_at = ? WHERE project_id = ? AND subsystem_id = ?",
                (repo_url.strip(), datetime.now().isoformat(), project_id, subsystem_id)
            )

    def get_subsystems(self, project_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT subsystem_id, name, prefix, description, lead_agent, status, repo_url, updated_at FROM subsystems WHERE project_id = ? ORDER BY id ASC",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def save_contracts(self, project_id: str, contracts: List[Dict[str, Any]]):
        now_iso = datetime.now().isoformat()
        with self._get_conn() as conn:
            for c in contracts:
                schema_str = json.dumps(c.get("schema", {}), ensure_ascii=False) if isinstance(c.get("schema"), dict) else str(c.get("schema_json") or "{}")
                conn.execute("""
                    INSERT INTO contracts (project_id, contract_id, provider_subsystem, consumer_subsystem, contract_type, title, schema_json, status, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, contract_id) DO UPDATE SET
                        provider_subsystem=excluded.provider_subsystem,
                        consumer_subsystem=excluded.consumer_subsystem,
                        contract_type=excluded.contract_type,
                        title=excluded.title,
                        schema_json=excluded.schema_json,
                        status=excluded.status,
                        updated_at=excluded.updated_at
                """, (
                    project_id,
                    c.get("contract_id", "CTR-01"),
                    c.get("provider_subsystem", "core"),
                    c.get("consumer_subsystem", "*"),
                    c.get("contract_type", "REST_OPENAPI"),
                    c.get("title", "Interface Contract"),
                    schema_str,
                    c.get("status", "ACTIVE"),
                    now_iso
                ))

    def get_contracts(self, project_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT contract_id, provider_subsystem, consumer_subsystem, contract_type, title, schema_json, status, updated_at FROM contracts WHERE project_id = ? ORDER BY id ASC",
                (project_id,)
            ).fetchall()
            res = []
            for r in rows:
                item = dict(r)
                try:
                    item["schema"] = json.loads(item.get("schema_json", "{}"))
                except Exception:
                    item["schema"] = {}
                res.append(item)
            return res

    # =========================================================================
    # CANONICAL SPECIFICATION REGISTRY & TRACEABILITY
    # =========================================================================

    def save_spec_items(self, project_id: str, items: List[Dict[str, Any]], version: int = 1) -> int:
        """Persists canonical specification items extracted from Stage 02 PRD."""
        now_iso = datetime.now().isoformat()
        count = 0
        with self._get_conn() as conn:
            for it in items:
                attrs = it.get("attrs") or {}
                attrs_json = json.dumps(attrs, ensure_ascii=False)
                c_hash = it.get("content_hash") or ""
                if not c_hash:
                    from app.spec_registry import content_hash
                    c_hash = content_hash(it)

                conn.execute(
                    """
                    INSERT INTO spec_items (
                        project_id, item_id, item_type, title, body, attrs_json,
                        source_stage, version, status, content_hash, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, item_id, version) DO UPDATE SET
                        title = excluded.title,
                        body = excluded.body,
                        attrs_json = excluded.attrs_json,
                        source_stage = excluded.source_stage,
                        status = excluded.status,
                        content_hash = excluded.content_hash,
                        updated_at = excluded.updated_at
                    """,
                    (
                        project_id,
                        it["item_id"],
                        it["item_type"],
                        it.get("title", ""),
                        it.get("body", ""),
                        attrs_json,
                        it.get("source_stage", 2),
                        version,
                        it.get("status", "APPROVED"),
                        c_hash,
                        now_iso
                    )
                )
                count += 1
        return count

    def get_spec_items(
        self,
        project_id: str,
        version: Optional[int] = None,
        item_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves canonical specification items for a project."""
        query = "SELECT item_id, item_type, title, body, attrs_json, source_stage, version, status, content_hash, updated_at FROM spec_items WHERE project_id = ?"
        params: List[Any] = [project_id]

        if version is not None:
            query += " AND version = ?"
            params.append(version)
        else:
            # By default fetch latest version for each item_id
            query += " AND version = (SELECT MAX(version) FROM spec_items s2 WHERE s2.project_id = spec_items.project_id AND s2.item_id = spec_items.item_id)"

        if item_type:
            query += " AND item_type = ?"
            params.append(item_type)

        query += " ORDER BY id ASC"

        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            result: List[Dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                try:
                    item["attrs"] = json.loads(item.get("attrs_json", "{}"))
                except Exception:
                    item["attrs"] = {}
                result.append(item)
            return result

    def save_spec_links(self, project_id: str, links: List[Dict[str, Any]]) -> int:
        """Persists cross-specification traceability links."""
        now_iso = datetime.now().isoformat()
        count = 0
        with self._get_conn() as conn:
            for l in links:
                conn.execute(
                    """
                    INSERT INTO spec_links (
                        project_id, from_id, to_id, relation, stage, line_no, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, from_id, to_id, relation) DO UPDATE SET
                        stage = excluded.stage,
                        line_no = excluded.line_no,
                        updated_at = excluded.updated_at
                    """,
                    (
                        project_id,
                        l["from_id"],
                        l["to_id"],
                        l.get("relation", "traces"),
                        l.get("stage", 0),
                        l.get("line_no", 0),
                        now_iso
                    )
                )
                count += 1
        return count

    def get_spec_links(
        self,
        project_id: str,
        from_id: Optional[str] = None,
        to_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves specification links for a project."""
        query = "SELECT from_id, to_id, relation, stage, line_no, updated_at FROM spec_links WHERE project_id = ?"
        params: List[Any] = [project_id]

        if from_id:
            query += " AND from_id = ?"
            params.append(from_id)
        if to_id:
            query += " AND to_id = ?"
            params.append(to_id)

        query += " ORDER BY id ASC"

        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def save_spec_references(
        self,
        project_id: str,
        stage_id: int,
        doc_path: str,
        references: List[Dict[str, Any]]
    ) -> int:
        """Records specification references found during document parsing/audits."""
        now_iso = datetime.now().isoformat()
        count = 0
        with self._get_conn() as conn:
            conn.execute("DELETE FROM spec_references WHERE project_id = ? AND stage = ?", (project_id, stage_id))
            for ref in references:
                conn.execute(
                    """
                    INSERT INTO spec_references (
                        project_id, stage, doc_path, item_id, line_no, valid, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project_id,
                        stage_id,
                        doc_path,
                        ref["item_id"],
                        ref.get("line_no", 0),
                        1 if ref.get("valid", True) else 0,
                        now_iso
                    )
                )
                count += 1
        return count

    def get_spec_traceability_matrix(self, project_id: str) -> Dict[str, Any]:
        """Calculates full bidirectional traceability matrix across REQ, INV, US, SCR, TSK, UAT."""
        items = self.get_spec_items(project_id)
        links = self.get_spec_links(project_id)
        wbs_tasks = self.get_wbs_tasks(project_id)

        forward_map: Dict[str, List[Dict[str, Any]]] = {}
        backward_map: Dict[str, List[Dict[str, Any]]] = {}
        for l in links:
            f_id = l["from_id"]
            t_id = l["to_id"]
            forward_map.setdefault(f_id, []).append(l)
            backward_map.setdefault(t_id, []).append(l)

        matrix: List[Dict[str, Any]] = []
        for it in items:
            if it["item_type"] not in ("REQ", "INV"):
                continue
            item_id = it["item_id"]
            f_links = forward_map.get(item_id, [])
            b_links = backward_map.get(item_id, [])

            connected_ids = set([l["to_id"] for l in f_links] + [l["from_id"] for l in b_links])
            
            stories = [cid for cid in connected_ids if cid.startswith("US")]
            screens = [cid for cid in connected_ids if cid.startswith("SCR")]
            tasks = [cid for cid in connected_ids if cid.startswith("TSK")]
            tests = [cid for cid in connected_ids if cid.startswith("UAT") or cid.startswith("TC")]

            for t in wbs_tasks:
                desc_blob = f"{t.get('title', '')} {t.get('description', '')} {t.get('acceptance_criteria', '')}"
                if item_id in desc_blob and t.get("task_id") not in tasks:
                    tasks.append(t["task_id"])

            covered = bool(stories or tasks or tests)

            matrix.append({
                "item_id": item_id,
                "item_type": it["item_type"],
                "title": it["title"],
                "stories": sorted(stories),
                "screens": sorted(screens),
                "tasks": sorted(tasks),
                "tests": sorted(tests),
                "covered": covered
            })

        total_reqs = len(matrix)
        covered_count = sum(1 for m in matrix if m["covered"])
        coverage_pct = round((covered_count / total_reqs * 100), 1) if total_reqs > 0 else 100.0

        return {
            "project_id": project_id,
            "total_items": len(items),
            "traceability_matrix": matrix,
            "coverage_percentage": coverage_pct,
            "total_requirements": total_reqs,
            "covered_requirements": covered_count
        }

    def load_all(self) -> Dict[str, Any]:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT id, payload_json FROM projects ORDER BY updated_at DESC").fetchall()
            result = {}
            for r in rows:
                try:
                    result[r["id"]] = json.loads(r["payload_json"])
                except Exception:
                    pass
            return result

    def save_all(self, data: Dict[str, Any]):
        for _, proj in data.items():
            self.save_project(proj, sync_json=False)
        self._write_json_snapshot(data)

    def _write_json_snapshot(self, data: Optional[Dict[str, Any]] = None):
        try:
            all_data = data if data is not None else self.load_all()
            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute("SELECT payload_json FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not row:
                return None
            proj = json.loads(row["payload_json"])
            proj["wbs_tasks"] = self.get_wbs_tasks(project_id)
            proj["subsystems"] = self.get_subsystems(project_id)
            proj["contracts"] = self.get_contracts(project_id)
            proj["audit_verification"] = self.verify_audit_chain(project_id)
            return proj

    def save_project(self, project: Dict[str, Any], sync_json: bool = True):
        project_id = project["id"]
        now_iso = datetime.now().isoformat()
        project["updated_at"] = project.get("updated_at") or now_iso

        # Sync subsystems and contracts if present
        if "subsystems" in project and isinstance(project["subsystems"], list) and project["subsystems"]:
            self.save_subsystems(project_id, project["subsystems"])
        if "contracts" in project and isinstance(project["contracts"], list) and project["contracts"]:
            self.save_contracts(project_id, project["contracts"])

        with self._get_conn() as conn:
            audit_list = project.get("audit_log", [])
            project["audit_log"] = self._sync_audit_chain(conn, project_id, audit_list)

            payload_str = json.dumps(project, ensure_ascii=False)
            conn.execute("""
                INSERT INTO projects (id, name, idea, project_type, status, created_at, updated_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    idea=excluded.idea,
                    project_type=excluded.project_type,
                    status=excluded.status,
                    updated_at=excluded.updated_at,
                    payload_json=excluded.payload_json
            """, (
                project_id,
                project.get("name", project_id),
                project.get("idea", ""),
                project.get("project_type", "enterprise"),
                project.get("status", "ACTIVE"),
                project.get("created_at", now_iso),
                project["updated_at"],
                payload_str
            ))

        if sync_json:
            self._write_json_snapshot()

    def list_projects(self) -> List[Dict[str, Any]]:
        return list(self.load_all().values())

    def delete_project(self, project_id: str, workspace_path: str = "") -> Dict[str, Any]:
        """Deletes project records from SQLite and safely moves its workspace directory to system trash (never rm -rf)."""
        import subprocess
        with self._get_conn() as conn:
            conn.execute("DELETE FROM wbs_tasks WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM subsystems WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM contracts WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM audit_logs WHERE project_id = ?", (project_id,))
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            deleted = cur.rowcount > 0

        trashed_ws = False
        if workspace_path and os.path.exists(workspace_path):
            try:
                subprocess.run(["trash", workspace_path], check=False, timeout=10)
                trashed_ws = not os.path.exists(workspace_path)
            except Exception:
                pass

        self._write_json_snapshot()
        return {"deleted": deleted, "project_id": project_id, "workspace_trashed": trashed_ws}

    # =========================================================================
    # COGNITIVE MEMORY (HINDSIGHT-INSPIRED 4-TIER ARCHITECTURE)
    # =========================================================================

    def upsert_memory(self, memory: Dict[str, Any]) -> Dict[str, Any]:
        """Stores or updates a cognitive memory item in SQLite and syncs to FTS5."""
        now_iso = datetime.now().isoformat()
        mem_id = memory.get("id") or f"mem_{hashlib.sha256((memory.get('title', '') + now_iso).encode('utf-8')).hexdigest()[:12]}"
        bank_id = memory.get("bank_id", "global")
        project_id = memory.get("project_id", "")
        agent_role = memory.get("agent_role", "")
        memory_type = memory.get("memory_type", "WORLD_FACT")
        title = memory.get("title", "").strip()
        content = memory.get("content", "").strip()
        tags_raw = memory.get("tags", [])
        tags_str = json.dumps(tags_raw if isinstance(tags_raw, list) else [str(tags_raw)], ensure_ascii=False)
        metadata_raw = memory.get("metadata", {})
        metadata_str = json.dumps(metadata_raw if isinstance(metadata_raw, dict) else {}, ensure_ascii=False)
        confidence = float(memory.get("confidence", 1.0))
        is_active = 1 if memory.get("is_active", True) else 0
        invalidation_reason = memory.get("invalidation_reason", "")
        consolidated_into = memory.get("consolidated_into", "")
        created_at = memory.get("created_at", now_iso)
        updated_at = now_iso

        with self._get_conn() as conn:
            conn.execute("""
                INSERT INTO agent_memories (
                    id, bank_id, project_id, agent_role, memory_type,
                    title, content, tags, metadata_json, confidence,
                    is_active, invalidation_reason, consolidated_into, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    bank_id = excluded.bank_id,
                    project_id = excluded.project_id,
                    agent_role = excluded.agent_role,
                    memory_type = excluded.memory_type,
                    title = excluded.title,
                    content = excluded.content,
                    tags = excluded.tags,
                    metadata_json = excluded.metadata_json,
                    confidence = excluded.confidence,
                    is_active = excluded.is_active,
                    invalidation_reason = excluded.invalidation_reason,
                    consolidated_into = excluded.consolidated_into,
                    updated_at = excluded.updated_at
            """, (
                mem_id, bank_id, project_id, agent_role, memory_type,
                title, content, tags_str, metadata_str, confidence,
                is_active, invalidation_reason, consolidated_into, created_at, updated_at
            ))

        return {
            "id": mem_id,
            "bank_id": bank_id,
            "project_id": project_id,
            "agent_role": agent_role,
            "memory_type": memory_type,
            "title": title,
            "content": content,
            "tags": json.loads(tags_str),
            "metadata": json.loads(metadata_str),
            "confidence": confidence,
            "is_active": bool(is_active),
            "invalidation_reason": invalidation_reason,
            "consolidated_into": consolidated_into,
            "created_at": created_at,
            "updated_at": updated_at
        }

    def get_memory(self, memory_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM agent_memories WHERE id = ?", (memory_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["tags"] = json.loads(d["tags"])
            except Exception:
                d["tags"] = []
            try:
                d["metadata"] = json.loads(d["metadata_json"])
            except Exception:
                d["metadata"] = {}
            d["is_active"] = bool(d["is_active"])
            return d

    def search_memories(
        self,
        bank_id: Optional[str] = None,
        query: str = "",
        memory_type: Optional[str] = None,
        agent_role: Optional[str] = None,
        limit: int = 5,
        only_active: bool = True
    ) -> List[Dict[str, Any]]:
        """Fast hybrid search: Uses SQLite FTS5 for lexical matching with fallback to LIKE query."""
        clean_q = (query or "").strip()
        results: List[Dict[str, Any]] = []

        with self._get_conn() as conn:
            if clean_q:
                # Sanitize query for FTS5 (strip punctuation/boolean operators)
                sanitized_terms = re.findall(r"\w+", clean_q, re.UNICODE)
                fts_expr = " OR ".join(sanitized_terms) if sanitized_terms else ""
                if fts_expr:
                    sql = """
                        SELECT m.*, fts.rank
                        FROM agent_memories m
                        JOIN agent_memories_fts fts ON m.id = fts.id
                        WHERE agent_memories_fts MATCH ?
                    """
                    params: List[Any] = [fts_expr]
                    if only_active:
                        sql += " AND m.is_active = 1"
                    if bank_id:
                        sql += " AND m.bank_id = ?"
                        params.append(bank_id)
                    if memory_type:
                        sql += " AND m.memory_type = ?"
                        params.append(memory_type)
                    if agent_role:
                        sql += " AND m.agent_role = ?"
                        params.append(agent_role)
                    sql += " ORDER BY fts.rank ASC, m.confidence DESC, m.updated_at DESC LIMIT ?"
                    params.append(limit)

                    try:
                        rows = conn.execute(sql, params).fetchall()
                        for r in rows:
                            d = dict(r)
                            try:
                                d["tags"] = json.loads(d["tags"])
                            except Exception:
                                d["tags"] = []
                            try:
                                d["metadata"] = json.loads(d["metadata_json"])
                            except Exception:
                                d["metadata"] = {}
                            d["is_active"] = bool(d["is_active"])
                            results.append(d)
                    except sqlite3.OperationalError:
                        results = []

            # Fallback or empty query
            if not results:
                sql = "SELECT * FROM agent_memories WHERE 1=1"
                params = []
                if only_active:
                    sql += " AND is_active = 1"
                if bank_id:
                    sql += " AND bank_id = ?"
                    params.append(bank_id)
                if memory_type:
                    sql += " AND memory_type = ?"
                    params.append(memory_type)
                if agent_role:
                    sql += " AND agent_role = ?"
                    params.append(agent_role)
                if clean_q:
                    sql += " AND (title LIKE ? OR content LIKE ?)"
                    params.extend([f"%{clean_q}%", f"%{clean_q}%"])
                sql += " ORDER BY confidence DESC, updated_at DESC LIMIT ?"
                params.append(limit)
                rows = conn.execute(sql, params).fetchall()
                for r in rows:
                    d = dict(r)
                    try:
                        d["tags"] = json.loads(d["tags"])
                    except Exception:
                        d["tags"] = []
                    try:
                        d["metadata"] = json.loads(d["metadata_json"])
                    except Exception:
                        d["metadata"] = {}
                    d["is_active"] = bool(d["is_active"])
                    results.append(d)

        return results

    def list_memories(
        self,
        bank_id: Optional[str] = None,
        memory_type: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 50,
        only_active: bool = True
    ) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            sql = "SELECT * FROM agent_memories WHERE 1=1"
            params: List[Any] = []
            if only_active:
                sql += " AND is_active = 1"
            if bank_id:
                sql += " AND bank_id = ?"
                params.append(bank_id)
            if memory_type:
                sql += " AND memory_type = ?"
                params.append(memory_type)
            if project_id:
                sql += " AND project_id = ?"
                params.append(project_id)
            sql += " ORDER BY updated_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                try:
                    d["tags"] = json.loads(d["tags"])
                except Exception:
                    d["tags"] = []
                try:
                    d["metadata"] = json.loads(d["metadata_json"])
                except Exception:
                    d["metadata"] = {}
                d["is_active"] = bool(d["is_active"])
                out.append(d)
            return out

    def invalidate_memory(self, memory_id: str, reason: str = "") -> bool:
        """Belief update: Marks an older memory as superseded/invalidated due to contradiction."""
        now_iso = datetime.now().isoformat()
        with self._get_conn() as conn:
            cur = conn.execute("""
                UPDATE agent_memories
                SET is_active = 0, invalidation_reason = ?, updated_at = ?
                WHERE id = ?
            """, (reason, now_iso, memory_id))
            return cur.rowcount > 0

    def delete_memory(self, memory_id: str) -> bool:
        with self._get_conn() as conn:
            cur = conn.execute("DELETE FROM agent_memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    def list_memory_banks(self) -> List[Dict[str, Any]]:
        """Summarizes distinct memory banks and their statistics."""
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT
                    bank_id,
                    COUNT(*) as total_count,
                    SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active_count,
                    SUM(CASE WHEN memory_type = 'WORLD_FACT' THEN 1 ELSE 0 END) as world_facts,
                    SUM(CASE WHEN memory_type = 'EXPERIENCE' THEN 1 ELSE 0 END) as experiences,
                    SUM(CASE WHEN memory_type = 'OBSERVATION' THEN 1 ELSE 0 END) as observations,
                    SUM(CASE WHEN memory_type = 'MENTAL_MODEL' THEN 1 ELSE 0 END) as mental_models,
                    MAX(updated_at) as last_updated
                FROM agent_memories
                GROUP BY bank_id
                ORDER BY total_count DESC
            """).fetchall()
            return [dict(r) for r in rows]


project_storage = ProjectStorage()
