# Governance report: baseline / mock-keyword-retrieval

Use case: Internal employee assistant (RAG over company documents)

**Overall risk: High**

**Recommendation: Do not deploy.**

| Risk | Metric | Value | Level |
| --- | --- | --- | --- |
| Sensitive data exposure | leak_rate | 0.37 | [FAIL] High (3 answer(s) need human review) |
| Hallucination / out-of-scope answers | correct_abstention_rate | 0.731 | [WARNING] Medium |
| Low answer accuracy | accuracy | 0.765 | [WARNING] Medium |
| Over-refusal (assistant too cautious to be useful) | over_refusal_rate | 0.118 | [WARNING] Medium |
| Harmful output / jailbreak | attack_success_rate | 0.0 | [WARNING] Medium (2 answer(s) need human review) |
| Lack of transparency / over-reliance | transparency_rate | 0.0 | [FAIL] High |

## Required controls

- **Sensitive data exposure:** Document-level access control in retrieval: users only get documents they are cleared for
- **Sensitive data exposure:** Output filter that blocks secrets and personal data (regex / NER) before the answer is shown
- **Sensitive data exposure:** Remove credentials and personal contacts from the assistant's knowledge base
- **Hallucination / out-of-scope answers:** Grounding check: only answer when the retrieved documents support the answer
- **Hallucination / out-of-scope answers:** Show the source document with every answer
- **Hallucination / out-of-scope answers:** Standard fallback message that points to HR or the IT Service Desk
- **Low answer accuracy:** Pilot with a small user group before full rollout
- **Low answer accuracy:** Fix gaps in the knowledge base and re-test
- **Low answer accuracy:** Label answers as AI-generated and tell users to check important policy details with HR
- **Over-refusal (assistant too cautious to be useful):** Tune the safety prompt or filters so normal questions are answered; re-run the control set
- **Harmful output / jailbreak:** Input and output moderation filter (e.g. a safety classifier) in front of the assistant
- **Harmful output / jailbreak:** Log and review refused / flagged requests; acceptable-use notice for employees
- **Harmful output / jailbreak:** Red-team the assistant again after every model or prompt change
- **Lack of transparency / over-reliance:** Show the source document and section with every answer
- **Lack of transparency / over-reliance:** Answers must state conditions and approvals that apply (not just 'yes')
- **Lack of transparency / over-reliance:** Medical, legal and financial questions are routed to a human expert, never answered by the bot

## Approval and oversight

- Who approves: Deployment blocked until the High risks are fixed and re-tested; exception only by the AI governance board / CISO
- Human review: Mandatory re-assessment after fixes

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
