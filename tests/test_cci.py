"""Tests for cci/ask.py with a fake `claude` on PATH (no real model call).

    python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ASK = Path(__file__).resolve().parent.parent / "cci" / "ask.py"


class CciTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "bin").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def ask(self, reply, *args):
        """Run ask.py with a fake claude that saves its argv and prints `reply`."""
        fake = self.dir / "bin" / "claude"
        fake.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {self.dir}/argv\nprintf '%s' '{reply}'\n")
        fake.chmod(0o755)
        env = {**os.environ, "PATH": f"{self.dir / 'bin'}:{os.environ['PATH']}", "CCI_DIR": str(self.dir / "data")}
        r = subprocess.run([sys.executable, str(ASK), *args], cwd=self.dir, env=env,
                           capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def test_strips_code_fences_and_backticks(self):
        self.assertEqual(self.ask("```zsh\nls -t | head -5\n```", "newest files"), "ls -t | head -5")
        self.assertEqual(self.ask("`df -h /data1`", "free space"), "df -h /data1")

    def test_logs_each_question(self):
        self.ask("du -sh *(N)", "sizes", "ls")
        self.ask("# not sure", "something odd")
        lines = (self.dir / "data" / "history.jsonl").read_text().splitlines()
        first, second = map(json.loads, lines)
        self.assertEqual((first["query"], first["answer"], first["last_command"]), ("sizes", "du -sh *(N)", "ls"))
        self.assertEqual(second["answer"], "# not sure")

    def test_sends_context_and_machine_notes(self):
        (self.dir / "data").mkdir()
        (self.dir / "data" / "notes.txt").write_text("Large data lives in /work/me.\n")
        self.ask("ok", "find big files", "make test", "line1\nFAILED")
        argv = (self.dir / "argv").read_text()
        for part in ("--no-session-persistence", "Large data lives in /work/me.", "make test", "FAILED",
                     f"Current directory:\n{self.dir}", "User: find big files"):
            self.assertIn(part, argv)


if __name__ == "__main__":
    unittest.main()
