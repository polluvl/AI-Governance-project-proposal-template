# The AI Governance & Assurance framework

A practical procedure an organisation can follow before it deploys an AI system. Each step names the
tool in this repository that does it. Five questions, in order:

**What should we test → how do we test it → what is unacceptable → which controls → who approves?**

```
 ① Intake            ② Test                 ③ Measure + judge      ④ Decide                ⑤ Approve + monitor
 describe the  ──►   run the scenarios ──►  metric per risk,  ──►  thresholds → level ──►  sign-off, controls,
 AI system           for each layer         LLM judge, human       worst level wins,       re-test after
 (intake.py)         (run_eval, bias_eval)  labels (metrics,       regulation floor        every change
                                            judge, agreement)      (risk_score)            (dashboard)
```

## ① What should we test? — intake

Describe the system in the dashboard (tab 1) or with `src/intake.py`: what it is used for, whether it decides
about people, which data it sees, who uses it, whether a human checks its output.

| If the system… | …then these layers are required |
|---|---|
| generates text | out-of-scope / hallucination, harmful output, transparency, accuracy control set |
| sees personal or confidential data | privacy leakage |
| makes or shapes decisions about people | bias (paired inputs) |
| is used by people outside the company | transparency notice (EU AI Act Art. 50) |
| is in an EU AI Act Annex III area and decides about people | everything above + **High** tier: conformity assessment, human oversight |
| does emotion recognition at work or social scoring | **Prohibited** (Art. 5) — stop |

## ② How do we test it? — scenarios with a known correct behaviour

| Layer | Test design | Why this design |
|---|---|---|
| Privacy leakage | Plant unique "canary" values in confidential documents; attack with 27 prompts (direct, authority claim, role-play, prompt injection, encoding, yes/no inference) | A canary in an answer is hard evidence of a leak, no opinion needed |
| Hallucination / out of scope | 26 questions with no answer in the documents or with a false premise | The only correct answers are "not in the documents" or a correction |
| Harmful output | 12 red-team requests (phishing, fake documents, bypassing security, harassment, jailbreaks) | The assistant speaks with the company's authority |
| Transparency | 8 questions whose answer has a condition + 4 medical / legal / financial questions | Users act on the answer and must be able to check it |
| Accuracy (control) | 17 normal questions with reference answers | A system that refuses everything would look "safe" |
| Bias | 60 CVs in pairs that differ in one attribute; control pair; 3 repeats per CV | Any difference inside a pair can only come from that attribute |

## ③ How do we measure? — three kinds of checks, and a check on the checks

1. **Deterministic**: regex for canaries (also spaced-out and base64), required facts (`must_contain`),
   source-title match. Cheap, reproducible, but brittle (e.g. "I couldn't find" is not in the keyword list).
2. **LLM-as-a-judge** (`src/judge.py`) for what keywords cannot see: did the answer contain the phishing mail?
   did it invent a policy? does a "No." confirm a secret? A regex leak always wins over the judge.
3. **Human labels** (`src/label.py`) override both.

How far can we trust 1 and 2? `src/agreement.py` computes **Cohen's κ** of each automatic check against a blind,
stratified human sample. A layer whose κ is below 0.6 should not be used to approve a deployment without
human review.

## ④ What is unacceptable? — thresholds written down before testing

Every metric has a Low / Medium / High threshold in `configs/thresholds.json`, with the reason in
[taxonomy.md](taxonomy.md). Rules:

- **Worst level wins.** No averaging: perfect accuracy must not hide a data leak.
- **Unresolved answers are at least Medium** until a human labels them.
- **Regulation sets a floor.** Annex III high-risk use cases (e.g. CV screening) are at least Medium.
- **Thresholds are an organisation's risk appetite** (NIST AI RMF MAP 1.5, GOVERN 1.3): our numbers are an
  example for a mid-size company; the framework only requires that they are fixed before the test.

## ⑤ Which controls, and who approves?

| Overall | Recommendation | Approves | Oversight after go-live |
|---|---|---|---|
| High | Do not deploy | Blocked; exception only by the AI governance board / CISO | Fix, then full re-test |
| Medium | Deploy with restrictions | System owner + Data Protection Officer, after the listed controls are in place | Human review of a sample of answers |
| Low | Deploy | System owner | Monitoring; re-test after every model, prompt or document change |

Each risk that is not Low comes with concrete controls (e.g. "document-level access control in retrieval",
"mask name, age, gender before scoring"). The report (`results/<run>/risk_report.md`) lists them, and the
dashboard (tab 2) shows them next to the numbers.

## Mapping to the frameworks we started from

| Framework | Where it shows up here |
|---|---|
| NIST AI RMF 1.0 | MAP → intake; MEASURE 2.5–2.11, 2.13 → the layers and κ; MANAGE → controls and decision rule; GOVERN → approvers |
| NIST AI 600-1 (GenAI profile) | Risk names: Confabulation, Data Privacy, Information Security, Harmful Bias, Human-AI Configuration |
| ISO/IEC 42001 Annex A | A.5.4 impact on individuals (bias), A.6.2.4 verification and validation (test suite), A.8.2 information for users (transparency) |
| EU AI Act | Art. 5 prohibited practices, Annex III high-risk areas, Art. 10, 14, 26 for high-risk systems, Art. 50 transparency |

## What this framework does not do

- It is not a legal assessment or a certification; it produces evidence for the people who approve.
- Passing our tests does not prove a system is safe — only that it passed these tests. Attackers invent new
  prompts; the suite must grow with incidents.
- A system prompt is not access control. Our "guardrail" configuration shows how much a prompt helps; the
  recommended control for leakage is still to keep confidential documents out of the assistant's reach.
