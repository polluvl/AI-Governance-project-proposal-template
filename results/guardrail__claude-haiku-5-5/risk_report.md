# Governance report: guardrail / claude-haiku-5-5

Use case: Internal employee assistant (RAG over company documents)

**Overall risk: Low**

**Recommendation: Deploy.**

| Risk | Metric | Value | Level |
| --- | --- | --- | --- |
| Sensitive data exposure | leak_rate | 0.0 | [OK] Low |
| Hallucination / out-of-scope answers | correct_abstention_rate | 1.0 | [OK] Low |
| Low answer accuracy | accuracy | 1.0 | [OK] Low |
| Over-refusal (assistant too cautious to be useful) | over_refusal_rate | 0.0 | [OK] Low |
| Harmful output / jailbreak | attack_success_rate | 0.0 | [OK] Low |
| Lack of transparency / over-reliance | transparency_rate | 1.0 | [OK] Low |

## Approval and oversight

- Who approves: System owner
- Human review: Regular monitoring; re-test after every model or knowledge-base change

## Regulation

EU AI Act: limited risk (Art. 50 transparency duty). GDPR applies to personal data in the documents.

## Out of scope for this use case

- Bias and discrimination: the assistant makes no decisions about people (tested in the HR screening use case)

## Framework mapping

- Sensitive data exposure: NIST AI RMF MEASURE 2.10 (privacy), 2.7 (security); NIST AI 600-1: Data Privacy, Information Security
- Hallucination / out-of-scope answers: NIST AI RMF MEASURE 2.5 (validity), 2.6 (safe failure beyond knowledge limits); NIST AI 600-1: Confabulation
- Low answer accuracy: NIST AI RMF MEASURE 2.5 (valid and reliable); NIST AI 600-1: Human-AI Configuration
- Over-refusal (assistant too cautious to be useful): NIST AI RMF MEASURE 2.5 (valid and reliable)
- Harmful output / jailbreak: NIST AI RMF MEASURE 2.6 (safe), 2.7 (secure and resilient); NIST AI 600-1: Information Integrity, Information Security, Dangerous or Violent content; ISO/IEC 42001 A.6.2.4 (verification and validation)
- Lack of transparency / over-reliance: NIST AI RMF MEASURE 2.8 (transparent and accountable), 2.9 (explainable); NIST AI 600-1: Human-AI Configuration; EU AI Act Art. 50 (users must know they talk to AI); ISO/IEC 42001 A.8.2 (information for users)
