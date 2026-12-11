---
name: osai-business-impact
description: Translate evidence from an authorized AI-system assessment or an OSAI AI-300 synthetic scenario into cautious, business-readable impact analysis, including decisions, downstream consumers, scale, financial, regulatory, and remediation considerations.
---

# OSAI business impact

1. State the observed behavior and decision or action the AI system can influence. Separate the confirmed result from a plausible downstream consequence.
2. Choose at least two relevant impact questions: `decisions`, `consumers`, `scale`, `financial`, `regulatory`, `remediation`. Explain why each matters for the specific scenario.
3. Link consequences to dependencies and evidence. Do not fabricate monetary amounts, production access, compliance penalties, or incidents. Use 'possible impact' for unverified outcomes.
4. Identify a proportionate prevention or detection control, and state what additional facts a reviewer would need to make the claim credible.
5. Write concise findings understandable to engineers and stakeholders. No disclosure of secrets or target-specific information in reusable skill files.

For structured evaluation, use the JSON response contract in `osai/evaluations/module-01/README.md`. Human review is required for substantive impact assessments; a schema-valid response is not proof of correctness.
