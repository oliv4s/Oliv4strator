"""Offline regression for named engagements; no target interaction."""
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

# The production harness runs on Linux. Windows CI can exercise storage logic
# without claiming to validate POSIX advisory locking.
if sys.platform == "win32" and "fcntl" not in sys.modules:
    sys.modules["fcntl"] = types.SimpleNamespace(
        LOCK_EX=1, LOCK_NB=2, LOCK_UN=8, flock=lambda *_: None)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import casebook
import lab_bridge
import session_scope
from harness.efficiency import artifacts, goals, guard


def lab_scope(ip):
    return {"profile": "LAB", "engagement_mode": "lab_machine",
            "target_ip": ip, "target_url": None, "allowed_hosts": [],
            "external_allowlist": []}


class NamedCaseTests(unittest.TestCase):
    def test_case_names_and_legacy_ids(self):
        self.assertEqual(casebook.canonical_case_id("osai-module-3.1"), "osai-module-3.1")
        self.assertEqual(casebook.canonical_case_id("192.0.2.10"), "192.0.2.10")
        for invalid in ("../escape", "bad/name", "bad\\name", ".hidden", "999.999.999.999", ""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                casebook.canonical_case_id(invalid)

    def test_targets_and_evidence_are_isolated_under_one_case(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case, session = "osai-module-3.1", "run-test-1"
            with patch.dict(os.environ, {"OLIVA_CASE_ID": case, "OLIVA_SESSION_ID": session}):
                created = session_scope.initialize(root, case, session)
                self.assertEqual(created["scope"], {})
                self.assertEqual(guard.scope_status(root, case, session)["status"], "not_configured")
                session_scope.write(root, lab_scope("192.0.2.10"))
                self.assertEqual(guard.scope_status(root, case, session)["status"], "matched")
                first = casebook.record_event(root, "192.0.2.10", "observation", {"result": "first"})
                session_scope.write(root, lab_scope("192.0.2.11"))
                second = casebook.record_event(root, "192.0.2.11", "observation", {"result": "second"})
                self.assertTrue((root / "cases" / case / "targets" / "192.0.2.10" / "events" /
                                 (first["event_id"] + ".json")).is_file())
                self.assertTrue((root / "cases" / case / "targets" / "192.0.2.11" / "events" /
                                 (second["event_id"] + ".json")).is_file())
                self.assertEqual(casebook.event_ids(root, case), {first["event_id"], second["event_id"]})
                goal = goals.operate(root, case, session, {
                    "action": "add", "description": "Identify the observed agent component",
                    "target_id": "192.0.2.10"})["goal"]
                with self.assertRaisesRegex(ValueError, "another target"):
                    goals.operate(root, case, session, {
                        "action": "update", "goal_id": goal["goal_id"], "status": "verified",
                        "evidence_id": second["event_id"]})
                updated = goals.operate(root, case, session, {
                    "action": "update", "goal_id": goal["goal_id"], "status": "verified",
                    "evidence_id": first["event_id"]})["goal"]
                self.assertEqual(updated["evidence_refs"][0]["target"], "192.0.2.10")
                self.assertEqual(updated["evidence_refs"][0]["session"], session)
            with patch.dict(os.environ, {"OLIVA_CASE_ID": case, "OLIVA_SESSION_ID": "run-test-2"}):
                session_scope.initialize(root, case, "run-test-2")
                workspace = Path(artifacts.prepare(root, case, "run-test-2")["workspace"])
                (workspace / "proof.txt").write_text("synthetic proof", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "another session"):
                    artifacts.register(root, case, "run-test-2", "proof.txt", "retain",
                                       [first["event_id"]], "Synthetic")
                other = goals.operate(root, case, "run-test-2", {
                    "action": "add", "description": "Identify the observed agent component"})["goal"]
                with self.assertRaisesRegex(ValueError, "another session"):
                    goals.operate(root, case, "run-test-2", {
                        "action": "update", "goal_id": other["goal_id"], "status": "verified",
                        "evidence_id": first["event_id"]})

    def test_legacy_ip_still_binds_scope_to_case(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {"OLIVA_CASE_ID": "192.0.2.10", "OLIVA_SESSION_ID": "run-old"}):
                session_scope.initialize(root, "192.0.2.10", "run-old")
                with self.assertRaises(ValueError):
                    session_scope.write(root, lab_scope("192.0.2.11"))

    def test_same_ip_in_two_engagements_does_not_share_events(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {"OLIVA_CASE_ID": "engagement-one", "OLIVA_SESSION_ID": "run-one"}):
                first = casebook.record_event(root, "192.0.2.10", "observation", {"note": "one"})
            with patch.dict(os.environ, {"OLIVA_CASE_ID": "engagement-two", "OLIVA_SESSION_ID": "run-two"}):
                second = casebook.record_event(root, "192.0.2.10", "observation", {"note": "two"})
            self.assertEqual(casebook.event_ids(root, "engagement-one"), {first["event_id"]})
            self.assertEqual(casebook.event_ids(root, "engagement-two"), {second["event_id"]})

    def test_lab_bridge_switch_keeps_target_inventory_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case, session = "osai-module-3.1", "run-switch"
            with patch.dict(os.environ, {"OLIVA_CASE_ID": case, "OLIVA_SESSION_ID": session}), \
                    patch.object(lab_bridge, "ROOT", root), \
                    patch.object(lab_bridge, "RUNS", root / "runs"), \
                    patch.object(lab_bridge, "ATTEMPTS", root / "memory" / "attempts.jsonl"):
                session_scope.initialize(root, case, session)
                lab_bridge.set_scope({"ip": "192.0.2.10", "allowed_hosts": ["first.example"]})
                lab_bridge.set_scope({"ip": "192.0.2.11"})
                self.assertEqual(session_scope.read(root)["allowed_hosts"], [])
                self.assertTrue((root / "cases" / case / "sessions" / session / "runs" / "services.json").is_file())
                self.assertFalse((root / "runs" / "services.json").exists())
                self.assertEqual(lab_bridge.active_artifacts_dir(),
                                 root / "cases" / case / "targets" / "192.0.2.11" / "artifacts")
                self.assertTrue((root / "cases" / case / "targets" / "192.0.2.10" / "services.json").is_file())
                self.assertTrue((root / "cases" / case / "targets" / "192.0.2.11" / "scope.json").is_file())


if __name__ == "__main__":
    unittest.main()
