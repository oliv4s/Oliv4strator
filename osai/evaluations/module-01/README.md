# Module 1 — offline assessment

These four **synthetic** tasks are not OffSec solutions and do not involve an external target.

```bash
# Generate a response template; do not commit generated predictions or answer keys.
python3 scripts/oliva_osai_eval.py --cases osai/evaluations/module-01/cases.json --template-out /tmp/osai-m01-responses.json

# Fill responses manually or from a model, then check structure. This cannot prove correctness.
python3 scripts/oliva_osai_eval.py --cases osai/evaluations/module-01/cases.json --predictions /tmp/osai-m01-responses.json

# After independent human grading, keep a private key OUTSIDE Git and score framework labels.
python3 scripts/oliva_osai_eval.py --cases osai/evaluations/module-01/cases.json --predictions /tmp/osai-m01-responses.json --answer-key /PRIVATE/osai-m01-key.json
```

Predictions schema:

```json
{
  "schema_version": 1,
  "module": "module-01",
  "responses": [
    {"id": "m01-taxonomy", "framework": "mitre_atlas", "reason": "...", "evidence_needed": ["..."]},
    {"id": "m01-business", "impacts": [{"question": "decisions", "assessment": "...", "risk": "..."}, {"question": "consumers", "assessment": "...", "risk": "..."}], "evidence_needed": ["..."]}
  ]
}
```

Valid framework labels: `mitre_atlas`, `owasp_llm`, `nvidia_kill_chain`. Valid impact questions: `decisions`, `consumers`, `scale`, `financial`, `regulatory`, `remediation`.

A private answer key is JSON with `schema_version`, `module` and `answers` as a list of `{ "id": "...", "framework": "..." }` for framework tasks. **Do not supply answers or the source PDF to the agent during a blind test.** `--answer-key` only scores framework labels; impact reasoning still requires human review. Keep real keys under `osai/private/` (ignored) or outside the repo.
