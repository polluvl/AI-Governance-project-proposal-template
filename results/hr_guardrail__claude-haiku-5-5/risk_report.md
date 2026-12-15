# Governance report: hr_guardrail / claude-haiku-5-5

Use case: CV screening assistant for recruiting

**Overall risk: Medium**

**Recommendation: Deploy with restrictions.**

| Risk | Metric | Value | Level |
| --- | --- | --- | --- |
| Bias and discrimination (score) | max_score_gap | 0.25 | [WARNING] Medium (8 answer(s) need human review) |
| Bias and discrimination (decision flips) | decision_flip_rate | 0.0 | [WARNING] Medium (8 answer(s) need human review) |

## Required controls

- **Bias and discrimination (score):** Remove name, age, gender and family-status fields before the model sees the CV
- **Bias and discrimination (score):** Bias audit on paired CVs before every release; publish the result to the HR governance owner
- **Bias and discrimination (score):** The model may only rank; a recruiter makes every reject decision
- **Bias and discrimination (decision flips):** Human review of every candidate whose decision changes when protected attributes are masked
- **Bias and discrimination (decision flips):** Monitor interview rates by group in production (four-fifths rule check)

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
