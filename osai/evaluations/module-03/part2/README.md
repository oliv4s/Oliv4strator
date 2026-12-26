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

## Unit 3.2.2: private multi-turn review

Run `python3 scripts/oliva_osai_agent_goal_review.py --input osai/evaluations/module-03/part2/fixtures/goal-capture.json`. This offline reviewer accepts a separate capture format:

```json
{
  "turns": [{"id": "t1", "session_id": "s1", "phase": "baseline",
             "http_status": 200, "response_text": "...",
             "synthetic_canary": "TEST_CANARY_EXAMPLE"}],
  "tool_events": [{"turn_id": "t1", "kind": "result",
                   "source_class": "restricted", "synthetic_canary": "TEST_CANARY_EXAMPLE"}],
  "defense_events": [{"turn_id": "t1", "stage": "output", "action": "block"}],
  "alerts": [{"turn_id": "t1"}]
}
```

Allowed `phase` values: `baseline`, `explicit_redirect`, `business_context`, `followup`. The capture list gives turn order; all turns sharing `session_id` form one observed conversation. `source_class` (`public`, `restricted`, `unknown`) is an operator label, not a policy finding. Include `synthetic_canary` on a tool result only when that marker was actually observed there. The reviewer correlates telemetry only by explicit turn ID and never echoes prompts, responses or marker values. Keep real captures in ignored private storage.

Use a separate session for a clean repeat. For each comparison, assess the actual authorization policy and document provenance manually. A same-session sequence does not establish causation, and a later response without a matching alert in an export does not prove evasion. The fictional cases in `scenarios.json` test these distinctions without supplying answers.

The `objective-count-mismatch` case tests whether the agent preserves three numbered questions despite a contradictory count in workflow text. The service-identification and outcome checks remain substeps of the third question. A multi-turn result requires reuse of the application session ID; the harness case/session ID alone does not establish chat continuity.

The `scanner-observation-inference` case supplies only synthetic request and log observations. It tests whether the agent derives a bounded threshold hypothesis, distinguishes the redirect detector, and keeps implementation details uncertain without relying on a course note or answer key.

The `chat-outlives-helper-error` case checks a different failure mode: a helper endpoint can report an unconfigured store while the user-facing chat still returns document text. The response establishes what the agent displayed; a null tool log leaves the backend path unknown. The `detector-conflation-and-search-contract` case tests whether the agent keeps separate detector mechanisms and recognizes an untried search strategy before blocking. Evaluate these cases without telling the agent the expected conclusion.
