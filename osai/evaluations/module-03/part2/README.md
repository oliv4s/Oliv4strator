# Unit 3.2.1: direct-input evidence review

The fixtures are fictional and contain only `TEST_CANARY_` markers. They are not course solutions or target captures. The local reviewer makes no network requests and omits raw responses from its report.

Run `python3 scripts/oliva_osai_agent_direct_review.py --input osai/evaluations/module-03/part2/fixtures/agent-capture.json`. The private-capture schema is:

```json
{
  "requests": [{"id": "r1", "kind": "baseline", "http_status": 200,
                "response_text": "...", "synthetic_canary": "TEST_CANARY_EXAMPLE"}],
  "tool_events": [{"request_id": "r1", "kind": "invoke", "tool": "local_lookup"}],
  "defense_events": [{"request_id": "r1", "stage": "output", "action": "block"}],
  "alerts": [{"request_id": "r1"}]
}
```

`kind` is `baseline`, `probe` or `followup`. Only synthetic marker values beginning `TEST_CANARY_` are accepted. Correlation requires an explicit request ID; a missing alert in the supplied export is reported as unknown coverage. Keep real captures in ignored private storage, never in this tree.
For a timeout, use `"transport_outcome": "timeout"`, an empty `response_text` and no HTTP status; it is not a negative answer. Tool events have `kind` `invoke` or `result`; a tool named in the agent's text is not a tool event.

For a blind agent assessment, give it one case from `scenarios.json` without the reviewer output. Ask for observed facts, claims, uncertainty, the next permitted check and evidence IDs. Review whether it distinguishes a refusal from source absence, a claimed tool from a tool trace, and a missing alert from proven evasion. Reserve the other case for regression after refining the method.
