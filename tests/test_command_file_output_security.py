import io
import subprocess
import sys
import tempfile
import unittest

from app.command_runner import CommandOutputLimitExceeded, run_bounded_command


class CommandFileOutputSecurityTests(unittest.TestCase):
    def command(self, code):
        return [sys.executable, "-I", "-c", code]

    def test_binary_stdout_is_streamed_to_file_with_independent_stderr_budget(self):
        with tempfile.TemporaryFile("w+b") as output:
            result = run_bounded_command(
                self.command("import os; os.write(1, bytes(range(256))*4); os.write(2, b'notice')"),
                stdout_file=output, max_stdout_bytes=2048, max_output_bytes=16, timeout=5,
            )
            output.seek(0)
            self.assertEqual(output.read(), bytes(range(256)) * 4)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr, b"notice")
        self.assertEqual(result.returncode, 0)

    def test_file_output_never_exceeds_limit_and_producer_is_terminated(self):
        with tempfile.TemporaryFile("w+b") as output:
            with self.assertRaises(CommandOutputLimitExceeded):
                run_bounded_command(
                    self.command("import os\nwhile True: os.write(1, b'x'*65536)"),
                    stdout_file=output, max_stdout_bytes=1024, timeout=5,
                )
            output.seek(0)
            self.assertEqual(output.read(), b"x" * 1024)

    def test_exact_limit_succeeds(self):
        with tempfile.TemporaryFile("w+b") as output:
            result = run_bounded_command(
                self.command("import os; os.write(1, b'x'*1024)"),
                stdout_file=output, max_stdout_bytes=1024, timeout=5,
            )
            self.assertEqual(result.returncode, 0)

    def test_stderr_still_terminates_command_when_stdout_goes_to_file(self):
        with tempfile.TemporaryFile("w+b") as output:
            with self.assertRaises(CommandOutputLimitExceeded):
                run_bounded_command(
                    self.command("import os; os.write(2, b'x'*1024)"),
                    stdout_file=output, max_stdout_bytes=2048, max_output_bytes=16, timeout=5,
                )

    def test_timeout_still_applies_with_file_output(self):
        with tempfile.TemporaryFile("w+b") as output:
            with self.assertRaises(subprocess.TimeoutExpired):
                run_bounded_command(
                    self.command("import time; time.sleep(10)"), stdout_file=output, timeout=0.1,
                )

    def test_file_output_limits_and_sink_are_validated_before_launch(self):
        with tempfile.TemporaryFile("w+b") as output:
            for limit in (0, -1, True, 1.5, 150_000_001):
                with self.subTest(limit=limit), self.assertRaises(ValueError):
                    run_bounded_command(self.command("raise RuntimeError()"),
                                        stdout_file=output, max_stdout_bytes=limit)
        with self.assertRaises(ValueError):
            run_bounded_command(self.command("raise RuntimeError()"), max_stdout_bytes=1024)
        with self.assertRaises((ValueError, io.UnsupportedOperation)):
            run_bounded_command(self.command("raise RuntimeError()"), stdout_file=io.BytesIO())

    def test_file_write_error_cannot_be_reported_as_success(self):
        with tempfile.TemporaryFile("w+b") as output:
            class FailingSink:
                def writable(self):
                    return True

                def fileno(self):
                    return output.fileno()

                def write(self, chunk):
                    raise OSError("simulated disk failure")

            with self.assertRaisesRegex(RuntimeError, "safely capture"):
                run_bounded_command(self.command("print('data')"), stdout_file=FailingSink(), timeout=5)

    def test_regular_capture_and_exit_code_checks_keep_working(self):
        result = run_bounded_command(self.command("print('captured')"), text=True, check=True, timeout=5)
        self.assertEqual(result.stdout, "captured\n")
        with self.assertRaises(subprocess.CalledProcessError):
            run_bounded_command(self.command("raise SystemExit(2)"), check=True, timeout=5)


if __name__ == "__main__":
    unittest.main()
