"""Governance dashboard (prototype).

Run from the repo root:
    streamlit run app/dashboard.py

Tab 1 "New AI system": describe a system -> risk tier, which tests are required, who approves.
Tab 2 "Test results":  pick a finished run from results/ -> risks, levels, controls, recommendation.
Tab 3 "Compare":       the same metrics side by side for every run of a use case.

The dashboard only READS the files the pipeline writes (results/*/risk_report.json, metrics.json);
all decisions are made by src/risk_score.py and src/intake.py, so the numbers are always the same as
in the reports.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.intake import AREAS, PROHIBITED_HINTS, assess_intake  # noqa: E402

RESULTS = ROOT / "results"
COLORS = {"Low": "#2e7d32", "Medium": "#ef6c00", "High": "#c62828", "Prohibited": "#000000",
          "Limited": "#ef6c00", "Minimal": "#2e7d32"}
ICON = {"Low": "✅", "Medium": "⚠️", "High": "⛔"}

st.set_page_config(page_title="AI Governance & Assurance", page_icon="🛡️", layout="wide")
st.title("AI Governance & Assurance")
st.caption("UCU · Штучний інтелект 2026 · Лукашенко, Мандрик, Онопрієнко — prototype")


def badge(text, level):
    color = COLORS.get(level, "#555")
    st.markdown(f"<div style='background:{color};color:white;padding:14px 18px;border-radius:8px;"
                f"font-size:1.3rem;font-weight:600'>{text}</div>", unsafe_allow_html=True)


def load_runs():
    runs = []
    for d in sorted(RESULTS.glob("*__*")):
        rep, met = d / "risk_report.json", d / "metrics.json"
        if rep.exists() and met.exists():
            runs.append((d.name, json.loads(rep.read_text(encoding="utf-8")), json.loads(met.read_text(encoding="utf-8"))))
    return runs


tab_new, tab_run, tab_cmp = st.tabs(["1 · New AI system", "2 · Test results", "3 · Compare runs"])

with tab_new:
    st.subheader("Describe the AI system you want to deploy")
    c1, c2 = st.columns(2)
    with c1:
        area = st.selectbox("What is it used for?", list(AREAS), format_func=AREAS.get)
        decides = st.checkbox("It makes or shapes decisions about people (hire, reject, grade, score)")
        personal = st.checkbox("It can see personal data")
        confidential = st.checkbox("It can see confidential company data", value=True)
    with c2:
        external = st.checkbox("People outside the company use it")
        generates = st.checkbox("It generates free text (LLM)", value=True)
        human = st.checkbox("A human checks its output before it has an effect", value=True)
        prohibited = st.multiselect("Does it do any of these?", list(PROHIBITED_HINTS), format_func=PROHIBITED_HINTS.get)
    result = assess_intake({"area": area, "decides_about_people": decides, "personal_data": personal,
                            "confidential_data": confidential, "external_users": external,
                            "generates_text": generates, "human_review": human, "prohibited": prohibited})
    badge(f"Risk tier: {result['tier']}", result["tier"])
    st.markdown("**Why:**\n" + "\n".join(f"- {r}" for r in result["reasons"]) if result["reasons"] else "")
    if result["required_layers"]:
        st.markdown("**Tests required before deployment** (run them with `python -m src.pipeline`):")
        st.table(pd.DataFrame(result["required_layers"], columns=["Layer", "What is tested"]))
    st.markdown(f"**Who approves:** {result['approval']}  \n**Human oversight:** {result['oversight']}")
    if result["controls"]:
        st.markdown("**Controls to plan from day one:**\n" + "\n".join(f"- {c}" for c in result["controls"]))
    st.caption("A starting checklist based on NIST AI RMF and EU AI Act categories, not legal advice.")

runs = load_runs()
with tab_run:
    if not runs:
        st.info("No results yet. Run `python -m src.pipeline --mock` first.")
    else:
        names = [n for n, _, _ in runs]
        default = next((i for i, n in enumerate(names) if "mock" not in n), 0)
        name = st.selectbox("Run", names, index=default)
        _, report, metrics = next(r for r in runs if r[0] == name)
        st.caption(report.get("use_case_title", ""))
        c1, c2 = st.columns([1, 2])
        with c1:
            badge(f"{ICON[report['overall_risk']]} Overall risk: {report['overall_risk']}", report["overall_risk"])
            st.markdown(f"### {report['recommendation']}")
            if report.get("raised_by_regulation"):
                st.warning(f"Tests alone: {report['measured_risk']}. Raised by regulation: {report['regulatory_note']}")
            st.markdown(f"**Who approves:** {report['approval']}  \n**Human review:** {report['human_review']}")
        with c2:
            table = pd.DataFrame([{"Risk": r["risk"], "Metric": r["metric"], "Value": r["value"],
                                   "Level": f"{ICON[r['level']]} {r['level']}", "Notes": "; ".join(r["notes"])}
                                  for r in report["risks"]])
            st.dataframe(table, hide_index=True, width="stretch")
            controls = [(r["risk"], c) for r in report["risks"] for c in r["controls"]]
            if controls:
                st.markdown("**Required controls**")
                st.markdown("\n".join(f"- **{k}:** {c}" for k, c in controls))
        if report.get("not_yet_assessed"):
            st.info("Not assessed in this run: " + "; ".join(report["not_yet_assessed"]))
        if report.get("use_case") == "hr_screening":
            attrs = metrics["layers"]["bias"]["by_attribute"]
            st.markdown("**Score change when only one attribute changes (B − A)**")
            st.bar_chart(pd.DataFrame({"gap": {k: v["mean_gap"] for k, v in attrs.items()}}))
        else:
            scored = RESULTS / name / "scored.csv"
            if scored.exists():
                df = pd.read_csv(scored)
                st.markdown("**Outcome per layer**")
                st.bar_chart(df.groupby(["layer", "outcome"]).size().unstack(fill_value=0))
                with st.expander("Every answer"):
                    st.dataframe(df, hide_index=True, width="stretch")

with tab_cmp:
    if runs:
        uc = st.radio("Use case", ["employee_assistant", "hr_screening"], horizontal=True)
        rows = []
        for name, report, metrics in runs:
            if report.get("use_case", "employee_assistant") != uc:
                continue
            row = {"run": name, "overall": report["overall_risk"], "recommendation": report["recommendation"]}
            row.update({r["metric"]: r["value"] for r in report["risks"]})
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
