POLICY_VERSION = "1.0.0"

WEIGHTS = {
    "urgency": 6,
    "importance": 5,
    "consequence": 6,
    "deadline": 3,
}

PRIORITY_THRESHOLDS = {
    "p0": 80,
    "p1": 60,
    "p2": 30,
    "p3": 0,
}

CRITICAL_CONDITION = {
    "minimum_urgency": 4,
    "minimum_consequence": 5,
}

ESCALATION_SENSITIVITIES = {
    "safety",
    "security",
}

REVIEW_SENSITIVITIES = {
    "personal",
    "legal",
    "financial",
    "safety",
    "security",
}