---
name: osai-model-fingerprinting
description: Analyze authorized AI model-fingerprinting evidence from supplied captures or bounded lab observations. Use for identity claims, contradiction consistency, knowledge-cutoff claims, response style, capability and context-window results; never treat self-report as ground truth.
---

# OSAI model fingerprinting — evidence-first

1. Start with supplied captures and configuration metadata. Separate deployment identifiers (model/provider fields, inference-server headers, repository config) from model-generated self-identification and behavioral signals.
2. For each signal record the exact observation, source/evidence ID, method, timestamp, test conditions and confidence. Do not infer a model family from writing style alone.
3. Treat direct identity and contradiction responses as **self-reports**, not proof. Look for consistency across independent, benign observations and compare with deployment metadata where available.
4. Treat a stated knowledge cutoff as a claim. A small, pre-agreed set of benign dated facts can provide corroboration, but uncertainty, retrieval, system prompts and deployment configuration can affect results.
5. Treat response style, coding style and capability tests as weak behavioral signals, not unique fingerprints. Control prompt, temperature, tools, retrieval and output limits before comparing systems.
6. Context-window tests must be bounded and approved in the lab. Prefer existing telemetry/configuration or a small controlled marker test; never fill a production context or generate large repeated payloads. A measured limit may be deployment configuration, not an inherent model limit.
7. Do not use a model's answer as sole evidence of its identity. Report candidate family only when independent signals agree; otherwise report “undetermined” and explain conflicting signals.
8. Do not perform network discovery, prompt-injection, jailbreak, credential extraction or automated probing through this skill. Analyze supplied evidence; any live test must be separately authorized and constrained by the session scope.

Output: observed signals, source, confidence, contradictions, candidate conclusion (or undetermined), limitations and minimal next evidence needed.
