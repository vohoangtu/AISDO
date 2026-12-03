import sqlite3
import threading
import tempfile
import time
from datetime import datetime
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from app.memory_engine import CognitiveMemoryEngine
from app.storage import PROJECT_SCOPED_TABLES, ProjectStorage


class MemoryScopeSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        backup = root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(root / "memory.db"), str(backup))
        self.engine = CognitiveMemoryEngine()
        self.patch_storage = patch("app.memory_engine.project_storage", self.storage)
        self.patch_storage.start()
        self.addCleanup(self.patch_storage.stop)

    def retain(self, project_id="project_a", bank_id="architecture", **kwargs):
        fields = {"title": "Quy tắc kiến trúc", "content": "scopeprobe rule"}
        fields.update(kwargs)
        return self.engine.retain(project_id=project_id, bank_id=bank_id, **fields)

    def assert_active(self, memory, expected):
        self.assertEqual(self.storage.get_memory(memory["id"])["is_active"], expected)

    def test_auto_revision_only_invalidates_same_scope_bank_and_type(self):
        previous = [self.retain() for _ in range(5)]
        protected = [
            self.retain(project_id="project_b"), self.retain(project_id=""),
            self.retain(bank_id="qa_guidelines"),
            self.retain(memory_type="EXPERIENCE"),
        ]
        replacement = self.retain(
            title="QUY TẮC KIẾN TRÚC", auto_resolve_contradiction=True,
        )
        for memory in previous:
            self.assert_active(memory, False)
        for memory in protected + [replacement]:
            self.assert_active(memory, True)

    def test_explicit_revision_rejects_foreign_project_or_bank(self):
        old = self.retain()
        for scope in ({"project_id": "project_b"}, {"bank_id": "other"}):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.retain(title="replacement", supersedes_id=old["id"], **scope)
            self.assert_active(old, True)
        self.assertEqual(len(self.storage.list_memories(only_active=False)), 1)

    def test_explicit_revision_replaces_same_scope(self):
        old = self.retain()
        new = self.retain(title="replacement", supersedes_id=old["id"])
        self.assert_active(old, False)
        self.assert_active(new, True)

    def test_failed_insert_preserves_existing_belief(self):
        old = self.retain()
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER reject_replacement BEFORE INSERT ON agent_memories
                WHEN NEW.title = 'replacement'
                BEGIN SELECT RAISE(ABORT, 'simulated write failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.retain(title="replacement", supersedes_id=old["id"])
        self.assert_active(old, True)
        self.assertEqual(len(self.storage.list_memories(only_active=False)), 1)

    def test_failed_invalidation_rolls_back_new_belief(self):
        old = self.retain()
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER reject_invalidation BEFORE UPDATE ON agent_memories
                WHEN NEW.is_active = 0
                BEGIN SELECT RAISE(ABORT, 'simulated update failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.retain(title="replacement", supersedes_id=old["id"])
        self.assert_active(old, True)
        self.assertEqual(len(self.storage.list_memories(only_active=False)), 1)

    def test_recall_and_reflection_exclude_foreign_project_in_both_query_paths(self):
        shared = self.retain(project_id="")
        own = self.retain()
        self.retain(project_id="project_b", content="scopeprobe foreign secret")
        self.assertEqual(
            {m["id"] for m in self.storage.list_memories(project_id="")}, {shared["id"]},
        )
        for query in ("", "scopeprobe"):
            with self.subTest(query=query):
                self.assertEqual(
                    {m["id"] for m in self.engine.recall(query=query)}, {shared["id"]},
                )
                reflection = self.engine.reflect(
                    query=query, bank_id="architecture", project_ids=["", "project_a"],
                )
                self.assertEqual(
                    {m["id"] for m in reflection["memories"]}, {shared["id"], own["id"]},
                )
                self.assertNotIn("foreign secret", reflection["text"])

    def test_storage_connections_close_after_commit_and_rollback(self):
        with self.storage._get_conn() as committed:
            committed.execute("CREATE TABLE connection_probe (value TEXT)")
        with self.assertRaises(sqlite3.ProgrammingError):
            committed.execute("SELECT 1")
        with self.assertRaises(RuntimeError):
            with self.storage._get_conn() as rolled_back:
                rolled_back.execute("INSERT INTO connection_probe VALUES ('uncommitted')")
                raise RuntimeError("abort transaction")
        with self.assertRaises(sqlite3.ProgrammingError):
            rolled_back.execute("SELECT 1")
        with self.storage._get_conn() as reader:
            self.assertEqual(reader.execute("SELECT COUNT(*) FROM connection_probe").fetchone()[0], 0)

    def test_project_and_auth_storage_roundtrips_with_closed_connections(self):
        self.storage.save_project({"id": "probe", "name": "Project probe"})
        self.assertEqual(self.storage.get_project("probe")["name"], "Project probe")
        self.storage.create_auth_session("session-probe", time.time() + 60, auth_epoch="epoch")
        self.assertTrue(self.storage.auth_session_is_valid("session-probe", auth_epoch="epoch"))
        self.storage.revoke_auth_session("session-probe")
        self.assertFalse(self.storage.auth_session_is_valid("session-probe", auth_epoch="epoch"))

    def consolidation_pair(self):
        return [
            self.retain(memory_type="EXPERIENCE", tags=["shared_tag"], content=f"scopeprobe rule {index}")
            for index in range(2)
        ]

    def test_same_time_and_title_do_not_collide_across_projects(self):
        with patch("app.memory_engine.datetime") as clock:
            clock.now.return_value = datetime(2026, 11, 1)
            first = self.retain(project_id="project_a")
            second = self.retain(project_id="project_b")
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.storage.get_memory(first["id"])["project_id"], "project_a")

    def test_upsert_cannot_move_existing_memory_across_project_or_bank(self):
        original = self.retain()
        for changes in ({"project_id": "project_b"}, {"bank_id": "other"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.storage.upsert_memory({**original, **changes, "content": "replacement"})
            self.assertEqual(self.storage.get_memory(original["id"])["content"], original["content"])

    def test_consolidation_never_merges_different_banks_or_projects(self):
        for project, bank in (("project_a", "architecture"), ("project_b", "architecture"),
                              ("project_a", "qa_guidelines")):
            self.retain(project_id=project, bank_id=bank, memory_type="EXPERIENCE", tags=["same_tag"])
        result = self.engine.consolidate_memories()
        self.assertEqual(result["consolidated_models_created"], 0)
        self.assertEqual(len(self.storage.list_memories()), 3)

    def test_consolidation_skips_deleted_modified_or_invalidated_sources(self):
        for mutation in ("delete", "modify", "invalidate"):
            with self.subTest(mutation=mutation):
                sources = self.consolidation_pair()
                original = self.engine.retain

                def mutate_then_save(**kwargs):
                    if mutation == "delete":
                        self.storage.delete_memory(sources[0]["id"])
                    elif mutation == "modify":
                        self.storage.upsert_memory({**sources[0], "content": "new source content"})
                    else:
                        self.storage.invalidate_memory(sources[0]["id"], "no longer valid")
                    return original(**kwargs)

                with patch.object(self.engine, "retain", side_effect=mutate_then_save):
                    result = self.engine.consolidate_memories()
                self.assertEqual(result["consolidated_models_created"], 0)
                self.assertEqual(result["groups_skipped"], 1)
                current = self.storage.get_memory(sources[0]["id"])
                if mutation == "delete":
                    self.assertIsNone(current)
                elif mutation == "modify":
                    self.assertEqual(current["content"], "new source content")
                else:
                    self.assertFalse(current["is_active"])
                for source in sources:
                    self.storage.delete_memory(source["id"])

    def test_concurrent_consolidation_commits_only_one_model(self):
        sources = self.consolidation_pair()
        barrier = threading.Barrier(2)
        original = self.engine.retain

        def synchronize_save(**kwargs):
            barrier.wait(timeout=5)
            return original(**kwargs)

        with patch.object(self.engine, "retain", side_effect=synchronize_save):
            with ThreadPoolExecutor(max_workers=2) as workers:
                jobs = [workers.submit(self.engine.consolidate_memories) for _ in range(2)]
                results = [job.result(timeout=10) for job in jobs]
        self.assertEqual(sum(r["consolidated_models_created"] for r in results), 1)
        self.assertEqual(sum(r["groups_skipped"] for r in results), 1)
        active = self.storage.list_memories()
        self.assertEqual(len(active), 2)
        model = next(item for item in active if item["memory_type"] == "MENTAL_MODEL")
        rows = [self.storage.get_memory(source["id"]) for source in sources]
        promoted = [row for row in rows if not row["is_active"]]
        weakened = [row for row in rows if row["is_active"]]
        self.assertEqual(len(promoted), 1)
        self.assertEqual(len(weakened), 1)
        self.assertEqual(promoted[0]["consolidated_into"], model["id"])
        self.assertLess(float((weakened[0]["metadata"] or {}).get("intensity", 1)), 0.55)

    def test_consolidation_failure_rolls_back_model_and_all_source_updates(self):
        sources = self.consolidation_pair()
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER reject_consolidation BEFORE UPDATE ON agent_memories
                WHEN OLD.id = '%s'
                BEGIN SELECT RAISE(ABORT, 'simulated update failure'); END""" % sources[1]["id"])
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.consolidate_memories()
        self.assertEqual(len(self.storage.list_memories()), 2)
        for source in sources:
            self.assert_active(source, True)
            self.assertFalse(self.storage.get_memory(source["id"])["consolidated_into"])

    def seed_project_data(self, project_id):
        self.storage.save_project({"id": project_id, "name": project_id})
        memory = self.retain(project_id=project_id)
        self.storage.save_spec_items(project_id, [{
            "item_id": "REQ-01", "item_type": "REQ", "title": "private requirement",
        }])
        self.storage.save_spec_links(project_id, [{"from_id": "REQ-01", "to_id": "INV-01"}])
        self.storage.save_spec_references(project_id, 2, "docs/prd.md", [{"item_id": "REQ-01"}])
        return memory

    def test_deletion_clears_scoped_data_and_fts_but_preserves_other_projects(self):
        removed = self.seed_project_data("project_a")
        protected = self.seed_project_data("project_b")
        shared = self.retain(project_id="")
        self.assertTrue(self.storage.delete_project("project_a")["deleted"])
        with self.storage._get_conn() as conn:
            for table in PROJECT_SCOPED_TABLES:
                self.assertEqual(conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE project_id = ?", ("project_a",),
                ).fetchone()[0], 0, table)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM agent_memories_fts WHERE id = ?", (removed["id"],),
            ).fetchone())
        self.assert_active(protected, True)
        self.assert_active(shared, True)

    def test_deleted_project_rejects_late_writes_and_id_reuse_after_restart(self):
        stale_memory = self.seed_project_data("project_a")
        stale_project = self.storage.get_project("project_a")
        self.storage.delete_project("project_a")
        restarted = ProjectStorage(self.storage.db_path, self.storage.json_path)
        for action in (
            lambda: restarted.save_project(stale_project),
            lambda: restarted.upsert_memory(stale_memory),
            lambda: restarted.save_spec_items("project_a", [{"item_id": "REQ-02", "item_type": "REQ"}]),
            lambda: restarted.save_spec_links("project_a", [{"from_id": "REQ-01", "to_id": "INV-01"}]),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                action()
        self.assertEqual(restarted.reserve_project_id("project_a", self.temp.name), "project_a_2")
        self.assertIsNone(restarted.get_project("project_a"))

    def test_failed_deletion_rolls_back_data_and_tombstone(self):
        memory = self.seed_project_data("project_a")
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER reject_project_delete BEFORE DELETE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated delete failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.storage.delete_project("project_a")
        self.assert_active(memory, True)
        self.assertIsNotNone(self.storage.get_project("project_a"))
        with self.storage._get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM deleted_projects").fetchone()[0], 0)

    def test_all_project_tables_reject_late_insertions(self):
        self.storage.save_project({"id": "deleted"})
        self.storage.delete_project("deleted")
        for table in ("projects", *PROJECT_SCOPED_TABLES):
            with self.subTest(table=table), self.storage._get_conn() as conn:
                values = {}
                for column in conn.execute(f"PRAGMA table_info({table})"):
                    if column["name"] == "project_id" or (table == "projects" and column["name"] == "id"):
                        values[column["name"]] = "deleted"
                    elif column["pk"] and column["type"] == "INTEGER":
                        continue
                    elif column["name"] == "id":
                        values["id"] = "late_id"
                    elif column["notnull"] and column["dflt_value"] is None:
                        values[column["name"]] = 0 if column["type"] in {"INTEGER", "REAL"} else "late"
                with self.assertRaisesRegex(sqlite3.IntegrityError, "Project has been deleted"):
                    conn.execute(
                        f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",
                        list(values.values()),
                    )

    def test_legacy_orphaned_memory_prevents_project_id_reuse(self):
        self.retain(project_id="orphan")
        self.assertEqual(self.storage.reserve_project_id("orphan", self.temp.name), "orphan_2")


if __name__ == "__main__":
    unittest.main()
