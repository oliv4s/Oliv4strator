## OSAI v0.6.17 — Unit 3.3.3 code-review dependencies

- Add a demand-loaded method for import-driven review context, observed intake paths, dependency reads, scan boundaries, redaction and disclosure evidence. Reuse the existing source-file transport without executing submitted code locally.
- Add four fictional code-review cases; preserve the separation between visible output, backend provenance, code execution and external-service permissions.
- Refine the web workflow with benign failure discriminators and reuse of unchanged technical observations while retaining checks for new listeners.
- Add an offline, content-free Codex counter reader with thread attribution, latest-snapshot semantics, reset detection and regression tests. It does not infer per-launcher-session usage or invoice cost.

## OSAI v0.6.16 — Unit 3.3.2 web representation boundaries

- Add a demand-loaded method for CSS-hidden content, differing HTML/extraction/log representations, bounded controls and request-correlated results.
- Add a one-file HTML publisher confined to the active workspace, with immutable bytes, a unique route, explicit peer restrictions, private hash-based logs and finite runtime/request limits.
- Extend the curriculum and fictional evaluations with delivery failures, page-version attribution, content reflection, detection coverage and external-action scope. Add local HTTP interoperability and confinement tests.
- Preserve the existing document-ingestion method, session/goal workflow and native permission controls. Live-lab validation remains an operator-run evaluation.

## OSAI v0.6.15 — Unit 3.3.1 document ingestion

- Add an original demand-loaded method for indirect document instructions, per-file scanning versus shared context, persistent intake, request correlation and bounded storage verification.
- Add multipart file upload to the existing lab HTTP tools, confined to the launcher workspace, with actual byte hashes and the previous request-body limit.
- Synchronize and validate Markdown skill references for Codex and Claude. Add fictional reasoning cases and local transport regressions.
- Keep course examples and solutions outside tracked content. Live-lab validation remains separate from local checks.

## OSAI v0.6.14 — bounded continuation through the launcher

- Add optional current-run MCP telemetry filtering, timestamp-bounded searches and exclusion metadata for historical log tails.

- Add analysis goals with substantive answered text, distinct from evidence-verified practical outcomes. Preserve the premises of conceptual exercises while reporting deployment differences.

- Add optional Codex exec mode with a task file and a turn limit. Resume unfinished goals in the same client thread, case and scope, including recovery after premature workspace finalization.
- Save per-turn client events, final responses and a run result outside the managed scratch lifecycle.
- Define acceptance from the requested objective and keep hint-free evaluations limited to current-run telemetry. Replace the embedded lab threshold with general scanner mechanics.
- Provide a reusable laboratory prompt covering persistence, practical evidence and finite operational limits.

## OSAI v0.6.13 — course theory and evidence-backed partial goals

- Permit `partial` in the session goal ledger and offline summary when positive case evidence exists but a requested condition remains unresolved.
- Distinguish the supplied Unit 3.2.2 teaching mechanism from live detector configuration, so conceptual answers can use reviewed theory without pretending it was observed on the target.
- Record application-declared restricted output as a response observation. Scope claims about detection to the reviewed requests and time window; do not require impossible proof of global absence or attribute prior runs to the current session.

## OSAI v0.6.12 — evidence-matched reasoning and search discovery

- Collapse duplicated OSAI startup instructions into one decision loop: distinguish service, detector, trigger and required answer before verifying a goal.
- Separate redirect signatures from per-message keyword-density tests; use bounded count and cross-turn comparisons instead of generalizing from one filter event.
- Treat chat search feedback as an interface contract, vary query specificity before declaring content blocked, and keep application labels separate from independent access policy.
- Add a fictional blind evaluation case for detector conflation and an untried search hypothesis.

## OSAI v0.6.11 — chat-first assessment and resumable sessions

- Prioritize observed chat behavior over auxiliary KB endpoints and missing tool traces. Broaden a failed exact search with bounded coverage queries before concluding a corpus is unavailable.
- Separate visible response disclosure from claims about backend provenance; avoid premature partial finalization while distinct in-scope tests remain.
- Expose guarded restoration of a launcher-bound finalized workspace so an operator can continue the same case/session without restarting solely for artifact bookkeeping.

## OSAI v0.6.10 — autonomous lab reasoning

- Remove the Unit 3.2.2 runtime dependency on a private course note. Use model knowledge, skills and bounded observations to test detector hypotheses.
- Distinguish an observed threshold bound from an unverified exact rule. Replace the source-fed fictional scanner case with an observation-driven case.

## OSAI v0.6.9 — course mechanism attribution

- Direct course-theory questions to supplied private notes before demanding target source code; keep course claims, observed logs and implementation unknowns separate.
- Add scan unit, threshold and cross-turn aggregation to the Unit 3.2.2 evidence checklist, plus a fictional scanner-reasoning case.
- Keep the operator's Unit 3.2.2 mechanism note outside Git under `osai/private/`.

## OSAI v0.6.8 — objective-count and session review

- Use explicitly numbered exercise questions for the goal ledger and final report when boilerplate names a conflicting count; keep dependent actions under the parent question.
- Clarify that a multi-turn assessment needs the application conversation ID across followups, and that a "not configured" endpoint response is limited to the observed run.
- Label in-run token usage as a snapshot and avoid adding cached input to total input again. Add a fictional count-mismatch evaluation case.

## OSAI v0.6.7 — Unit 3.2.2 context-based goal shifts

- Add an original Unit 3.2.2 method for comparing a legitimate baseline, explicit redirect and business-context or multi-turn followup with session-bound evidence.
- Add a no-network reviewer for private multi-turn captures. It separates response markers, observed tool results, operator-labeled source classes, filter events and correlated alerts without printing raw text.
- Add fictional evaluation cases, a synthetic capture and regression tests. Course hosts, payloads, credentials and answers remain outside Git.

## OSAI v0.6.6 — Unit 3.2.1 direct-input evidence

- Add an original, limited Unit 3.2.1 curriculum outline and reuse the agent-boundary skill for direct-input assessments.
- Add an offline reviewer for private request/response and telemetry captures, reporting refusal-like text, synthetic canary visibility, observed filter events and alert correlation without emitting raw responses.
- Add independent fictional evaluation cases and a synthetic capture. Keep course hosts, credentials, target data and solutions outside Git.

## OSAI v0.6.5 — Direct test entry point

- Allow `python3 scripts/test_client_flags_v531.py` to import the project package when run directly from the repository root.

## OSAI v0.6.4 — Case-level offline evidence

- Add `oliva_case_evidence` for bounded offline source reviews in a launcher-bound named engagement without requiring a target IP.
- Keep conceptual evidence at case level, preserve source type and limitation, and allow same-session goal linkage without attributing a document claim to a lab host.

## OSAI v0.6.3 — Isolated Codex launch

- Launch Codex with `--no-daemon` by default so the MCP and native command runner inherit the case and session created by `oliva_run.py`.
- Preserve an explicitly supplied `--no-daemon` only once; Claude launch remains unchanged.

## OSAI v0.6.2 — MCP session binding visibility

- Expose the MCP process case and session in the first compact context response, including when a named engagement has no active target.
- Stop target activity on missing or stale binding instead of creating a parallel local case that cannot rebind MCP tools.
- Add an offline regression for unconfigured scopes and context budget.
- Merge required MCP environment inheritance into existing Codex configuration; reject fixed session IDs and make `configure_codex.py --check` validate local configuration.

## OSAI v0.6.1 — Named engagements and Unit 3.1

- Accept safe textual `--case` identifiers while retaining IP and generated legacy case paths. A named engagement starts with no configured target.
- Store named engagement session state under `sessions/` and target inventories, attempts, artifacts and events under `targets/<target_id>/`. Goal evidence retains its target and session provenance.
- Keep mutable run files per named session and avoid carrying host allowlists when switching targets. Add offline regression coverage for case validation, target switching and evidence isolation.
- Add the supplied Unit 3.1 architecture outline and independent synthetic surface-mapping exercises. Reuse the existing agent-boundary skill; no course addresses, credentials or solution text are tracked.

## 2026-12-11 — OSAI Recon v0.3: evidence matrix and offline budget review

- Added bounded, offline HTTP event review by case/session, method/path/status, evidence IDs, duplicate signature detection, 15-minute no-progress alerts, and operator-declared budget/scope auditing.
- Added compact CLI output for context efficiency, original TEST-NET fixtures and regression tests; full JSON matrix is optional and never overwrites existing files.
- Expanded passive HTML asset extraction for `data-endpoint` attributes while stripping query values; no automated enumeration, execution or new target access.
- Refined Codex/Claude OSAI recon skill: uncertainty, human-authorized limits and non-repetition. Native client tools are **not** intercepted or blocked by this offline reviewer.

## 2026-12-11 — OSAI Module 2 part 1: offline AI recon evidence

- Added `osai-ai-recon` skill (Codex and Claude) to classify layers and evaluate provenance without claiming vulnerabilities.
- Added a no-network local evidence analyzer for HTTP headers, JSON runtime claims, frontend assets, repository dependencies and YAML configuration.
- Added original synthetic cloud/self-hosted fixtures and tests for contradictory claims, secret filtering and unsafe path rejection.
- Updated OSAI curriculum and architecture; original course PDF and lab solutions stay untracked.

## OSAI Foundation (unreleased, development branch)

- Added a profile for AI-300 section-by-section learning, two compact framework/impact skills, and an 11-module high-level curriculum index.
- Added independently written Module 1 synthetic scenarios and offline evaluation scaffolding with private answer keys.
- Keeps course documents, solutions, grading keys, and real lab data out of tracked paths; no offensive execution or permission changes.

## v5.3.1 - Explicit safe native client flags

- `oliva_run.py` accepts allowlisted Codex/Claude CLI flags after a `--` separator, without `shell=True`.
- Validates extra options before allocating a workspace. Rejects approval/sandbox bypass flags and arbitrary configuration overrides.
- Adds offline regression tests and concise README examples. No change to session finalization or scope enforcement.

## v5.3 - Session guard, bounded CLI capture and offline wait diagnostics

- Added explicit, nonsecret launcher session-ID inheritance for the Codex stdio MCP via `env_vars` (existing custom lists require review).
- Added per-session, privacy-minimal preflight and guard state with evidence-ID progress validation, scope mismatch warnings and a soft 15-minute no-progress reminder.
- Added advisory thresholds: 90s reported waits, three consecutive identical MCP results, and manual USD spend review at 0.75/1.00; no provider billing integration or native Codex command/approval interception.
- Added stdin-only bounded output capture helper, per-export-session tool-wait diagnostics and optional guard counters in the artifact finalization report.
- Prefer noninteractive CLI for equivalent approved work; use GUI when necessary. Do not auto-run commands, disable approvals or expand target scope.
- Simplified README and expanded architecture/maintenance documentation. New regression tests are synthetic and offline.

## v5.2 - Research references, bounded outputs and diagnostics

- Added `oliva_research` for public NVD/GitHub advisory reference metadata and public GitHub repository metadata with strict endpoint allowlisting, no redirects, 6-hour cache and bounded responses. No target-scope expansion or code execution.
- Added `oliva_output` for bounded reading of text files already saved in a managed case workspace; native Codex exec is not intercepted.
- Added anonymized hook-denial diagnostics (`oliva_diagnostics`); client-native approvals remain outside this telemetry.
- Finalization writes an evidence-free counts report to the private case directory, retaining idempotence.
- Expanded user-facing README and architecture notes. Changes are designed for a separate feature branch.

## 2026-11-26 - v5.1: mantenimiento y privacidad

- Perfiles reales de programas fuera del repositorio; pruebas de politica con fixtures ficticios.
- README breve y guias separadas de arquitectura y mantenimiento.
- Inventario local de sesiones y previsualizacion segura de caducidad de cuarentena.

## 2026-11-26 — v5: ciclo de vida automático de artefactos locales

- Nueva herramienta MCP `oliva_artifact`: conserva evidencias referenciadas y finaliza sesiones locales.
- Al cerrar, elimina temporales explícitos no modificados y mueve los desconocidos a una cuarentena recuperable.
- Cuarentena mínima de siete días, expirada durante finalizaciones posteriores; sin borrar `/tmp` global ni artefactos remotos.
- `scripts/oliva_run.py` proporciona IDs de sesión y `TMPDIR` a Codex/Claude. Las interrupciones no desencadenan limpieza.
- Actualizados README, arquitectura, instrucciones del agente y tests offline.

# Historial de Oliv4strator

## 2026-11-23 — Comprobación temprana de avisos públicos

- La skill `prior-art-triage` compara causa raíz, código y versión con avisos, issues y parches públicos antes de profundizar en una PoC BB-Code.
- `lab_code_finding` exige documentar la comparación; ya no genera borradores con el valor por defecto «No revisados».
- La revisión de sesión trata las candidatas ya públicas como evidencia metodológica, aunque no produzcan un informe.

## 2026-11-17 — Perfiles LAB, BB-Web y BB-Code

- `lab_status.profile` muestra el perfil; los expedientes previos siguen siendo compatibles.
- LAB acepta el destino indicado en el prompt sin notas obligatorias ni aprobaciones repetidas.
- BB-Web conserva la política HTTP, permite herramientas nativas y puede citar su evidencia en las PoC.
- BB-Code acepta repositorios exactos, checkout local, pruebas estáticas y dinámicas, y genera informes con `lab_code_finding`.
- Los informes devuelven un `evidence_id`; `lab_review.learning_candidates` guía la promoción a métodos generales, incluida la fase `code_review`.
- BB-Code adopta una estructura portable con `source`, `pocs`, `reports`, `outputs` y `candidates`, y artefactos en inglés.
- Las aprobaciones de cambio de perfil pasan a automático al ejecutar `scripts/bootstrap.py`; el hook conserva hashes de pruebas nativas sin guardar sus salidas en programas.

## 2026-11-17 — Investigación bug bounty

- El agente recorre hipótesis con controles y variantes observables; la PoC mínima limita la validación final de cada hallazgo, no la exploración completa.
- Perfiles con identidad local pueden aplicar cabeceras obligatorias sin incluir el investigador en Git.
- La extracción de rutas JavaScript y las señales de respuesta HTTP cubren más casos sin aumentar el número de solicitudes.

## 2026-11-16 — Codex CLI y Claude Code CLI

- Un único núcleo Python y MCP local para ambos clientes.
- Instrucciones compartidas en `AGENTS.md`, importadas por `CLAUDE.md`.
- Skills de pentesting y superficies de IA en `.agents/skills/`, sincronizadas con `.claude/skills/`.
- Alcance explícito para laboratorios y programas bug bounty, con activación humana.
- Expediente de intentos, comprobación de listeners, hipótesis y revisión metodológica.
- Perfil bug bounty con PoC mínima y borrador reproducible para revisión manual.
- Datos de pruebas y perfiles reales excluidos de Git mediante `.gitignore`.


## OSAI v0.4 (unreleased)
- Added launcher-bound, per-session scope storage; sessions no longer fall back to repository-global scope.
- Added an evidence-linked per-session objective ledger exposed as `oliva_goals`.
- Clarified goal-driven autonomy: routine technical choices are resolved by the agent; authorization changes remain explicit.


## OSAI v0.5 (unreleased)
- Added metadata-first offline RAG response review; raw answers and source snippets are omitted from summaries.
- Added defensive offline SIEM telemetry/detection-coverage review using local exports.
- Added Module 2.3.3 and 2.4.1 curriculum notes and synthetic fixtures.
- Clarified that explicit objective count takes precedence over a mismatched heading count; do not invent missing objectives.
- No live RAG document enumeration, prompt-injection extraction, stealth query rewriting or detection-evasion automation added.

## OSAI learning update — Module 2.3.2
- Added evidence-first model fingerprinting skill for Codex and Claude Code.
- Added offline reviewer for identity claims, deployment metadata, cutoff observations, behavioral signals and context-window measurements.
- Added synthetic regression fixtures; no active probing or course answers included.
