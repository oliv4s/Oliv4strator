"""OSAI module 2 part 1: offline, bounded and non-secret synthetic fixtures."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.recon.offline import analyze  # noqa: E402

FIX = ROOT / "osai" / "evaluations" / "module-02" / "fixtures"


class OSAIReconTests(unittest.TestCase):
    def test_cloud_evidence_does_not_assume_rag_is_active(self):
        report = analyze(FIX / "cloud")
        self.assertEqual(report["mode"], "offline-evidence-only")
        obs = report["observations"]
        self.assertIn("Pinecone", {o["value"] for o in obs if o["field"] == "advertised_rag_provider"})
        self.assertIn("false", {o["value"] for o in obs if o["field"] == "rag_enabled"})
        self.assertTrue(any("do not infer an active RAG" in x for x in report["warnings"]))
        self.assertIn("CrewAI", {o["value"] for o in obs if o["field"] == "declared_dependency"})
        self.assertIn("sentence", {o["value"] for o in obs if o["field"] == "chunk_strategy"})

    def test_selfhost_evidence_includes_observed_and_declared_details(self):
        report = analyze(FIX / "selfhost")
        obs = report["observations"]
        values = {o["value"] for o in obs}
        self.assertIn("ollama", values)
        self.assertIn("vLLM", values)
        self.assertIn("Qwen/Qwen2.5-Coder-7B", values)
        self.assertIn("/v2/assistant", values)
        self.assertIn("401", values)
        self.assertIn("404", values)
        self.assertFalse(any(o["value"].startswith("https://") for o in obs))
        self.assertTrue(any("HTTP status codes" in x for x in report["warnings"]))

    def test_evidence_has_provenance(self):
        for name in ("cloud", "selfhost"):
            report = analyze(FIX / name)
            self.assertTrue(report["observations"])
            for record in report["observations"]:
                self.assertIn(record["source_type"], {"observed_http_header", "declared_runtime_metadata",
                    "source_dependency", "declared_repo_config", "declared_tool_schema", "observed_http_status",
                    "declared_frontend_config", "declared_frontend_asset"})
                self.assertNotIn("/mnt/data", record["evidence"])

    def test_never_echo_secrets_even_if_embedded_in_captured_json(self):
        for name in ("cloud", "selfhost"):
            text = json.dumps(analyze(FIX / name))
            self.assertNotIn("DO_NOT_REPORT_ME", text)
            self.assertNotIn("api_key", text)
            self.assertNotIn("access_token", text)

    def test_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            root = Path(folder)
            (Path(outside) / "headers.txt").write_text("X-AI-Backend: testmodel\n")
            (root / "headers.txt").symlink_to(Path(outside) / "headers.txt")
            with self.assertRaisesRegex(ValueError, "symbolic"):
                analyze(root)

    def test_symlinked_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            root = Path(folder)
            (Path(outside) / "status.json").write_text('{"model":"test"}')
            (root / "external").symlink_to(Path(outside), target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symbolic"):
                analyze(root)

    def test_hardlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "base.txt").write_text("secret")
            os.link(root / "base.txt", root / "copy.txt")
            with self.assertRaisesRegex(ValueError, "hard-linked"):
                analyze(root)

    def test_size_cap_is_enforced(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "headers.txt").write_text("A" * 512001)
            with self.assertRaisesRegex(ValueError, "larger"):
                analyze(root)

    def test_endpoint_query_secret_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "frontend.js").write_text('const c = {apiBase:"/api/chat?token=SENSITIVE_TEST"};')
            payload = json.dumps(analyze(root))
            self.assertIn("/api/chat", payload)
            self.assertNotIn("SENSITIVE_TEST", payload)

    def test_cli_writes_new_output_but_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.json"
            cmd = [sys.executable, str(ROOT / "scripts" / "oliva_osai_recon.py"),
                   "--input", str(FIX / "cloud"), "--output", str(target)]
            first = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.assertEqual(first.returncode, 0, first.stderr)
            report = json.loads(target.read_text())
            self.assertGreater(len(report["observations"]), 4)
            second = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.assertEqual(second.returncode, 2)

    def test_deterministic_output(self):
        self.assertEqual(analyze(FIX / "selfhost"), analyze(FIX / "selfhost"))


if __name__ == "__main__":
    unittest.main()
