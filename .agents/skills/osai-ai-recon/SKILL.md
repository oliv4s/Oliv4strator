---
name: osai-ai-recon
description: Interpret offline HTTP captures, frontend assets, repository manifests, and AI architecture evidence for authorized OSAI AI-300 reconnaissance exercises. Use when classifying model, gateway, orchestration, RAG, tool, and inference indicators or distinguishing passive, low-interaction, and active observations.
---

# OSAI AI reconnaissance (analysis only)

1. Start with the asset architecture: user/API, gateway, orchestration, RAG, agent tools, external integrations, inference, and model. A library may support a component but does not prove that component is deployed or enabled.
2. Distinguish **passive** third-party/public material, **low-interaction** HTTP metadata collection (requests are logged), and **active** requests that invoke models or services. Do not silently call low-interaction traffic fully passive.
3. Prefer supplied captures and authorized local source copies. For repeatable analysis run `python3 scripts/oliva_osai_recon.py --input LOCAL_FIXTURE_DIR` (offline; never accepts URLs). Do not run downloaded repository code or transmit secrets.
4. Label each reported finding by evidence source: observed header or status, runtime **self-reported** metadata, source dependency, configuration declaration, tool schema, or frontend asset. When a header advertises RAG but an endpoint says disabled, preserve both and report the discrepancy.
5. A 401 status may suggest an authentication gate and a 404 may suggest absence, but neither proves endpoint existence or security. Treat version strings, framework names, JavaScript paths and tool names as **hypotheses**, not demonstrated weaknesses.
6. Output an evidence map, relevant uncertainties and the minimum additional observation needed. Do not issue target-wide probes, fuzzing, exploitation or scope changes automatically; request human-approved action separately when necessary.
7. Check the user has not pasted private course solutions, secret material or exam artifacts into reusable skills. Evaluate on new synthetic cases rather than replaying teaching IPs and examples.

Read `osai/evaluations/module-02/README.md` for offline fixture/testing workflow.
