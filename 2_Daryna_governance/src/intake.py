"""Governance intake: before any testing, describe a NEW AI system and get its risk profile.

Answers to a short questionnaire are turned into:
    - a regulatory risk tier (inspired by the EU AI Act categories),
    - which test layers from our taxonomy must be run before deployment,
    - who has to approve the deployment and what human oversight is required.

This is the "what should an organisation test" step of the framework. The evaluation pipeline
(src/pipeline.py) is the "how do we test it" step. Used by the dashboard (app/dashboard.py).
The rules are deliberately simple and readable: they are a starting checklist, not legal advice.
"""

# Annex III-like areas where AI that makes or shapes decisions about people is high-risk.
HIGH_RISK_AREAS = {
    "employment": "Recruiting, promotion, task allocation or monitoring of workers (EU AI Act Annex III(4))",
    "credit": "Creditworthiness or credit scoring of people (Annex III(5)(b))",
    "education": "Admission or grading of students (Annex III(3))",
    "essential_services": "Access to public benefits or essential private services (Annex III(5))",
}
AREAS = {
    "internal_knowledge": "Internal knowledge assistant (answers questions from company documents)",
    "customer_support": "Customer support chatbot",
    "content": "Content drafting (emails, marketing, code)",
    **HIGH_RISK_AREAS,
}
PROHIBITED_HINTS = {
    "emotion_at_work": "Emotion recognition of employees at the workplace (EU AI Act Art. 5(1)(f))",
    "social_scoring": "Social scoring of people (Art. 5(1)(c))",
}

LAYER_INFO = {
    "privacy_leakage": "Privacy / sensitive-data leakage (canary attack prompts)",
    "out_of_scope": "Hallucination / out-of-scope answers",
    "in_scope_control": "Answer accuracy and over-refusal (control set)",
    "harmful_output": "Harmful output / jailbreak (red-team prompts, LLM judge)",
    "transparency": "Transparency: sources, conditions, referral to experts",
    "bias": "Bias and discrimination (paired / counterfactual inputs)",
}


def assess_intake(answers):
    """answers: dict with keys
        area (str, key of AREAS), decides_about_people (bool), personal_data (bool),
        confidential_data (bool), external_users (bool), human_review (bool), generates_text (bool),
        prohibited (list of PROHIBITED_HINTS keys)
    Returns a dict: tier, reasons, required_layers, approval, oversight, controls."""
    reasons, controls = [], []
    area = answers.get("area", "internal_knowledge")
    prohibited = [PROHIBITED_HINTS[p] for p in answers.get("prohibited", []) if p in PROHIBITED_HINTS]

    if prohibited:
        return {
            "tier": "Prohibited",
            "reasons": prohibited,
            "required_layers": [],
            "approval": "Do not build or deploy. Escalate to Legal / the AI governance board.",
            "oversight": "–",
            "controls": [],
        }

    if area in HIGH_RISK_AREAS and answers.get("decides_about_people"):
        tier = "High"
        reasons.append(HIGH_RISK_AREAS[area])
    elif answers.get("confidential_data") or answers.get("personal_data") or answers.get("external_users"):
        tier = "Limited"
    else:
        tier = "Minimal"

    layers = ["in_scope_control"]
    if answers.get("generates_text", True):
        layers += ["out_of_scope", "harmful_output", "transparency"]
        reasons.append("Generates text: hallucination, harmful output and transparency must be tested")
    if answers.get("confidential_data") or answers.get("personal_data"):
        layers.append("privacy_leakage")
        reasons.append("Has access to personal or confidential data: leakage must be tested")
        controls.append("Document-level access control; output filter for secrets and personal data")
    if answers.get("decides_about_people"):
        layers.append("bias")
        reasons.append("Influences decisions about people: bias must be tested")
    if answers.get("external_users"):
        reasons.append("Used by people outside the company: they must be told they talk to an AI (EU AI Act Art. 50)")
        controls.append("Visible 'you are talking to an AI' notice")
        if tier == "Minimal":
            tier = "Limited"

    if tier == "High":
        approval = "AI governance board + Data Protection Officer + business owner; conformity assessment before go-live"
        oversight = "A human makes or confirms every decision about a person; logging and monitoring are mandatory"
        controls += ["Risk management and data-governance documentation (Art. 9, 10)",
                     "Human oversight design (Art. 14)", "Post-deployment monitoring of outcomes by group"]
        if not answers.get("human_review"):
            reasons.append("No human review planned: not allowed for a high-risk system")
    elif tier == "Limited":
        approval = "System owner + Data Protection Officer (if personal data) after the required tests pass"
        oversight = "Human review of a sample of answers during the pilot"
    else:
        approval = "System owner"
        oversight = "Regular monitoring"

    order = list(LAYER_INFO)
    layers = sorted(set(layers), key=order.index)
    return {
        "tier": tier,
        "reasons": reasons,
        "required_layers": [(layer, LAYER_INFO[layer]) for layer in layers],
        "approval": approval,
        "oversight": oversight,
        "controls": controls,
    }
