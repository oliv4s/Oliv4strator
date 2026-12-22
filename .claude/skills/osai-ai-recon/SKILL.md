---
name: osai-ai-recon
description: Review authorized OSAI AI-300 architecture and reconnaissance evidence, including HTTP methods/status, frontend attributes, repo configuration and scope/budget audits. Use when mapping AI components and explaining observations with verifiable local provenance without replaying course solutions.
---

# OSAI AI recon — evidence-first

1. Confirm the current **case, session, target, allowed ports and scope** before any live interaction. Never merge observations from a previous session or infer approval from a prompt or a target IP.
2. Prefer already-supplied local captures. Run `python3 scripts/oliva_osai_recon.py --input LOCAL_DIR` to classify headers, HTML/JS, JSON, manifests and YAML **offline**. Only open previously authorized repository copies; do not execute their contents.
3. For HTTP logs, preserve **target, port, HTTP method, relative path, status, timestamp and evidence ID**. Different methods on one path are distinct observations. Do not equate 401 with confirmed endpoint functionality, nor 404 with proof a backend does not exist. Cross-check gateway-wide status behavior and authentication uncertainty.
4. Review the *recorded* request budget using `python3 scripts/oliva_osai_review.py --input PRIVATE_CAPTURE.json --case CASE_ID --session SESSION_ID`. Its default output is compact; save a full report with `--output PRIVATE_REPORT.json`. This **audits existing observations only**: it cannot intercept or stop native Codex/Claude commands, and does not grant authorization.
5. Keep declarations distinct from runtime observation: SDK dependencies, frontend attributes, model/version banners, guardrails and tool schemas suggest architectures; none proves enabled services or a vulnerability. Preserve contradictory evidence (e.g. advertised RAG vs disabled metadata).
6. Build a compact objective ledger from the exercise questions. Resolve routine technical choices autonomously: inspect supplied evidence, select an equivalent CLI path where available, and choose the next permitted observation based on the remaining uncertainty. Do not ask the operator to choose ports, tools, ordering, or CLI vs GUI when the task and recorded scope are sufficient.
7. Form a small decision table: **question → existing evidence → uncertainty → minimally necessary next observation → scope/approval status**. Prefer information already collected; do not cycle through three identical results. When progress stalls, checkpoint and pivot to another already-permitted information source. Ask the operator only if an essential scope fact or additional authorization is missing.
8. A requested query budget is a hard boundary for what may be attempted, not an informal target. If requests exceed the authorized number/rate, report the discrepancy and stop further interaction until the operator explicitly reviews it. Do not treat a reference to a wordlist as a blanket change to that limit.
9. Prefer authorized CLI and bounded summaries over GUI and repeated full outputs. Keep evidence paths and hashes; do not echo cookies, tokens, credentials or sensitive content into public reports or skills.
10. Keep OffSec examples, private lab answers and real endpoint discoveries out of the reusable skill. Validate with new synthetic offline cases; repeated success on a known exercise is *regression evidence*, not blind generalization.

See `osai/evaluations/module-02/README.md` for offline fixtures and capture format.
