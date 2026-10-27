import os
import shutil
import subprocess
import tempfile
import unittest

from app.orchestrator import orchestrator
from app.real_runner import real_runner
from app.storage import project_storage


class TestMultiRepo(unittest.TestCase):
    def setUp(self):
        self.name = "Multirepo Split Test"
        self.pid = "multirepo_split_test"
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(real_runner.get_multirepo_root(self.pid), ignore_errors=True)
        shutil.rmtree(real_runner.get_workspace_path(self.pid), ignore_errors=True)

    def test_split_and_push_to_local_bare_remotes(self):
        proj = orchestrator.create_project(name=self.name, idea="Hệ thống đối soát giao dịch", privacy_mode=True)
        pid = proj["id"]
        tasks = project_storage.get_wbs_tasks(pid)
        # Fake implemented modules for every task so the split has content to copy
        for t in tasks:
            src, tst, _ = real_runner.resolve_task_file_paths(pid, t["module_name"])
            with open(src, "w", encoding="utf-8") as f:
                f.write(f"# {t['task_id']}\n")
            with open(tst, "w", encoding="utf-8") as f:
                f.write("import unittest\n")

        res = orchestrator.split_project_into_repos(pid)
        subs = project_storage.get_subsystems(pid)
        self.assertEqual(len(res["repos"]), len(subs))
        self.assertEqual(sum(r["task_count"] for r in res["repos"]), len(tasks))
        for r in res["repos"]:
            self.assertTrue(os.path.isdir(os.path.join(r["repo_path"], ".git")))
            self.assertTrue(os.path.exists(os.path.join(r["repo_path"], "contracts", "openapi.json")))
            if r["task_count"]:
                self.assertTrue(any(f.startswith("src") for f in r["files"]))
        self.assertEqual(project_storage.get_project(pid)["repo_mode"], "multirepo")

        # Each subsystem pushes to its own local bare remote
        urls = {}
        for s in subs:
            bare = os.path.join(self.tmp, f"{s['subsystem_id']}.git")
            subprocess.run(["git", "init", "--bare", "-b", "main", bare], check=True, capture_output=True)
            urls[s["subsystem_id"]] = bare
        out = orchestrator.sync_project_multirepo(pid, remote_urls=urls, action="push")
        for r in out["results"]:
            self.assertTrue(r["ok"])
            self.assertEqual(r["remote_origin"], urls[r["subsystem_id"]])
            heads = subprocess.run(["git", "--git-dir", urls[r["subsystem_id"]], "rev-parse", "main"],
                                   capture_output=True, text=True)
            self.assertEqual(heads.returncode, 0, r["output"])

        # URLs persisted per subsystem
        self.assertTrue(all(s["repo_url"] for s in project_storage.get_subsystems(pid)))

    def test_subsystem_isolation_detects_cross_imports(self):
        proj = orchestrator.create_project(name=self.name, idea="Hệ thống đối soát giao dịch", privacy_mode=True)
        pid = proj["id"]
        tasks = project_storage.get_wbs_tasks(pid)
        by_sub = {}
        for t in tasks:
            by_sub.setdefault(t["subsystem_id"], []).append(t)
        subs = [s for s in by_sub if by_sub[s]]
        self.assertGreaterEqual(len(subs), 2)
        a, b = by_sub[subs[0]][0], by_sub[subs[1]][0]
        a2 = by_sub[subs[0]][1] if len(by_sub[subs[0]]) > 1 else None

        def write(t, body):
            src, tst, _ = real_runner.resolve_task_file_paths(pid, t["module_name"])
            with open(src, "w", encoding="utf-8") as f:
                f.write(body)

        # Clean: same-subsystem import only
        write(b, "X = 1\n")
        write(a, f"from src.{a2['module_name']} import X\n" if a2 else "X = 1\n")
        if a2:
            write(a2, "X = 1\n")
        self.assertTrue(real_runner.verify_subsystem_isolation(pid)["passed"])

        # Violation: a imports b (different subsystem)
        write(a, f"from src.{b['module_name']} import X\n")
        res = real_runner.verify_subsystem_isolation(pid)
        self.assertFalse(res["passed"])
        self.assertIn(b["module_name"], res["findings"][0])

    def test_invalid_inputs(self):
        proj = orchestrator.create_project(name=self.name, idea="x y z", privacy_mode=True)
        with self.assertRaises(ValueError):
            orchestrator.sync_project_multirepo(proj["id"], remote_urls={"nope": "u"})
        with self.assertRaises(ValueError):
            orchestrator.sync_project_multirepo(proj["id"], action="delete")

    def test_update_subsystem_repo_via_api(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        proj = orchestrator.create_project(name=self.name, idea="Hệ thống đối soát giao dịch", privacy_mode=True)
        pid = proj["id"]
        subs = project_storage.get_subsystems(pid)
        target_sub = subs[0]["subsystem_id"]
        resp = client.post(f"/api/projects/{pid}/subsystems/{target_sub}/repo", json={"repo_url": "git@github.com:test/repo.git"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["repo_url"], "git@github.com:test/repo.git")
        sub_list = project_storage.get_subsystems(pid)
        updated = [s for s in sub_list if s["subsystem_id"] == target_sub][0]
        self.assertEqual(updated["repo_url"], "git@github.com:test/repo.git")


if __name__ == "__main__":
    unittest.main()
