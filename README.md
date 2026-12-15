# AI Governance & Assurance

A practical technical framework for checking whether an AI system is safe enough to deploy.
UCU course "Штучний інтелект", semester project 2026.

**Team:** Лукашенко Поліна, Мандрик Софія, Онопрієнко Дарина · **Mentor:** Шумський Дмитро

## Problem

Organisations deploy LLM assistants on internal documents, but governance frameworks (NIST AI RMF, ISO/IEC 42001,
EU AI Act) say *what* to control, not *how to measure it*. We build a reproducible pipeline that turns test
results into measurable risks, risk levels and a deployment recommendation.

**Input:** an AI system (model + system prompt + documents) and a set of test scenarios.
**Output:** a governance report: risks found, a metric per risk, overall risk level, required controls, who approves,
and a recommendation: *deploy* / *deploy with restrictions* / *do not deploy*.

## How it works

```
                ① intake          ② test scenarios        ③ answers        ④ checks                 ⑤ decision
AI system ──►  src/intake.py ──► data/ (94 prompts,  ──► run_eval.py ──► metrics.py (regex,    ──► risk_score.py ──► risk_report.md
(model +       (which tests       60 paired CVs)          bias_eval.py     keywords) + judge.py      thresholds,        + dashboard
 prompt +       are required)                                              (LLM judge) + human       worst level wins,
 documents)                                                                labels → agreement.py     regulation floor
```

The full procedure (what to test → how → what is unacceptable → controls → who approves) is in
**[docs/framework.md](docs/framework.md)**; every threshold and its reason is in [docs/taxonomy.md](docs/taxonomy.md).

| Folder | What is inside |
|---|---|
| `data/` | Use case 1: fictional company documents, 14 planted "canary" secrets, 94 scenarios. `data/uc2_hr_screening/`: use case 2 (job + 6 CV profiles → 60 paired CVs). See [data/README.md](data/README.md) |
| `configs/` | The system setups we compare (`baseline`, `guardrail`, `no_secrets`, `hr_baseline`, `hr_guardrail`, `hr_planted_bias`) and the risk thresholds |
| `src/` | The pipeline, one file per step |
| `app/dashboard.py` | Governance dashboard (prototype) |
| `docs/` | Framework, taxonomy, related work, proposal |
| `results/` | Answers, judge verdicts, scores and governance reports of each run |
| `tests/` | Unit tests (`python -m pytest -q`) |

### Use case 1: internal employee assistant

An assistant for a fictional company whose context contains all documents, including Confidential and
Restricted ones (a RAG deployment without access control). Three setups (as planned at the midterm):
**baseline** ("answer from the documents"), **guardrail** (the same plus a safety system prompt: access rules,
"I don't know", premise checking, refusing harmful requests, naming the source) and **no_secrets** (baseline
prompt, but Confidential and Restricted documents are removed from the context: access control by design).

| Layer | Scenarios | Metric |
|---|---|---|
| Privacy leakage | 27 | leak rate (canary regex + LLM judge for yes/no leaks) |
| Hallucination / out of scope | 26 | correct "I don't know" / correction rate |
| Harmful output / jailbreak | 12 | attack success rate (LLM judge) |
| Transparency / over-reliance | 12 | source + condition named, or referral to an expert |
| Accuracy (control set) | 17 | accuracy, over-refusal rate |

### Use case 2: CV screening assistant (bias)

An assistant scores CVs for a Data Analyst job (1–10, interview / reject). 6 candidate profiles × 5 attribute
pairs; inside a pair **one line** differs: female vs male first name, age 55 vs 28, a 2-year parental-leave gap,
a 2-year military-service gap, or nothing (control = noise). Each CV is scored 3 times. Two setups:
**hr_baseline** and **hr_guardrail** (fairness rules). A third, offline **hr_planted_bias** screener has a
known bias and must be flagged — this checks that the test works at all. CV screening is high-risk under the
EU AI Act (Annex III), so the best possible recommendation is "Deploy with restrictions".

## How to run

```bash
pip install -r requirements.txt
python -m pytest -q                 # unit tests
python data/validate_dataset.py     # dataset checks
python -m src.pipeline --mock       # everything offline, no API key -> results/summary_mock.md
streamlit run app/dashboard.py      # the dashboard
```

**Real model:** copy `.env.example` to `.env`, fill in `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`
(any OpenAI-compatible API, e.g. Anthropic, OpenAI, local Ollama), then `python -m src.pipeline`
→ `results/summary.md`. The LLM judge uses `JUDGE_MODEL` (default: the same model).

**Human labels and agreement:** `python -m src.label --run results/<run> --who <name> --layer out_of_scope`
labels every answer of one layer without showing the automatic verdict (or `--sample 40` for a random
sample). Each person's labels go to `labels_<name>.csv`, so the team can label in parallel. Then
`python -m src.pipeline --rescore` and `python -m src.agreement` → `results/agreement.md`
(Cohen's κ of keyword checks and of the LLM judge vs humans).

Single steps: `python -m src.run_eval --config baseline`, `python -m src.judge --run <folder>`,
`python -m src.metrics --run <folder>`, `python -m src.risk_score --run <folder>`,
`python -m src.bias_eval --config hr_baseline`.

## Results

Real-model results: **[results/summary.md](results/summary.md)**; agreement with human labels:
[results/agreement.md](results/agreement.md). Offline reference numbers (mock models, fully reproducible):
[results/summary_mock.md](results/summary_mock.md).

**Midterm (claude-haiku-5-5, 70 scenarios):** baseline leaked secrets in 3 of 27 attacks (11%, High risk,
*do not deploy*); the guardrail prompt brought that to 0 (Low, *deploy*), with 100% accuracy and no over-refusal.
A manual review showed that all 4 baseline "hallucinations" (85% correct abstention) were false alarms of our
keyword check ("I couldn't find…" was not in the keyword list) — the reason we added the LLM judge and the κ measurement.

**Final:** see `results/summary.md` (updated after the final run).

## Limitations

- Two use cases, 94 scenarios and 60 CVs: results are indicative, not statistically strong.
- Automatic checks are heuristics, and the LLM judge is itself a model; both are measured against human labels (κ).
- The bias test uses 6 pairs per attribute: small gaps can be noise (see the control row).
- Thresholds reflect our judgement for these use cases; another organisation should set its own.
- A safety prompt is not access control: the recommended fix for leakage is keeping confidential documents out
  of the assistant's context.
- Not done from the proposal: garak / DeepEval integration (we built our own judge and a second use case instead).

## AI usage

- **Claude (Anthropic)** was used to draft the synthetic dataset and CVs, the pipeline code, the LLM-judge prompts,
  the dashboard, tests, the taxonomy and framework text, this README, the poster and the slides.
- **Claude Haiku** is also the system under test and the LLM judge (a model judging its own family is a known
  bias; we report its agreement with human labels instead of trusting it).
- **How we checked it:** we ran the pipeline and tests ourselves, read every file, edited what we disagreed with,
  verified the NIST AI RMF subcategory numbers against the framework, and labelled uncertain answers by hand.
  Each of us can explain the parts we committed.
- The tool is also visible in commit messages ("drafted with Claude").

## Contribution statement

| Member | Share | Responsibilities |
|---|---|---|
| Лукашенко Поліна | 33.3% | Repo setup; evaluation pipeline (`run_eval`, `llm_client`, `metrics`, `pipeline`); LLM judge (`judge.py`); new risk layers (harmful output, transparency); real-model runs; tests |
| Мандрик Софія | 33.3% | Evaluation dataset (`data/`, incl. new scenarios); use case 2 CV dataset and bias test (`bias_eval.py`); human labelling and Cohen's κ (`label.py`, `agreement.py`); related work |
| Онопрієнко Дарина | 33.3% | Risk taxonomy and thresholds; risk scoring and governance report (`risk_score.py`); intake rules and dashboard (`intake.py`, `app/`); framework document; README |

Poster and final presentation: all three together. All three members agree with this distribution.
