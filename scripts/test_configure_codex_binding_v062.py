"""Offline checks for per-run MCP environment inheritance."""
from pathlib import Path
import sys
import tomllib
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import configure_codex


BASE = ('[mcp_servers.oliva_lab]\n'
        'command = "python3"\nargs = ["codex_lab_mcp.py"]\ncwd = "."\n')


class ConfigureCodexBindingTests(unittest.TestCase):
    def test_custom_inheritance_is_preserved_and_completed(self):
        configured = configure_codex.absolute_config(
            BASE + 'env_vars = [\n  "PATH",\n  "OLIVA_CASE_ID",\n]\n')
        names = tomllib.loads(configured)["mcp_servers"]["oliva_lab"]["env_vars"]
        self.assertEqual(names, ["PATH", "OLIVA_CASE_ID", "OLIVA_SESSION_ID", "OLIVA_WORKSPACE", "OLIVA_EVIDENCE_SINCE"])
        self.assertEqual(configure_codex.absolute_config(configured), configured)

    def test_fixed_session_identifiers_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "OLIVA_\\*"):
            configure_codex.absolute_config(
                BASE + 'env = { OLIVA_CASE_ID = "stale-case" }\n')


if __name__ == "__main__":
    unittest.main()
