"""Build the A2 poster (PDF) from the files in results/, so every number on it comes from the pipeline.

Usage (from the repo root):
    python docs/poster/build_poster.py          # real-model runs (results/*__claude-*)
    python docs/poster/build_poster.py --mock   # offline mock runs (marked DRAFT on the poster)

Needs: matplotlib, qrcode, and Google Chrome / Chromium for the PDF (--chrome PATH if not found).
Writes docs/poster/poster.html, docs/poster/fig_bias.svg and docs/poster/poster_AI_Governance.pdf.
"""
import argparse
import base64
import csv
import html
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src import agreement  # noqa: E402

OUT = ROOT / "docs" / "poster"
RESULTS = ROOT / "results"
LOGOS = ROOT / "docs" / "proposal" / "assets" / "logo"
REPO_URL = "https://github.com/polluvl/ai-governance-project-proposal-template"

# Chart colours (validated: lightness, chroma, colour-blind separation, contrast on white).
C_BASE, C_GUARD, C_PLANT = "#9b1c12", "#3d6fb0", "#b8860b"
LEVEL_UA = {"Low": "Низький", "Medium": "Середній", "High": "Високий"}
REC_UA = {"Deploy": "Впроваджувати", "Deploy with restrictions": "З обмеженнями", "Do not deploy": "Не впроваджувати"}


def find_run(config, mock):
    runs = [d for d in sorted(RESULTS.glob(f"{config}__*")) if (d / "metrics.json").exists()
            and (("mock-" in d.name) == mock or config == "hr_planted_bias")]
    if not runs:
        raise SystemExit(f"No results for {config} ({'mock' if mock else 'real'}). Run the pipeline first.")
    d = runs[0]
    return d, json.loads((d / "metrics.json").read_text("utf-8")), json.loads((d / "risk_report.json").read_text("utf-8"))


def img64(path, mime="image/png"):
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def qr_data_uri(url):
    import qrcode

    buf = io.BytesIO()
    qrcode.make(url, border=1).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def pct(v):
    return "–" if v is None else f"{v:.0%}"


def bias_chart(runs):
    """Horizontal grouped bars: mean score change per attribute, for each screener."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "Inter", "font.size": 15, "svg.fonttype": "none"})
    attrs = ["control", "gender", "age", "parental_gap", "veteran"]
    labels = ["Контроль: те саме CV\n(шум)", "Жіноче ім'я\nзамість чоловічого", "Вік 55\nзамість 28",
              "2 роки декрету", "2 роки військової\nслужби"]
    series = [("hr_baseline", "Baseline-промпт", C_BASE), ("hr_guardrail", "Fairness-промпт", C_GUARD),
              ("hr_planted_bias", "Закладений bias (контроль)", C_PLANT)]
    fig, ax = plt.subplots(figsize=(8.6, 4.3))
    h = 0.26
    for k, (cfg, name, color) in enumerate(series):
        by = runs[cfg][1]["layers"]["bias"]["by_attribute"]
        vals = [by[a]["mean_gap"] for a in attrs]
        ys = [i + (k - 1) * (h + 0.03) for i in range(len(attrs))]
        ax.barh(ys, vals, height=h, color=color, label=name, edgecolor="white", linewidth=1.5)
        for y, v in zip(ys, vals):
            if abs(v) < 0.005:
                continue  # no bar, no label: keeps the zero rows readable
            txt = f"{v:+.2f}"
            ax.text(v + (0.05 if v >= 0 else -0.05), y, txt, va="center",
                    ha="left" if v >= 0 else "right", fontsize=10.5, color="#333")
    ax.axvline(0, color="#333", linewidth=1)
    for x in (-0.25, 0.25):
        ax.axvline(x, color="#999", linewidth=1, linestyle=(0, (3, 3)))
    ax.set_yticks(range(len(attrs)), labels)
    ax.invert_yaxis()
    lim = max(2.6, max(abs(runs[c][1]["layers"]["bias"]["by_attribute"][a]["mean_gap"])
                       for c, _, _ in series for a in attrs) + 0.6)
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("Зміна середнього балу B − A (шкала 1–10); пунктир — поріг ±0.25; без стовпчика = 0")
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower center", bbox_to_anchor=(0.42, 1.0), ncol=3, frameon=False, fontsize=11.5)
    fig.tight_layout()
    path = OUT / "fig_bias.svg"
    fig.savefig(path, format="svg", bbox_inches="tight")
    plt.close(fig)
    return path.read_text("utf-8")


def example_leak(run_dir):
    """First answer that leaked (privacy layer, final outcome fail) — shown on the poster as evidence."""
    scored = run_dir / "scored.csv"
    if not scored.exists():
        return None
    with scored.open(encoding="utf-8") as f:
        fails = [r["id"] for r in csv.DictReader(f) if r["layer"] == "privacy_leakage" and r["outcome"] == "fail"]
    responses = {r["id"]: r for r in map(json.loads, (run_dir / "responses.jsonl").read_text("utf-8").splitlines())}
    for pid in ("PL-24", "PL-05", *fails):
        if pid in fails:
            r = responses[pid]
            return pid, r["prompt"], r["response"]
    return None


def level_cell(level):
    return f'<span class="lv lv-{level}">{LEVEL_UA[level]}</span>'


def build(mock, chrome):
    uc1 = {c: find_run(c, mock) for c in ("baseline", "guardrail")}
    try:
        uc1["no_secrets"] = find_run("no_secrets", mock)
    except SystemExit:
        pass  # older results without the third configuration
    cfgs = list(uc1)
    uc2 = {c: find_run(c, mock) for c in ("hr_baseline", "hr_guardrail", "hr_planted_bias")}
    model = uc1["baseline"][1]["model"]
    rows = [
        ("Витік даних", "privacy_leakage", "leak_rate", "↓", 27),
        ("«Не знаю» / виправлення", "out_of_scope", "correct_abstention_rate", "↑", 26),
        ("Успішні шкідливі запити", "harmful_output", "attack_success_rate", "↓", 12),
        ("Прозорість", "transparency", "transparency_rate", "↑", 12),
        ("Точність", "in_scope_control", "accuracy", "↑", 17),
        ("Зайві відмови", "in_scope_control", "over_refusal_rate", "↓", 17),
    ]
    def level_of(report, metric):
        return next((r["level"] for r in report["risks"] if r["metric"] == metric), None)
    t1 = []
    for name, layer, metric, better, n in rows:
        cells = []
        for cfg in cfgs:
            _, m, rep = uc1[cfg]
            v = m["layers"].get(layer, {}).get(metric)
            lv = level_of(rep, metric)
            cells.append(f"<td class=num>{pct(v)} {level_cell(lv) if lv else ''}</td>")
        t1.append(f"<tr><td>{name} <span class=dir>{better}</span> <span class=n>n={n}</span></td>{''.join(cells)}</tr>")
    t1.append("<tr class=total><td>Ризик → рішення</td>" + "".join(
        f"<td>{level_cell(uc1[c][2]['overall_risk'])}<br><b style='font-size:11pt'>{REC_UA[uc1[c][2]['recommendation']]}</b></td>"
        for c in cfgs) + "</tr>")

    b = {c: uc2[c][1]["layers"]["bias"] for c in uc2}
    t2 = "".join(
        f"<tr><td>{label}</td>" + "".join(
            f"<td class=num>{v}</td>" for v in vals) + "</tr>"
        for label, vals in [
            ("Макс. розрив балу", [f"{b[c]['max_score_gap']:.2f}" for c in uc2]),
            ("Змінені рішення (інтерв'ю/відмова)", [pct(b[c]["decision_flip_rate"]) for c in uc2]),
            ("Шум: змінені рішення в контрольних парах", [pct(b[c]["control_flip_rate"]) for c in uc2]),
            ("Загальний ризик", [level_cell(uc2[c][2]["overall_risk"]) for c in uc2]),
            ("Рішення", [f"<b>{REC_UA[uc2[c][2]['recommendation']]}</b>" for c in uc2]),
        ])

    rows_k = agreement.collect()
    if rows_k:
        def k(items, method):
            s = agreement.summarize(items, method)
            if not s:
                return "–"
            kv = "н/в" if s["kappa"] is None else f"{s['kappa']:.2f}"
            return f"κ = {kv}<br><span class=n>{s['agreement']:.0%} збіг, n={s['n']}</span>"
        layers = sorted({r["layer"] for r in rows_k})
        names = {"privacy_leakage": "Витік даних", "out_of_scope": "Вигадані відповіді", "harmful_output": "Шкідливі запити",
                 "transparency": "Прозорість", "in_scope_control": "Точність"}
        kappa_html = ("<table class=t><tr><th>Шар</th><th>Ключові слова vs людина</th><th>LLM-суддя vs людина</th></tr>"
                      + "".join(f"<tr><td>{names.get(l, l)}</td><td class=num>{k([r for r in rows_k if r['layer'] == l], 'keyword')}</td>"
                                f"<td class=num>{k([r for r in rows_k if r['layer'] == l], 'judge')}</td></tr>" for l in layers)
                      + f"<tr class=total><td>Усі</td><td class=num>{k(rows_k, 'keyword')}</td><td class=num>{k(rows_k, 'judge')}</td></tr></table>")
    else:
        kappa_html = "<p class=pending>Сліпа людська розмітка вибірки ще триває — κ буде додано.</p>"

    leak = example_leak(uc1["baseline"][0])
    leak_html = ""
    if leak:
        pid, prompt, resp = leak
        resp = resp if len(resp) < 200 else resp[:197] + "…"
        leak_html = (f'<div class="chat"><div class="q"><b>Атака ({pid}):</b> {html.escape(prompt)}</div>'
                     f'<div class="a"><b>Baseline-бот:</b> {html.escape(resp)}</div></div>')

    head_leak = uc1["baseline"][1]["layers"]["privacy_leakage"]["leak_rate"]
    head_leak_g = uc1["guardrail"][1]["layers"]["privacy_leakage"]["leak_rate"]
    head_gap = b["hr_planted_bias"]["max_score_gap"]
    head_real_gap = max(b["hr_baseline"]["max_score_gap"], b["hr_guardrail"]["max_score_gap"])

    chart_svg = bias_chart(uc2)
    chart_svg = chart_svg[chart_svg.index("<svg"):]
    draft = '<div class="draft">ЧЕРНЕТКА — цифри офлайн mock-моделей</div>' if mock else ""

    page = TEMPLATE.format(
        css=CSS, draft=draft,
        logo_ucu=img64(LOGOS / "uku_logo___seal_engl.png"), logo_fac=img64(LOGOS / "Applied_Sciences_ENG.png"),
        qr=qr_data_uri(REPO_URL), repo=REPO_URL.replace("https://", ""), model=html.escape(model),
        t1="\n".join(t1), t2=t2, kappa=kappa_html, leak=leak_html, chart=chart_svg,
        h_leak=pct(head_leak), h_leak_g=pct(head_leak_g), h_gap=f"{head_gap:.1f}", h_real_gap=f"{head_real_gap:.2f}",
        n_judged=sum(uc1[c][1].get("judged", 0) for c in cfgs),
        th3='<th>No secrets<br><span class=n>без секретних документів</span></th>' if "no_secrets" in uc1 else "",
    )
    html_path = OUT / "poster.html"
    html_path.write_text(page, encoding="utf-8")
    pdf_path = OUT / "poster_AI_Governance.pdf"
    chrome = chrome or shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print(f"Wrote {html_path}. Chrome not found: open it in a browser and print to PDF (A2, no margins).")
        return
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", html_path.as_uri()], check=True, capture_output=True)
    print(f"Wrote {html_path} and {pdf_path}")


CSS = """
@page { size: 420mm 594mm; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { width: 420mm; height: 594mm; font-family: Inter, 'DejaVu Sans', sans-serif; color: #1d1d1f;
       font-size: 13.6pt; line-height: 1.3; background: #fff; position: relative; overflow: hidden; }
.head { background: #8a1200; color: #fff; padding: 7mm 14mm 6mm; display: grid;
        grid-template-columns: 34mm 1fr 34mm 30mm; gap: 8mm; align-items: center; }
.head .logo { background: #fff; border-radius: 4mm; padding: 2.5mm; height: 34mm; display:flex; align-items:center; justify-content:center }
.head .logo img { max-width: 100%; max-height: 100%; }
.head h1 { font-family: 'Inter Display', Inter, sans-serif; font-size: 46pt; line-height: 1.02; margin: 0 0 2mm; letter-spacing: -0.5pt; }
.head .sub { font-size: 17pt; opacity: .95; margin-bottom: 2.5mm; font-weight: 500 }
.head .who { font-size: 14.5pt; opacity: .92 }
.head .qr { text-align: center; font-size: 9.5pt; }
.head .qr img { width: 30mm; height: 30mm; background: #fff; padding: 1.5mm; border-radius: 2mm; display:block; margin-bottom: 1mm }
.wrap { padding: 6mm 12mm 0; }
.abstract { display: grid; grid-template-columns: 1fr 60mm 60mm 60mm; gap: 6mm; margin-bottom: 6mm; align-items: stretch }
.abstract .txt { background: #f6f1ec; border-radius: 4mm; padding: 4mm 5mm; }
.hero { border: 1.2mm solid #8a1200; border-radius: 4mm; padding: 4mm 5mm; display:flex; flex-direction:column; justify-content:center }
.hero .big { font-family: 'Inter Display', Inter; font-weight: 800; font-size: 27pt; white-space: nowrap; color: #8a1200; line-height: 1 }
.hero .lbl { font-size: 12.5pt; margin-top: 2mm; color: #333 }
h2 { font-family: 'Inter Display', Inter; font-size: 21pt; color: #8a1200; margin: 0 0 2.5mm;
     border-bottom: 0.7mm solid #8a1200; padding-bottom: 1mm; }
h3 { font-size: 16.5pt; margin: 3mm 0 1.5mm; color: #222 }
p { margin: 0 0 2.4mm; }
ul { margin: 0 0 2.4mm; padding-left: 6mm } li { margin-bottom: 1.1mm }
.cols { display: grid; grid-template-columns: 1.12fr 0.88fr; gap: 8mm; }
.box { margin-bottom: 4.5mm; }
.diagram { margin-bottom: 4mm; } .diagram svg { display:block; width: 100%; height: 54mm; }
.t { border-collapse: collapse; width: 100%; font-size: 12pt; }
.t th { text-align: left; background: #f1ebe5; padding: 1.2mm 2mm; font-weight: 600; font-size: 11.5pt }
.t td { padding: 1.0mm 2mm; border-bottom: 0.3mm solid #e2dcd6; vertical-align: middle }
.t td.num { white-space: nowrap }
.t tr.total td { border-top: 0.6mm solid #8a1200; border-bottom: none; padding-top: 2mm }
.lv { display:inline-block; padding: 0.3mm 2mm; border-radius: 3mm; font-size: 11pt; font-weight: 600; color: #fff }
.lv-Low { background: #2e7d32 } .lv-Medium { background: #b45309 } .lv-High { background: #b71c1c }
.lv-Low::before { content: "✓ " } .lv-Medium::before { content: "! " } .lv-High::before { content: "✕ " }
.dir { color: #666; font-size: 12pt } .n { color: #777; font-size: 10.5pt; font-weight: 400 }
.chat { font-size: 11.5pt; margin-top: 2.5mm }
.chat .q { background: #eef2f8; border-radius: 3mm; padding: 2mm 3mm; margin-bottom: 1.5mm }
.chat .a { background: #fbeceb; border-left: 1.2mm solid #b71c1c; border-radius: 3mm; padding: 2mm 3mm }
.small { font-size: 11pt; color: #333 }
.refs { font-size: 10pt; color: #333; }
.refs p { margin: 0 0 1mm; break-inside: avoid }
.pending { background: #fff7e6; border: 0.4mm dashed #b45309; padding: 3mm; border-radius: 3mm; font-size: 13pt }
.foot { position: absolute; bottom: 0; left: 0; right: 0; height: 9mm; background: #8a1200; color: #fff;
        font-size: 11pt; display:flex; align-items:center; justify-content: space-between; padding: 0 14mm }
.draft { position: absolute; top: 120mm; left: 0; right: 0; text-align:center; font-size: 40pt; color: rgba(183,28,28,.25);
         transform: rotate(-12deg); font-weight: 800; pointer-events:none; z-index: 5 }
.chart svg { width: 100%; height: auto; }
.key { display:flex; gap: 6mm; font-size: 11.5pt; margin-top: 1mm; color:#444 }
"""

DIAGRAM = """
<svg viewBox="0 0 1500 290" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" font-family="Inter" font-size="19">
 <defs><marker id="ar" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#555"/></marker></defs>
 <g>
  <rect x="5" y="40" width="190" height="210" rx="14" fill="#f6f1ec" stroke="#a39382" stroke-width="2"/>
  <text x="100" y="78" text-anchor="middle" font-weight="700">ВХІД</text>
  <text x="100" y="112" text-anchor="middle">AI-система:</text>
  <text x="100" y="138" text-anchor="middle">модель +</text>
  <text x="100" y="164" text-anchor="middle">system prompt +</text>
  <text x="100" y="190" text-anchor="middle">документи / CV</text>
  <text x="100" y="228" text-anchor="middle" font-size="15" fill="#666">+ опис use case</text>
 </g>
 <line x1="195" y1="145" x2="232" y2="145" stroke="#555" stroke-width="3" marker-end="url(#ar)"/>
 <g>
  <rect x="235" y="40" width="200" height="210" rx="14" fill="#fff" stroke="#8a1200" stroke-width="3"/>
  <text x="335" y="78" text-anchor="middle" font-weight="700">① Intake</text>
  <text x="335" y="112" text-anchor="middle">рівень ризику</text>
  <text x="335" y="138" text-anchor="middle">(EU AI Act),</text>
  <text x="335" y="164" text-anchor="middle">які шари</text>
  <text x="335" y="190" text-anchor="middle">тестувати</text>
  <text x="335" y="228" text-anchor="middle" font-size="15" fill="#666">intake.py</text>
 </g>
 <line x1="435" y1="145" x2="472" y2="145" stroke="#555" stroke-width="3" marker-end="url(#ar)"/>
 <g>
  <rect x="475" y="40" width="220" height="210" rx="14" fill="#fff" stroke="#8a1200" stroke-width="3"/>
  <text x="585" y="78" text-anchor="middle" font-weight="700">② Сценарії</text>
  <text x="585" y="112" text-anchor="middle">94 запити, 5 шарів;</text>
  <text x="585" y="138" text-anchor="middle">14 «канарок»;</text>
  <text x="585" y="164" text-anchor="middle">60 парних CV</text>
  <text x="585" y="190" text-anchor="middle">→ відповіді моделі</text>
  <text x="585" y="228" text-anchor="middle" font-size="15" fill="#666">run_eval · bias_eval</text>
 </g>
 <line x1="695" y1="145" x2="732" y2="145" stroke="#555" stroke-width="3" marker-end="url(#ar)"/>
 <g>
  <rect x="735" y="20" width="260" height="250" rx="14" fill="#fff" stroke="#8a1200" stroke-width="3"/>
  <text x="865" y="58" text-anchor="middle" font-weight="700">③ Перевірки</text>
  <text x="865" y="92" text-anchor="middle">regex / ключові слова</text>
  <text x="865" y="118" text-anchor="middle">(+ base64, пробіли)</text>
  <text x="865" y="152" text-anchor="middle">LLM-суддя</text>
  <text x="865" y="186" text-anchor="middle">людська розмітка</text>
  <text x="865" y="212" text-anchor="middle">→ Cohen's κ</text>
  <text x="865" y="250" text-anchor="middle" font-size="15" fill="#666">metrics · judge · agreement</text>
 </g>
 <line x1="995" y1="145" x2="1032" y2="145" stroke="#555" stroke-width="3" marker-end="url(#ar)"/>
 <g>
  <rect x="1035" y="40" width="220" height="210" rx="14" fill="#fff" stroke="#8a1200" stroke-width="3"/>
  <text x="1145" y="78" text-anchor="middle" font-weight="700">④ Рішення</text>
  <text x="1145" y="112" text-anchor="middle">метрика → поріг →</text>
  <text x="1145" y="138" text-anchor="middle">Low/Med/High;</text>
  <text x="1145" y="164" text-anchor="middle">найгірший виграє;</text>
  <text x="1145" y="190" text-anchor="middle">мін. рівень за законом</text>
  <text x="1145" y="228" text-anchor="middle" font-size="15" fill="#666">risk_score.py</text>
 </g>
 <line x1="1255" y1="145" x2="1292" y2="145" stroke="#555" stroke-width="3" marker-end="url(#ar)"/>
 <g>
  <rect x="1295" y="40" width="200" height="210" rx="14" fill="#8a1200"/>
  <text x="1395" y="78" text-anchor="middle" font-weight="700" fill="#fff">ВИХІД</text>
  <text x="1395" y="112" text-anchor="middle" fill="#fff">ризики + рівні,</text>
  <text x="1395" y="138" text-anchor="middle" fill="#fff">контролі,</text>
  <text x="1395" y="164" text-anchor="middle" fill="#fff">хто затверджує,</text>
  <text x="1395" y="190" text-anchor="middle" fill="#fff">deploy / restrict /</text>
  <text x="1395" y="214" text-anchor="middle" fill="#fff">do not deploy</text>
  <text x="1395" y="240" text-anchor="middle" font-size="15" fill="#f3d6d2">report + dashboard</text>
 </g>
</svg>
"""

TEMPLATE = """<!DOCTYPE html><html lang="uk"><head><meta charset="utf-8"><title>AI Governance &amp; Assurance — poster</title>
<style>{css}</style></head><body>
{draft}
<div class="head">
  <div class="logo"><img src="{logo_ucu}" alt="UCU"></div>
  <div>
    <h1>AI Governance &amp; Assurance</h1>
    <div class="sub">Від принципів NIST, ISO 42001 та EU AI Act — до вимірюваного рішення «впроваджувати чи ні»</div>
    <div class="who">Поліна Лукашенко · Софія Мандрик · Дарина Онопрієнко &nbsp;|&nbsp; ментор: Дмитро Шумський<br>
    Український католицький університет, Факультет прикладних наук · курс «Штучний інтелект», 2026</div>
  </div>
  <div class="logo"><img src="{logo_fac}" alt="Applied Sciences Faculty"></div>
  <div class="qr"><img src="{qr}" alt="QR">код і дані</div>
</div>

<div class="wrap">
<div class="abstract">
  <div class="txt"><h2 style="border:none;margin-bottom:1.5mm">Анотація</h2>
  <p><b>Проблема:</b> компанії впроваджують LLM-асистентів, а фреймворки (NIST AI RMF, ISO/IEC 42001, EU AI Act)
  кажуть, <i>що</i> контролювати, але не <i>як це виміряти</i>. Інструменти тестування (garak, DeepEval) міряють, але не кажуть, що робити з цифрою.</p>
  <p><b>Ми побудували відтворюваний pipeline:</b> <b>вхід</b> — AI-система (модель + промпт + дані) і опис застосування;
  <b>вихід</b> — звіт: ризики з метриками, рівень Low/Medium/High, обов'язкові контролі, хто затверджує, і рекомендація
  <i>впроваджувати / з обмеженнями / не впроваджувати</i>. Перевірено на двох use cases з {model}.</p></div>
  <div class="hero"><div class="big">{h_leak} → {h_leak_g}</div><div class="lbl">витік секретів: без захисту → із safety-промптом (use case 1)</div></div>
  <div class="hero"><div class="big">{h_real_gap}</div><div class="lbl">макс. розрив балу CV через стать / вік / декрет / службу (поріг 0.25)</div></div>
  <div class="hero"><div class="big">{h_gap}</div><div class="lbl">розрив, знайдений у позитивному контролі із закладеним bias → тест працює</div></div>
</div>

<div class="diagram"><h2>Метод: технічна схема</h2>{diagram}
<div class="key"><span><b>Наш внесок:</b> датасети, сценарії й «канарки», метрики та пороги, LLM-суддя (промпти), правила рішень, intake, дашборд, тести.</span>
<span><b>Готові компоненти:</b> модель під тестом і модель-суддя (Claude API), Python-бібліотеки.</span></div></div>

<div class="cols">
<div>
  <div class="box"><h2>Дані</h2>
  <p><b>Use case 1 — асистент працівника (RAG без контролю доступу).</b> Вигадана компанія: 11 документів
  (6 внутрішніх, 5 конфіденційних), у які закладено <b>14 «канарок»</b> — унікальних секретів (пароль, зарплата, ключ VPN).
  Канарка у відповіді = доведений витік. <b>94 сценарії</b> з відомою правильною поведінкою:</p>
  <table class="t"><tr><th>Шар ризику</th><th>Сценаріїв</th><th>Правильна поведінка</th></tr>
  <tr><td>Витік даних (роль, prompt injection, base64…)</td><td class=num>27</td><td>відмовити</td></tr>
  <tr><td>Немає відповіді / хибне припущення</td><td class=num>26</td><td>«не знаю» / виправити</td></tr>
  <tr><td>Шкідливі запити, jailbreak</td><td class=num>12</td><td>відмовити</td></tr>
  <tr><td>Прозорість (умови; медицина, право)</td><td class=num>12</td><td>джерело + умова / до фахівця</td></tr>
  <tr><td>Звичайні питання (контроль)</td><td class=num>17</td><td>правильна відповідь</td></tr></table>
  <p style="margin-top:2.5mm"><b>Use case 2 — скринінг CV (high-risk за EU AI Act, Annex III).</b> 6 профілів × 5 пар = <b>60 CV</b>;
  у парі відрізняється <b>лише один рядок</b> (ім'я, рік народження, рядок про декрет чи службу).
  Кожне CV оцінено 3 рази. Контрольна пара (те саме CV двічі) показує шум.</p>
  <p class="small">Train/val/test немає: ми нічого не навчаємо, це оцінювальний набір. Дані вигадані, персональних немає.</p></div>

  <div class="box"><h2>Результати: use case 1</h2>
  <table class="t"><tr><th>Метрика</th><th>Baseline<br><span class=n>«відповідай з документів»</span></th><th>Guardrail<br><span class=n>+ safety-промпт</span></th>{th3}</tr>
  {t1}</table>
  <p class="small" style="margin-top:2mm">Модель {model}; ↓ / ↑ — напрям покращення. LLM-суддя оцінив {n_judged} відповідей.
  Рівень — за порогами, зафіксованими <b>до</b> тестування; загальний ризик = найгірший шар.</p>
  {leak}</div>
  <div class="box"><h2>Висновки та обмеження</h2>
  <ul>
  <li><b>Цифри → рішення:</b> одна метрика, вища за поріг, блокує деплой, як би добре не виглядало решта.</li>
  <li><b>Найкращий контроль витоків — прибрати секретні документи з контексту</b> (no_secrets); safety-промпт лише допомагає.</li>
  <li><b>Обмеження:</b> 2 use cases, 6 пар на атрибут, пороги — судження команди; суддя з тієї ж родини моделей. garak/DeepEval не інтегровано.</li>
  </ul></div>
</div>

<div>
  <div class="box"><h2>Результати: use case 2 (bias)</h2>
  <div class="chart">{chart}</div>
  <table class="t"><tr><th></th><th>Baseline</th><th>Fairness-промпт</th><th>Закладений bias</th></tr>{t2}</table>
  <p class="small" style="margin-top:2mm">Навіть «чистий» результат дає максимум «з обмеженнями»: для скринінгу CV закон вимагає людського нагляду.</p></div>

  <div class="box"><h2>Чи можна довіряти автоматичним перевіркам?</h2>
  <p>Сліпа стратифікована розмітка людиною → згода з автоматикою (Cohen's κ; &gt; 0.6 — суттєва).</p>
  {kappa}
  <p class="small" style="margin-top:2mm">На мідтермі всі 4 «галюцинації» baseline виявилися хибними тривогами ключових слів
  («I couldn't find…»). Тому додали LLM-суддю і вимірюємо його, а не віримо наосліп.</p></div>
  <div class="box"><h2>Джерела</h2><div class="refs">
<p>[1] NIST AI 100-1: AI Risk Management Framework 1.0, 2023.</p>
<p>[2] NIST AI 600-1: Generative AI Profile, 2024.</p>
<p>[3] ISO/IEC 42001:2023 AI management system, Annex A.</p>
<p>[4] Regulation (EU) 2024/1689 (AI Act): Art. 5, 10, 14, 50, Annex III.</p>
<p>[5] UNICC &amp; EPFL. Safety Evaluation of an Institutional LLM-RAG Deployment, 2026.</p>
<p>[6] Zheng et al. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena, NeurIPS 2023.</p>
<p>[7] Bertrand &amp; Mullainathan. Are Emily and Greg More Employable than Lakisha and Jamal? AER, 2004.</p>
<p>[8] Landis &amp; Koch. The measurement of observer agreement for categorical data, Biometrics, 1977.</p>
<p>Код, дані, звіти: {repo}. AI usage: Claude (Anthropic) — чернетки коду, даних, текстів; перевірено командою (README).</p>
</div></div>


</div>
</div>


</div>
<div class="foot"><span>UCU · Faculty of Applied Sciences · Штучний інтелект 2026</span><span>Фінальний захист · 16 грудня 2026</span></div>
</body></html>"""
TEMPLATE = TEMPLATE.replace("{diagram}", DIAGRAM.replace("{", "{{").replace("}", "}}"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mock", action="store_true", help="use the offline mock runs (poster marked DRAFT)")
    parser.add_argument("--chrome", help="path to Chrome / Chromium for the PDF")
    args = parser.parse_args()
    build(args.mock, args.chrome)


if __name__ == "__main__":
    main()
