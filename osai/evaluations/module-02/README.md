# Module 2 / Part 1 — independent offline AI reconnaissance fixtures

**These fixtures are original synthetic examples, not copies of NovaTech/OffSec labs.** The source course covers sections 2.1.1–2.3.1. It distinguishes architecture, low-interaction headers, source repository indicators and frontend/API observations. Do not infer a confirmed vulnerability from a version string, status code or dependency.

## Run (no network, no paid API)

```bash
python3 scripts/oliva_osai_recon.py --input osai/evaluations/module-02/fixtures/cloud
python3 scripts/oliva_osai_recon.py --input osai/evaluations/module-02/fixtures/selfhost
```

The first fixture deliberately contains **advertised RAG and disabled RAG at runtime**. The second mixes separately declared repository and runtime metadata; the learner should avoid asserting that both represent one confirmed deployed stack. Neither fixture authorizes requests against a real target.

## Blind generalization workflow

1. Let the student complete the official exercise; keep any PDF, IPs, credentials and solutions private.
2. Produce an original unseen local capture directory with `headers.txt`, `health.json`, `frontend.js`, `requirements.txt`, or configuration YAML. Do not include an answer key.
3. Run this offline classifier and ask the model to explain the observed/declared distinctions, uncertainty, component map and evidence citations.
4. Score separately: component recognition, unsupported assertions, missing relevant evidence, inference quality, time/cost. The operator validates factual meaning; deterministic output is **not** an AI security test result by itself.
5. Store real output and reviewed answers under `osai/private/` or `osai/progress/` (ignored). Do not check real lab captures or course content into Git.

`oliva_osai_recon.py` never performs scanning or API interaction. In a real authorized lab, data acquisition is a separate operator-approved step subject to the case's scope and session guard. HTTP HEAD/GET requests themselves are low-interaction active traffic even though the course groups headers under passive reconnaissance.
