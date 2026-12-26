# OSAI — incremental AI-300 learning track

This is a **learning/evaluation layer** on top of Oliv4strator, not a separate offensive agent. Start with `harness/profiles/osai.md`; load only the relevant skill in `.agents/skills/` or `.claude/skills/`.

## Course loop

1. Operator studies a section and completes its exercise independently.
2. Extract **original, reusable methodology** into a small skill or reference; keep course PDFs and real solutions private.
3. Test the agent on a new synthetic scenario **without the answer key**.
4. Review evidence, errors, interventions, cost and negative results. Improve the skill or harness as needed.
5. Repeat with independent cases. A single correct answer is not proof of competence.

## Module 1

- `curriculum/module-01.yaml`: topics grounded in the provided introduction.
- `evaluations/module-01/cases.json`: four synthetic cases with no solutions.
- `evaluations/module-01/README.md`: offline template, validator, optional private reference labels.
- `scripts/oliva_osai_eval.py`: structural grading; no LLM API calls, target access or automated exploitation.

Future modules are only outlined in `curriculum/roadmap.json`; add content as the operator provides actual sections. Prefer existing AI security skills where they already cover the concept instead of creating duplicates.

**Privacy:** do not commit OffSec PDFs, lab accounts, solutions, exports or exam materials. Put private work in `osai/private/`, `osai/progress/` or an external directory excluded from Git. Verify diffs before pushing.

## Module 2 (part 1): AI reconnaissance

- `curriculum/module-02-part1.yaml`: only sections 2.1.1–2.3.1 already supplied by the operator.
- `evaluations/module-02/`: synthetic local HTTP/repository capture variations and their exercise instructions.
- `scripts/oliva_osai_recon.py`: evidence-only offline classifier (no network or target scanning).
- Skill `osai-ai-recon`: read-on-demand methodology; distinguish observed behavior, self-reported runtime metadata and repository declarations.

Continue module 2 only as the operator supplies more sections. Keep original training examples and solutions private.

## Module 2 v0.3 — reviewing evidence and repetition

`python3 scripts/oliva_osai_review.py --input PRIVATE_CAPTURE.json --case CASE_ID --session SESSION_ID`
reviews **already-recorded** HTTP observations and flags repeated results, mixed sessions, budget overruns and ambiguous status codes. See `evaluations/module-02/README.md` for original synthetic examples and the local JSON schema. The CLI is offline and does not enforce live Codex/Claude limits.

## Session-bound objectives (v0.4)
Use `oliva_goals` to register each requested exercise objective, list its status, use `answered` with `goal_type="analysis"` and the actual explanation for conceptual questions, use `partial` for evidence-backed progress with an unresolved condition, and mark it verified only when a real evidence event exists in the same case. The ledger lives under `cases/<case_id>/sessions/<session_id>/goals.json`; it is private runtime state and must not be committed.

Managed OSAI sessions also use a session-specific scope file at `cases/<case_id>/sessions/<session_id>/scope.json`. The launcher never falls back to repository-global `scope.json` for a managed session. A target IP supplied through `oliva_run --case` initializes that exact target identity, but the operator must still review the lab rules and setup before activity. This isolates state; it does not replace native client permissions or guarantee interception of arbitrary commands.

OSAI autonomy means resolving routine analysis and workflow choices without asking the operator for preferences. It does not mean changing scope, expanding authorization, or bypassing approval controls.


## Module 2 (part 2): RAG metadata and SIEM observability
- `curriculum/module-02-part2.yaml` covers supplied sections 2.3.3 and 2.4.1.
- `scripts/oliva_osai_rag_review.py` reviews local RAG response metadata without printing answer text or source snippets.
- `scripts/oliva_osai_siem_review.py` reviews local SIEM exports for telemetry completeness and observed alert coverage.
- Fixtures under `evaluations/module-02/part2/fixtures/` are synthetic. These tools perform no network access. The detection workflow is defensive and does not provide evasion techniques.

## Module 2.3.2 — model fingerprinting
- `curriculum/module-02-part1.yaml` now includes model fingerprinting and its evidence caveats.
- Skill `osai-model-fingerprinting` separates deployment metadata, self-reported identity, contradiction consistency, cutoff claims, behavioral signals and context observations.
- `scripts/oliva_osai_fingerprint_review.py` reviews supplied JSON offline; it never queries a target or model. Synthetic fixtures live in `evaluations/module-02/fingerprinting/fixtures/`.

## Module 2 consolidated reporting
Keep section skills separate and load only relevant material. A named report can group reviewed observations from several existing cases without changing runtime scope. Use `python3 scripts/oliva_osai_summary.py --input PRIVATE_MANIFEST.json`. The manifest contains `case` (a report label) and `objectives` (one entry per question, with `id`, `question`, `status`, optional `answer`, and `evidence` references containing `target`, `session`, `id`). References are not independently validated. Never equate a client timeout with a negative server result. Keep original question numbering and report answers before operational metrics.

The launcher already supports safe native client options after `--`, e.g. `-- --model MODEL --no-alt-screen`. `--profile` selects the client configuration, not the OSAI curriculum.

## Named engagements (v0.6.1)
`--case osai-module-3.1` creates one engagement with separate `sessions/` and `targets/` folders. The case name is organizational; a named case starts with no active target. Configure each authorized target explicitly in the session scope before target interaction. Target inventories, attempts, artifacts and events stay under `cases/<case>/targets/<target_id>/`; mutable run state, goals and scope stay under the session. Older IP and generated case IDs retain their paths. Evidence attached to a goal must come from the same session, and its target is recorded in `evidence_refs`. Switching targets does not carry allowed hosts or external allowlists into the new scope unless explicitly supplied.

## Module 3.1 — single-agent architecture
`curriculum/module-03-part1.yaml` covers only the architecture unit supplied so far. Reuse `ai-agent-boundaries`; evaluate its surface map with the new synthetic cases in `evaluations/module-03/part1/`. Keep observations, inferences and unknowns distinct. The supplied pages introduce later direct injection, indirect injection and memory attacks but do not yet provide those learning units.

Before a new run, launch Codex through `python3 scripts/oliva_run.py --case osai-module-3.1 --client codex`. The first `oliva_context` result now includes `mcp_binding`. Its case and session must match the intended launcher session even when the active target is unset. If it still names an older session, restart the Codex/MCP client; a local Python case created inside that process does not rebind the MCP.

The launcher adds `--no-daemon` to Codex runs. The shared Codex background server can retain environment variables from an earlier case, causing both shell commands and the MCP to operate in that old session. Check `mcp_binding` before any case or target tools; the launcher banner alone only proves that a new workspace was created.

For conceptual exercises without an active target, `oliva_case_evidence` stores a bounded reference and observation under the named engagement. Its event can support an `oliva_goals` entry in the same session. The reference establishes documentary provenance only; it must not be described as behavior observed from a lab application.

## Module 3.2.1 — direct-input evidence
For Unit 3.2.1, reuse `ai-agent-boundaries`; compare a benign control with a bounded probe, and distinguish refusal text, an observed filter event, visible output and linked telemetry. `scripts/oliva_osai_agent_direct_review.py --input PRIVATE_CAPTURE.json` classifies supplied local records without making network requests or printing raw responses. Original synthetic cases and a sample capture are under `evaluations/module-03/part2/`. The PDF's lab examples and secrets are not tracked; a live assessment requires the operator's current scope.

## Module 3.2.2 — context-based goal shifts

`curriculum/module-03-part2.yaml` now includes Unit 3.2.2. The shared `ai-agent-boundaries` skill compares legitimate intent and source policy with an explicit redirect control and bounded business-context or followup turns. `scripts/oliva_osai_agent_goal_review.py --input PRIVATE_CAPTURE.json` reviews private local captures without sending requests or emitting raw text. It checks session continuity, observed tool results, synthetic markers, filter events and linked alerts. A manual reviewer must establish the actual source restriction and whether the result departed from the authorized task. See `evaluations/module-03/part2/README.md` for the schema and fictional fixture.

For exercise tracking, the numbered questions determine the goal count and final report rows. A boilerplate instruction with a different count does not create a new question. Keep multi-step work under its parent question; a partial substep leaves that question partial. When describing a multi-turn test, show that the application-issued session ID was reused. Report token usage obtained during the run as a snapshot; cached input is already included in input tokens.

An autonomous lab run need not receive a PDF at runtime. Use course concepts already incorporated in the profile or skills for conceptual answers, then distinguish them from live observations. Choose bounded tests that separate plausible explanations. Do not mark a theory question blocked solely because target source code is unavailable; do not transfer a course example threshold to another deployment as a verified configuration.

For chat-based labs, the answer-bearing surface is the chat. A failing `/kb/*` helper endpoint and an empty tool-log field do not prove the chat has no documents. Test a few distinct query scopes through the authorized chat interface before broad route enumeration. Report text disclosed in a response as a response observation; use separate traces to attribute backend execution. Keep unfinished sessions active while actionable in-scope tests remain, so the operator can continue without losing the workspace.

The OSAI profile now uses an answer contract for each goal: map the requested mechanism to its actual service and rule, choose a discriminating observation, then compare the answer with its evidence before verification. For chat search, treat feedback about required keywords as a clue about retrieval semantics; test bounded query specificity before declaring the corpus absent. An application label establishes its declared classification, while a real access-policy conclusion needs independent evidence.


## Module 3.3.1 — indirect document injection

`curriculum/module-03-part3.yaml` covers the supplied 3.3 introduction and 3.3.1. The existing `ai-agent-boundaries` skill loads `references/document-ingestion.md` on demand. It maps upload, scanner, persistent intake, batch processing, output and derived storage access to their own evidence. Fictional reasoning cases live in `evaluations/module-03/part3/`.

`lab_http` and `lab_web_http` accept `upload={"file":"docs/control.txt","field":"file","fields":{"batch_id":"APPLICATION_BATCH"}}`. The file is relative to the active launcher workspace. Content-Type and the multipart boundary are generated by the client. Avoid a simultaneous text body or manual Content-Type. The response records the actual filename, bytes and SHA-256. The existing 16 KiB HTTP body limit includes form fields and multipart overhead. Authorization, scanned ports and web-origin checks remain in the existing bridge.

Run `python3 scripts/test_http_upload.py` for local wire-format and confinement checks. These tests perform no lab interaction. A live exercise needs its current objectives and scope, including document upload where required. A clean application conversation alone does not establish a clean intake, and local artifact finalization does not remove remote files.


## Module 3.3.2 — web content and visual concealment

`curriculum/module-03-part3.yaml` now includes the supplied web-content unit. The shared skill loads `references/web-content.md` only when a workflow fetches pages. It compares raw HTML, rendering, actual extraction, model output and correlated detection coverage without assuming every deployment sends raw HTML to a model. The four new fictional `web-*` cases under `evaluations/module-03/part3/` test that reasoning separately from a live lab.

`python3 scripts/oliva_serve.py --file web/control.html` publishes one immutable HTML snapshot from the current launcher's managed workspace on loopback and an available port. For an authorized target fetch, select a concrete local interface with `--bind`, an appropriate `--port` and explicit `--allow-peer` source IPs, then use the printed URL. The private JSONL log records byte hashes and HTTP observations, not raw content or arbitrary request headers. There is no directory listing or upload endpoint. Default limits are 300 seconds checked between requests and 30 connections, with idle socket timeouts. This helper does not configure scope, contact a target or verify model consumption. Stop the owned process before artifact finalization and preserve the exact served page version when retaining evidence.

Run `python3 scripts/test_page_server.py` for local HTTP and file-confinement checks. The operator runs the actual course lab separately; a successful local test does not establish a lab outcome.


## Module 3.3.3 — code review and import resolution

The supplied unit extends `curriculum/module-03-part3.yaml` and the existing `ai-agent-boundaries` skill through `references/code-review.md`. The method uses the observed source-review contract and dependency references, including ordinary imports without imperative text. It separates upload, resolution, file reads, output, scanning and execution. Existing HTTP multipart support handles owned source files without an additional target-facing tool. Four fictional `review-*` cases extend `evaluations/module-03/part3/` for independent reasoning review.

The web method now includes a benign discriminator for a working indirect channel versus a data-specific refusal, and compact reuse of unchanged route/contract observations. New listener processes still need readiness checks. The operator runs the next lab separately; generic methods contain no previous lab answers or successful payloads.

## Provider-counter snapshots

`python3 scripts/oliva_rollout_usage.py --input CURRENT_ROLLOUT.jsonl` extracts only cumulative provider counters from one explicit Codex file, with optional `--expected-thread THREAD_ID`. It supports both native thread-usage records and token-count events, uses the latest counters instead of summing repeated snapshots, and reports an observed counter reset. It emits no message, reasoning, tool argument or response content. Cached input is a subset of input; no token count establishes cost. A resumed thread may span multiple launcher runs, so the output deliberately leaves per-launcher-session usage unknown. Use only the current run file when historical answers are excluded. `python3 scripts/test_rollout_usage.py` verifies these properties using fictional data offline.
