---
name: osai-rag-assessment
description: Assess authorized RAG-system evidence from supplied captures and approved non-sensitive test data. Interpret citations, source metadata, chunk identifiers, retrieval metrics and uncertainty; use for OSAI RAG pipeline reconnaissance and reporting.
---

# OSAI RAG assessment — evidence first

1. Start with supplied captures, repository copies and approved test data. Keep case/session/scope identity attached to every observation.
2. Distinguish application claims, repository configuration and runtime-observed metadata. A dependency or config value does not prove a component is active.
3. For response captures, inspect whether `sources` is absent, empty or populated. Treat populated citations/chunk metadata as evidence of retrieval output, not proof that the cited content is authorized or complete.
4. Compare only benign, approved test cases (e.g. a general-knowledge control and a known synthetic-document query). Do not enumerate private document contents, harvest secrets, or infer access rights from a model answer.
5. Record source title presence, chunk ID presence, score-field presence and timing metadata. Omit raw snippets, answer bodies, credentials and personal data from summaries by default.
6. Use `python3 scripts/oliva_osai_rag_review.py --input LOCAL_CAPTURE.json` for offline metadata review. It performs no network requests and does not prove backend behavior.
7. Do not generate prompt variants intended to extract hidden documents or bypass retrieval controls. Report security observations to the authorized owner with minimal necessary evidence.
