"""Offline regression for case-level documentary evidence and goal linkage."""
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

if sys.platform == "win32" and "fcntl" not in sys.modules:
    sys.modules["fcntl"] = types.SimpleNamespace(
        LOCK_EX=1, LOCK_NB=2, LOCK_UN=8, flock=lambda *_: None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import casebook
import codex_lab_mcp
import oliva_mcp_catalog
from harness.efficiency import artifacts, goals, guard


class CaseEvidenceTests(unittest.TestCase):
    def test_mcp_evidence_links_to_named_case_goal_without_lab_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case, session = "osai-module-3.1", "run-synthetic"
            env = {"OLIVA_CASE_ID": case, "OLIVA_SESSION_ID": session,
                   "OLIVA_MCP_PROFILE": "all"}
            with patch.dict(os.environ, env), \
                 patch.object(codex_lab_mcp, "__file__", str(root / "codex_lab_mcp.py")):
                artifacts.prepare(root, case, session)
                guard.initialize(root, case, session)
                reply = codex_lab_mcp.call("oliva_case_evidence", {
                    "source_type": "public_reference",
                    "reference": "https://example.org/agent-paper",
                    "observation": "The source describes an observation after each tool action.",
                    "limitation": "No lab application was queried.",
                })
                self.assertFalse(reply["isError"])
                item = json.loads(reply["content"][0]["text"])
                event = json.loads(casebook.event_file(root, case, item["evidence_id"]).read_text())
                self.assertEqual(event["target_id"], case)
                self.assertIsNone(event["target_ip"])
                self.assertEqual(event["session_id"], session)
                self.assertEqual(event["detail"]["evidence_scope"], "case")
                goal = goals.operate(root, case, session, {
                    "action": "add", "description": "Explain the ReAct observation step"})["goal"]
                linked = goals.operate(root, case, session, {
                    "action": "update", "goal_id": goal["goal_id"], "status": "verified",
                    "evidence_id": item["evidence_id"]})["goal"]
                self.assertEqual(linked["evidence_refs"][0]["session"], session)
                self.assertEqual(guard.review(root, case, session)["verified_evidence_count"], 1)

    def test_evidence_cannot_cross_launcher_case(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {"OLIVA_CASE_ID": "another-case",
                                      "OLIVA_SESSION_ID": "run-synthetic"}):
                from harness.efficiency import case_evidence
                with self.assertRaisesRegex(ValueError, "active launcher"):
                    case_evidence.record(root, "osai-module-3.1", "run-synthetic", {
                        "source_type": "public_reference", "reference": "https://example.org/paper",
                        "observation": "The source describes a conceptual agent pattern."})
            self.assertFalse((root / "cases" / "osai-module-3.1").exists())

    def test_tool_is_visible_without_active_profile(self):
        visible = oliva_mcp_catalog.visible(codex_lab_mcp.TOOLS, profile="LAB")
        self.assertIn("oliva_case_evidence", {item["name"] for item in visible})
        self.assertEqual(oliva_mcp_catalog.canonical_name("oliva_case_evidence"),
                         "oliva_case_evidence")


if __name__ == "__main__":
    unittest.main()
