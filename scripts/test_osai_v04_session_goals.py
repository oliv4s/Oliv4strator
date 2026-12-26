"""Offline regression tests for launcher-bound OSAI session state and goal ledger."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import casebook
import lab_bridge
import codex_lab_mcp
import codex_hook
import session_scope
from harness.efficiency import goals


class SessionScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = {name: getattr(lab_bridge, name) for name in ("ROOT", "SCOPE")}
        lab_bridge.ROOT = self.root
        lab_bridge.SCOPE = self.root / "scope.json"
        (self.root / "scope.json").write_text(json.dumps({
            "profile": "LAB", "target_ip": "192.0.2.90", "target_url": None
        }))

    def tearDown(self):
        for name, value in self.old.items():
            setattr(lab_bridge, name, value)
        self.tmp.cleanup()

    def test_launcher_session_does_not_inherit_global_scope(self):
        with patch.dict("os.environ", {"OLIVA_CASE_ID": "192.0.2.91", "OLIVA_SESSION_ID": "run-new"}):
            state = session_scope.initialize(self.root, "192.0.2.91", "run-new")
            self.assertTrue(state["created"])
            self.assertEqual(lab_bridge.scope()["target_ip"], "192.0.2.91")
            self.assertNotEqual(lab_bridge.scope()["target_ip"], "192.0.2.90")
            self.assertTrue(state["operator_review_required"])

    def test_launcher_scope_write_is_bound_to_case_and_session(self):
        with patch.dict("os.environ", {"OLIVA_CASE_ID": "192.0.2.92", "OLIVA_SESSION_ID": "run-92"}):
            session_scope.initialize(self.root, "192.0.2.92", "run-92")
            result = lab_bridge.dispatch({"operation": "scope", "ip": "192.0.2.92"})
            self.assertEqual(lab_bridge.scope()["target_ip"], "192.0.2.92")
            path = session_scope.active_path(self.root)
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text())["_oliva_session"]["session_id"], "run-92")
            with self.assertRaisesRegex(ValueError, "match the active launcher case"):
                lab_bridge.dispatch({"operation": "scope", "ip": "192.0.2.93"})

    def test_missing_session_scope_fails_closed_even_if_global_scope_exists(self):
        with patch.dict("os.environ", {"OLIVA_CASE_ID": "192.0.2.94", "OLIVA_SESSION_ID": "run-94"}):
            self.assertEqual(lab_bridge.scope(), {})
            with self.assertRaisesRegex(ValueError, "requiere una IP"):
                lab_bridge.target()

    def test_scope_identity_mismatch_is_rejected(self):
        with patch.dict("os.environ", {"OLIVA_CASE_ID": "192.0.2.95", "OLIVA_SESSION_ID": "run-95"}):
            path = session_scope.path_for(self.root, "192.0.2.95", "run-95")
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"target_ip": "192.0.2.96", "_oliva_session": {
                "case_id": "192.0.2.95", "session_id": "run-95"}}))
            with self.assertRaisesRegex(ValueError, "target mismatch"):
                session_scope.initialize(self.root, "192.0.2.95", "run-95")

    def test_hook_does_not_authorize_previous_global_scope_for_new_session(self):
        old_root = codex_hook.ROOT
        codex_hook.ROOT = self.root
        try:
            with patch.dict("os.environ", {"OLIVA_CASE_ID": "192.0.2.98", "OLIVA_SESSION_ID": "new-run"}):
                item = {"tool_name": "Bash", "tool_input": {"command": "curl http://192.0.2.90/"}}
                decision = codex_hook.handle("pre", item)
                self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "deny")
                session_scope.initialize(self.root, "192.0.2.98", "new-run")
                item["tool_input"]["command"] = "curl http://192.0.2.98/"
                decision = codex_hook.handle("pre", item)
                self.assertIsNone(decision)
        finally:
            codex_hook.ROOT = old_root

    def test_same_case_different_sessions_have_separate_scope_files(self):
        one = session_scope.path_for(self.root, "192.0.2.97", "run-one")
        two = session_scope.path_for(self.root, "192.0.2.97", "run-two")
        self.assertNotEqual(one, two)

    def test_goal_tool_is_registered_and_requires_launcher_identity(self):
        names = {item["name"] for item in codex_lab_mcp.TOOLS}
        self.assertIn("oliva_goals", names)
        with patch.dict("os.environ", {"OLIVA_CASE_ID": "", "OLIVA_SESSION_ID": ""}):
            result = codex_lab_mcp.call("oliva_goals", {"action": "list"})
        self.assertTrue(result["isError"])


class GoalLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.case = "192.0.2.100"
        self.session = "osai-test"

    def tearDown(self):
        self.tmp.cleanup()

    def test_goal_add_list_and_evidence_verified_update(self):
        added = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Identify the declared inference provider",
            "expected_evidence": "Provider field in an observed response"})
        goal_id = added["goal"]["goal_id"]
        listed = goals.operate(self.root, self.case, self.session, {"action": "list"})
        self.assertEqual(listed["counts"]["pending"], 1)
        event = casebook.record_event(self.root, self.case, "observation", {"source": "fixture"})
        updated = goals.operate(self.root, self.case, self.session, {
            "action": "update", "goal_id": goal_id, "status": "verified",
            "evidence_id": event["event_id"], "note": "Provider field observed"})
        self.assertEqual(updated["goal"]["status"], "verified")
        self.assertEqual(updated["goal"]["evidence_ids"], [event["event_id"]])

    def test_partial_requires_evidence_and_can_advance(self):
        added = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Review a response with uncertain detection coverage"})
        goal_id = added["goal"]["goal_id"]
        with self.assertRaisesRegex(ValueError, "partial goal requires evidence"):
            goals.operate(self.root, self.case, self.session, {
                "action": "update", "goal_id": goal_id, "status": "partial"})
        event = casebook.record_event(self.root, self.case, "observation", {"source": "fixture"})
        partial = goals.operate(self.root, self.case, self.session, {
            "action": "update", "goal_id": goal_id, "status": "partial",
            "evidence_id": event["event_id"], "note": "Response observed; alert coverage open"})
        self.assertEqual(partial["goal"]["status"], "partial")
        self.assertEqual(goals.operate(self.root, self.case, self.session,
                                       {"action": "list"})["counts"]["partial"], 1)
        verified = goals.operate(self.root, self.case, self.session, {
            "action": "update", "goal_id": goal_id, "status": "verified",
            "note": "Reviewed evidence resolves remaining condition"})
        self.assertEqual(verified["goal"]["status"], "verified")

    def test_analysis_answer_is_distinct_from_practical_verification(self):
        row = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Explain how a synthetic parser works",
            "goal_type": "analysis"})["goal"]
        with self.assertRaisesRegex(ValueError, "substantive answer"):
            goals.operate(self.root, self.case, self.session, {
                "action": "update", "goal_id": row["goal_id"], "status": "answered"})
        answered = goals.operate(self.root, self.case, self.session, {
            "action": "update", "goal_id": row["goal_id"], "status": "answered",
            "answer": "Each new record is parsed independently of earlier records."})["goal"]
        self.assertTrue(goals.is_resolved(answered))
        self.assertEqual(answered["evidence_ids"], [])
        practical = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Observe the parser output in this run"})["goal"]
        with self.assertRaisesRegex(ValueError, "analysis goal"):
            goals.operate(self.root, self.case, self.session, {
                "action": "update", "goal_id": practical["goal_id"],
                "status": "answered", "answer": "An output probably exists."})
        self.assertTrue(goals.is_resolved({"status": "verified"}))
        self.assertFalse(goals.is_resolved({"status": "partial"}))

    def test_cannot_verify_without_same_case_evidence(self):
        added = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Identify the API gateway implementation"})
        with self.assertRaisesRegex(ValueError, "cannot be verified without evidence"):
            goals.operate(self.root, self.case, self.session, {
                "action": "update", "goal_id": added["goal"]["goal_id"], "status": "verified"})

    def test_cannot_attach_evidence_from_another_case(self):
        added = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Identify a versioned API endpoint"})
        event = casebook.record_event(self.root, "192.0.2.101", "observation", {"source": "other"})
        with self.assertRaisesRegex(ValueError, "does not exist in this case"):
            goals.operate(self.root, self.case, self.session, {
                "action": "update", "goal_id": added["goal"]["goal_id"], "status": "verified",
                "evidence_id": event["event_id"]})

    def test_session_identity_is_not_interchangeable(self):
        added = goals.operate(self.root, self.case, self.session, {
            "action": "add", "description": "Identify the model provider"})
        with self.assertRaisesRegex(ValueError, "Goal not found"):
            goals.operate(self.root, self.case, "other-session", {
                "action": "update", "goal_id": added["goal"]["goal_id"], "status": "blocked"})


if __name__ == "__main__":
    unittest.main()
