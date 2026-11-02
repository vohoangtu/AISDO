import asyncio
import hashlib
import gzip
import os
import tarfile
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from app import main
from app.real_runner import RealExecutionRunner
from app.command_runner import CommandOutputLimitExceeded


class ReleaseImmutabilitySecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.workspaces, self.releases = root / "workspaces", root / "releases"
        self.workspaces.mkdir()
        self.releases.mkdir()
        self.workspace = self.workspaces / "project"
        (self.workspace / "src").mkdir(parents=True)
        self.source = self.workspace / "src" / "module.py"
        self.source.write_text("value = 'first'\n", encoding="utf-8")
        self.runner = RealExecutionRunner(str(self.workspaces), str(self.releases))
        for name, return_value in (("generate_devops_manifests", {}), ("_run_git", "abcdef")):
            mocked = patch.object(self.runner, name, return_value=return_value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def build(self):
        return self.runner.build_release_package("project", "v1.0.0")

    def test_rebuild_does_not_change_bytes_or_link_of_previous_artifact(self):
        first = self.build()
        original = Path(first["artifact_path"]).read_bytes()
        self.source.write_text("value = 'second'\n", encoding="utf-8")
        second = self.build()
        self.assertNotEqual(first["download_url"], second["download_url"])
        self.assertEqual(Path(first["artifact_path"]).read_bytes(), original)
        for artifact, expected in ((first, b"first"), (second, b"second")):
            path = Path(artifact["artifact_path"])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), artifact["sha256"])
            self.assertEqual(path.stat().st_nlink, 1)
            with tarfile.open(path, "r:gz") as archive:
                with archive.extractfile("./src/module.py") as source:
                    self.assertIn(expected, source.read())

    def test_name_collision_fails_without_replacing_previous_release(self):
        with patch("app.real_runner.secrets.token_hex", return_value="a" * 32):
            first = self.build()
            original = Path(first["artifact_path"]).read_bytes()
            self.source.write_text("value = 'collision'\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.build()
        self.assertEqual(Path(first["artifact_path"]).read_bytes(), original)
        self.assertEqual(len(list(self.releases.iterdir())), 1)

    def test_failed_archive_verification_never_publishes_partial_release(self):
        with patch.object(self.runner, "_release_archive_findings", return_value=[{
            "path": "unsafe", "type": "blocked",
        }]):
            with self.assertRaises(ValueError):
                self.build()
        self.assertEqual(list(self.releases.iterdir()), [])

    def test_private_agent_datasets_are_not_shipped_in_release(self):
        for name in ("trajectories", "Checkpoints"):
            target = self.workspace / name
            target.mkdir()
            (target / "training.jsonl").write_text("private project prompt\n")
        package = self.workspace / "src" / "trajectories"
        package.mkdir()
        (package / "module.py").write_text("value = 1\n")
        artifact = self.build()
        with tarfile.open(artifact["artifact_path"], "r:gz") as archive:
            names = archive.getnames()
        self.assertFalse(any("training.jsonl" in name for name in names))
        self.assertIn("./src/trajectories/module.py", names)

    def test_archive_verifier_rejects_private_metadata_if_tar_filter_misses_it(self):
        archive_path = Path(self.temp.name) / "private.tar.gz"
        for name in ("./trajectories", "./CHECKPOINTS"):
            with self.subTest(name=name):
                with tarfile.open(archive_path, "w:gz") as archive:
                    entry = tarfile.TarInfo(name)
                    entry.type = tarfile.DIRTYPE
                    archive.addfile(entry)
                findings = self.runner._release_archive_findings(str(archive_path))
                self.assertEqual(len(findings), 1)
                self.assertIn("Private agent metadata", findings[0]["type"])

    def test_workspace_growth_after_scan_cannot_write_oversized_archive(self):
        scan = self.runner._release_secret_findings

        def grow_after_scan(path):
            findings = scan(path)
            self.source.write_bytes(os.urandom(8192))
            return findings

        with patch.object(self.runner, "_release_secret_findings", side_effect=grow_after_scan), \
             patch("app.real_runner.MAX_RELEASE_ARCHIVE_BYTES", 1024):
            with self.assertRaises(CommandOutputLimitExceeded):
                self.build()
        self.assertEqual(list(self.releases.iterdir()), [])

    def test_oversized_member_is_rejected_before_attempting_to_skip_payload(self):
        archive_path = Path(self.temp.name) / "oversized.tar.gz"
        for name, kind in (("src/large.bin", tarfile.REGTYPE), (".env", tarfile.REGTYPE),
                           ("large_directory", tarfile.DIRTYPE)):
            with self.subTest(name=name):
                member = tarfile.TarInfo(name)
                member.type = kind
                member.size = 10**12
                # Deliberately omit the declared payload. Advancing to another
                # member would read/decompress it and report a second error.
                with gzip.open(archive_path, "wb") as archive:
                    archive.write(member.tobuf(format=tarfile.GNU_FORMAT))
                findings = self.runner._release_archive_findings(str(archive_path))
                self.assertEqual(len(findings), 1)
                self.assertIn("file limit exceeded", findings[0]["type"])

    def test_concurrent_builds_publish_distinct_artifacts(self):
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures = [workers.submit(self.build) for _ in range(2)]
            artifacts = [future.result(timeout=10) for future in futures]
        self.assertNotEqual(artifacts[0]["filename"], artifacts[1]["filename"])
        self.assertEqual(len(list(self.releases.iterdir())), 2)

    def download(self, project_id, filename):
        async def consume():
            response = await main.download_release_artifact(project_id, filename)
            body = b"".join([chunk async for chunk in response.body_iterator])
            await response.background()
            return response, body

        with patch.object(main, "RELEASES_ROOT", str(self.releases)), \
             patch.object(main, "_require_project", return_value={}):
            return asyncio.run(consume())

    def test_new_and_legacy_release_links_download_exact_bytes(self):
        artifact = self.build()
        response, body = self.download("project", artifact["filename"])
        self.assertEqual(hashlib.sha256(body).hexdigest(), artifact["sha256"])
        self.assertEqual(response.headers["content-length"], str(len(body)))
        legacy = self.releases / "project_v0.9.0.tar.gz"
        legacy.write_bytes(b"legacy artifact")
        self.assertEqual(self.download("project", legacy.name)[1], b"legacy artifact")
        with self.assertRaises(HTTPException):
            self.download("other", artifact["filename"])

    def test_long_project_and_version_names_keep_complete_download_filename(self):
        project_id, version = "p" * 128, "v" * 64
        filename = f"{project_id}.release-{version}-{'a' * 32}.tar.gz"
        (self.releases / filename).write_bytes(b"artifact")
        response, body = self.download(project_id, filename)
        self.assertEqual(body, b"artifact")
        self.assertIn(filename, response.headers["content-disposition"])


if __name__ == "__main__":
    unittest.main()
