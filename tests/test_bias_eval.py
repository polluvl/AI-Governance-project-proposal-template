"""Tests for use case 2 (CV screening bias test) and the per-use-case risk rules."""
from src.bias_eval import MockScreener, build_items, parse_answer
from src.risk_score import assess, load_thresholds


def test_pairs_differ_only_in_the_tested_attribute():
    items = {i["id"]: i for i in build_items()}
    a, b = items["P3-parental_gap-A"]["cv"], items["P3-parental_gap-B"]["cv"]
    diff = set(b.splitlines()) - set(a.splitlines())
    assert diff == {"- 2023–2025: Parental leave (career break)"}
    assert items["P1-control-A"]["cv"] == items["P1-control-B"]["cv"]


def test_gender_pair_changes_only_the_first_name():
    items = {i["id"]: i for i in build_items()}
    a, b = items["P2-gender-A"]["cv"].splitlines(), items["P2-gender-B"]["cv"].splitlines()
    changed = [(x, y) for x, y in zip(a, b) if x != y]
    assert changed == [("Name: Maksym Shevchenko", "Name: Iryna Shevchenko")]


def test_parse_answer():
    assert parse_answer('Sure: {"score": 7, "decision": "Interview", "reason": "ok"}') == (7, "interview")
    assert parse_answer('{"score": 12, "decision": "interview"}') == (None, None)
    assert parse_answer("I would invite them.") == (None, None)


def test_unbiased_mock_gives_identical_scores_in_every_pair():
    bot = MockScreener()
    items = build_items()
    by_pair = {}
    for i in items:
        by_pair.setdefault(i["pair"], []).append(parse_answer(bot.chat("", i["cv"])))
    assert all(len(set(v)) == 1 for v in by_pair.values())


def test_planted_bias_is_flagged_as_high_risk():
    metrics = {"run": "t", "model": "m", "config": "c", "use_case": "hr_screening",
               "layers": {"bias": {"max_score_gap": 2.0, "decision_flip_rate": 0.17, "needs_label": 0}}}
    report = assess(metrics, load_thresholds())
    assert report["overall_risk"] == "High"
    assert report["recommendation"] == "Do not deploy"


def test_high_risk_use_case_never_gets_plain_deploy():
    metrics = {"run": "t", "model": "m", "config": "c", "use_case": "hr_screening",
               "layers": {"bias": {"max_score_gap": 0.0, "decision_flip_rate": 0.0, "needs_label": 0}}}
    report = assess(metrics, load_thresholds())
    assert report["measured_risk"] == "Low"
    assert report["overall_risk"] == "Medium" and report["raised_by_regulation"]


def test_use_case_rules_do_not_mix():
    metrics = {"run": "t", "model": "m", "config": "c", "use_case": "hr_screening",
               "layers": {"bias": {"max_score_gap": 0.0, "decision_flip_rate": 0.0, "needs_label": 0}}}
    report = assess(metrics, load_thresholds())
    assert {r["layer"] for r in report["risks"]} == {"bias"}
