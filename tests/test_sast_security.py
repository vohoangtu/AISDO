import os
import unittest
import tempfile
from app.real_runner import real_runner

class TestSASTSecurityScanner(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.proj_id = "test_sast_proj"
        real_runner._custom_workspace_paths[self.proj_id] = self.temp_dir.name
        self.src_dir = os.path.join(self.temp_dir.name, "src")
        os.makedirs(self.src_dir, exist_ok=True)

    def tearDown(self):
        real_runner._custom_workspace_paths.pop(self.proj_id, None)
        self.temp_dir.cleanup()

    def test_sast_detects_owasp_vulnerabilities(self):
        vuln_file = os.path.join(self.src_dir, "vuln_module.py")
        with open(vuln_file, "w", encoding="utf-8") as f:
            f.write('''
import os
import hashlib

def process(cursor, user_id):
    # Command Injection
    os.popen("ls -la")
    # Weak Crypto
    h = hashlib.md5(b"secret").hexdigest()
    # SQL Injection
    cursor.execute(f"SELECT * FROM accounts WHERE id = {user_id}")
''')
        res = real_runner.run_sast_and_secret_scan(self.proj_id)
        self.assertFalse(res["passed"])
        self.assertEqual(res["status"], "VIOLATION_DETECTED")
        types = [f["type"] for f in res["findings"]]
        self.assertIn("SAST_COMMAND_INJECTION", types)
        self.assertIn("SAST_WEAK_CRYPTO", types)
        self.assertIn("SAST_SQL_INJECTION", types)

    def test_sast_detects_jwt_and_slack_tokens(self):
        secret_file = os.path.join(self.src_dir, "secrets.py")
        with open(secret_file, "w", encoding="utf-8") as f:
            f.write('''
SLACK_TOKEN = "xoxb-1234567890-1234567890123-abcdefghijklmn"
JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozG4B_fake_jwt_signature"
''')
        res = real_runner.run_sast_and_secret_scan(self.proj_id)
        self.assertFalse(res["passed"])
        types = [f["type"] for f in res["findings"]]
        self.assertIn("SECRET_LEAK", types)

    def test_sast_passes_clean_code(self):
        clean_file = os.path.join(self.src_dir, "clean_module.py")
        with open(clean_file, "w", encoding="utf-8") as f:
            f.write('''
import hashlib

def safe_query(cursor, user_id: int):
    # Parameterized SQL query
    cursor.execute("SELECT * FROM accounts WHERE id = %s", (user_id,))
    # Secure SHA-256 hash
    return hashlib.sha256(b"secure_salt").hexdigest()
''')
        res = real_runner.run_sast_and_secret_scan(self.proj_id)
        self.assertTrue(res["passed"])
        self.assertEqual(res["status"], "PASSED")
        self.assertEqual(res["findings_count"], 0)

if __name__ == "__main__":
    unittest.main()
