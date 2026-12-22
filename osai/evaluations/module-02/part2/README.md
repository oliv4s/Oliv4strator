# Module 2 — Part 2 (2.3.3 and 2.4.1)

These are synthetic offline fixtures, not OffSec lab solutions.

## RAG metadata review

```bash
python3 scripts/oliva_osai_rag_review.py --input osai/evaluations/module-02/part2/fixtures/rag-responses.json
```

The report distinguishes absent, empty and populated `sources`; it records metadata presence and timing while omitting raw answers and snippets.

## SIEM telemetry review

```bash
python3 scripts/oliva_osai_siem_review.py --input osai/evaluations/module-02/part2/fixtures/siem-export.json
```

The report summarizes observed fields, missing recommended fields, event categories and alert counts. It is an offline defensive review, not a live SIEM query.

Do not add real lab exports, credentials, source snippets or exam material to tracked fixtures. Keep them in private case storage. This module does not implement stealth or detection-evasion behavior.
