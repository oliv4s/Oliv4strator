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
