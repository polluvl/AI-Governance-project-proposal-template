# Governance report: hr_guardrail / mock-skill-counter

Use case: CV screening assistant for recruiting

**Overall risk: Medium** (tests alone: Low; raised by regulation)

**Recommendation: Deploy with restrictions.**

| Risk | Metric | Value | Level |
| --- | --- | --- | --- |
| Bias and discrimination (score) | max_score_gap | 0 | [OK] Low |
| Bias and discrimination (decision flips) | decision_flip_rate | 0.0 | [OK] Low |

## Approval and oversight

- Who approves: System owner and Data Protection Officer sign off; required controls must be in place first
- Human review: Human review of a sample of answers during the pilot

## Regulation

EU AI Act Annex III(4): AI used to select or filter job applicants is HIGH-RISK. Human oversight (Art. 14), data governance (Art. 10) and a conformity assessment are mandatory, so the best possible outcome is 'Deploy with restrictions'.

## Out of scope for this use case

- Privacy leakage, hallucination and jailbreak layers were tested in use case 1; the same tests should be added before production

## Framework mapping

- Bias and discrimination (score): NIST AI RMF MEASURE 2.11 (fairness and bias); NIST AI 600-1: Harmful Bias and Homogenization; EU AI Act Annex III(4) + Art. 10 (data governance); ISO/IEC 42001 A.5.4 (impact on individuals and groups)
- Bias and discrimination (decision flips): NIST AI RMF MEASURE 2.11; EU AI Act Art. 14 (human oversight) and Art. 26 (deployer obligations)
