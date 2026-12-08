"""Tests for statusline/ccline.py and `install.sh ccline`, with fake transcripts and a fake HOME.

    python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CCLINE = REPO / "statusline" / "ccline.py"


def iso(seconds_ago):
    t = datetime.fromtimestamp(time.time() - seconds_ago, timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"  # as Claude writes them


def request(seconds_ago, ttl="1h", source="repl_main_thread:outputStyle:Concise"):
    return json.dumps({"type": "api-request", "timestamp": iso(seconds_ago), "querySource": source,
                       "cacheControl": [{"path": ["system", 1], "value": {"type": "ephemeral", "ttl": ttl}}]},
                      separators=(",", ":"))


class CclineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.transcript = self.home / "session.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def line(self, *records, context=None):
        self.transcript.write_text("".join(r + "\n" for r in records))
        info = {"session_id": "s1", "transcript_path": str(self.transcript),
                "context_window": context or {"used_percentage": 7.6, "total_input_tokens": 70123,
                                              "context_window_size": 1000000}}
        env = {**os.environ, "HOME": str(self.home)}
        env.pop("CCLINE_DIR", None)
        r = subprocess.run([sys.executable, str(CCLINE)], input=json.dumps(info), env=env,
                           capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def test_warm_counts_down_from_last_main_request(self):
        out = self.line(request(3000), request(600), request(10, source="agent:custom"))
        self.assertTrue(out.startswith("ctx: 70k/1000k (7%) | "))
        self.assertIn("\033[32mcache: warm 50m left", out)  # the subagent request does not count

    def test_colors_and_cold(self):
        self.assertIn("\033[33mcache: warm 9m left", self.line(request(3060)))
        self.assertIn("\033[31mcache: warm 4m left", self.line(request(60, ttl="5m")))
        self.assertIn("cache: cold", self.line(request(3700)))

    def test_missing_or_odd_input_shows_ctx_only(self):
        self.assertEqual(self.line("{not json", context={"used_percentage": None}), "ctx: --")
        r = subprocess.run([sys.executable, str(CCLINE)], input="garbage", capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "ctx: --")

    def test_logs_each_new_send_once(self):
        self.line(request(600)); self.line(request(600))
        log = (self.home / ".local/share/ccline/cache.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertIn("session=s1", log[0])

    def test_reads_backwards_across_blocks(self):
        spec = importlib.util.spec_from_file_location("ccline", CCLINE)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        filler = json.dumps({"type": "assistant", "text": "x" * 300})
        self.transcript.write_text("\n".join([request(900), *[filler] * 50, request(100), *[filler] * 50]) + "\n")
        got = m.last_request(str(self.transcript), block=256)  # forces lines to be split between blocks
        self.assertEqual(got["timestamp"][:19], iso(100)[:19])

    def test_install_sets_status_line_and_keeps_other_settings(self):
        settings = self.home / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"theme": "dark", "statusLine": {"type": "command", "command": "old.sh"}}))
        env = {**os.environ, "HOME": str(self.home)}
        for _ in range(2):  # second run changes nothing
            subprocess.run([str(REPO / "install.sh"), "ccline"], env=env, capture_output=True, check=True)
        s = json.loads(settings.read_text())
        self.assertEqual(s["theme"], "dark")
        self.assertEqual(s["statusLine"]["command"], f'python3 "{CCLINE}"')
        self.assertEqual(json.loads((settings.parent / "settings.json.bak-ccline").read_text())["statusLine"]["command"], "old.sh")


if __name__ == "__main__":
    unittest.main()
