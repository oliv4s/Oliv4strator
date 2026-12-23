"""The compact context exposes MCP identity before any target interaction."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import oliva_context


class ContextBindingTests(unittest.TestCase):
    def test_named_case_binding_survives_unconfigured_scope(self):
        status = {"profile": "unconfigured", "engagement_mode": "unconfigured",
                  "scope": {}, "case": None}
        result = oliva_context.compact_status(
            status, 200, mcp_binding=("osai-module-3.1", "run-20261223T1113Z"))
        self.assertIsNone(result["case_id"])
        self.assertEqual(result["mcp_binding"], {
            "case_id": "osai-module-3.1", "session_id": "run-20261223T1113Z"})
        self.assertLessEqual(oliva_context.estimate_tokens(result), 200)

    def test_missing_binding_is_explicit(self):
        result = oliva_context.compact_status({}, mcp_binding=(None, None))
        self.assertEqual(result["mcp_binding"], {"case_id": None, "session_id": None})


if __name__ == "__main__":
    unittest.main()
