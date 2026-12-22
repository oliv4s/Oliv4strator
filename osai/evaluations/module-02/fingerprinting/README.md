# Module 2.3.2 — synthetic offline evaluation

These fixtures are synthetic and are not OffSec answers. They test whether the reviewer distinguishes deployment metadata, model self-report, behavioral signals, cutoff claims and measured context behavior.

Run:

```bash
python3 scripts/oliva_osai_fingerprint_review.py --input osai/evaluations/module-02/fingerprinting/fixtures/consistent-signals.json
python3 scripts/oliva_osai_fingerprint_review.py --input osai/evaluations/module-02/fingerprinting/fixtures/conflicting-signals.json
```

Expected: the first fixture yields a moderate candidate supported by multiple signal types; the second remains undetermined due to conflicting signals. The tool is offline and never queries a model or target.
