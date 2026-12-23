"""Deterministic emergency and personal-safety rule engine.

Authoritative safety guardrails that run alongside ML models and NEVER permit
ML predictions or low confidence scores to suppress or downgrade safety flags.
"""

from dataclasses import dataclass

from app.ai.preprocessing import preprocess_complaint_text
from app.models.enums import ComplaintCategory, ComplaintPriority

EMERGENCY_ASSISTANCE_DISCLAIMER = (
    "Campus360 AI is not a substitute for immediate emergency assistance. "
    "For active fire, gas leaks, electric shock, structural collapse, or threats to personal safety, "
    "contact campus security or emergency services immediately."
)

_PRIORITY_RANK: dict[ComplaintPriority, int] = {
    ComplaintPriority.LOW: 0,
    ComplaintPriority.MEDIUM: 1,
    ComplaintPriority.HIGH: 2,
    ComplaintPriority.CRITICAL: 3,
}

# Life-safety & hazardous emergency indicators (English + Romanized Telugu + Telugu script)
CRITICAL_EMERGENCY_KEYWORDS: tuple[str, ...] = (
    "fire",
    "flames",
    "burning smell",
    "smoke",
    "gas leak",
    "gas leakage",
    "lpg leak",
    "electric shock",
    "electrocution",
    "live wire",
    "exposed wire",
    "exposed live",
    "naked wire",
    "short circuit",
    "sparking",
    "electrical spark",
    "electrical sparks",
    "sparks flying",
    "ceiling collapse",
    "roof collapse",
    "wall collapse",
    "structural collapse",
    "structural crack",
    "serious structural damage",
    "unconscious",
    "bleeding",
    "medical emergency",
    "current shock",
    "wire bayata",
    "mantalu",
    "poga",
    "మంటలు",
    "పొగ",
    "కరెంట్ షాక్",
    "గ్యాస్ లీక్",
)

# Personal-safety & harassment cues requiring sensitive restriction and urgent human review
SENSITIVE_HARASSMENT_KEYWORDS: tuple[str, ...] = (
    "harassment",
    "harass",
    "harassing",
    "assault",
    "molest",
    "stalking",
    "ragging",
    "abuse",
    "threatening",
    "threat",
    "weapon",
    "unsafe at night",
    "eve teasing",
    "బెదిరింపు",
    "వేధింపు",
)


@dataclass(frozen=True)
class SafetyEvaluationResult:
    """Deterministic non-ML safety evaluation output."""

    is_sensitive: bool
    requires_immediate_attention: bool
    minimum_priority: ComplaintPriority
    matched_triggers: tuple[str, ...]
    rule_reason: str
    emergency_disclaimer: str = EMERGENCY_ASSISTANCE_DISCLAIMER


def evaluate_deterministic_safety(
    *,
    category: ComplaintCategory | str | None,
    title: str,
    description: str,
) -> SafetyEvaluationResult:
    """Evaluate deterministic emergency and sensitive-safety triggers."""
    clean_blob = preprocess_complaint_text(f"{title} {description}")
    cat_str = category.value if isinstance(category, ComplaintCategory) else (category or "")

    critical_hits = [kw for kw in CRITICAL_EMERGENCY_KEYWORDS if kw in clean_blob]
    harassment_hits = [kw for kw in SENSITIVE_HARASSMENT_KEYWORDS if kw in clean_blob]
    matched = tuple(dict.fromkeys([*critical_hits, *harassment_hits]))

    is_safety_category = cat_str == ComplaintCategory.SAFETY_AND_SECURITY.value
    is_sensitive = is_safety_category or bool(harassment_hits)
    requires_immediate = bool(critical_hits) or bool(harassment_hits) or is_safety_category

    if critical_hits or (harassment_hits and any(w in clean_blob for w in ("threat", "assault", "weapon", "ragging"))):
        min_priority = ComplaintPriority.CRITICAL
        reason = (
            "Critical hazard or immediate safety trigger detected by deterministic rules: "
            + ", ".join(matched[:4])
        )
    elif is_sensitive:
        min_priority = ComplaintPriority.HIGH
        reason = (
            "Safety/sensitive protection rule active; restricted human review required."
            if not matched
            else "Safety/sensitive rule matched: " + ", ".join(matched[:4])
        )
    else:
        min_priority = ComplaintPriority.MEDIUM
        reason = "No deterministic critical or sensitive safety trigger matched."

    return SafetyEvaluationResult(
        is_sensitive=is_sensitive,
        requires_immediate_attention=requires_immediate,
        minimum_priority=min_priority,
        matched_triggers=matched,
        rule_reason=reason,
    )


def merge_priority_with_safety(
    predicted_priority: ComplaintPriority,
    safety_result: SafetyEvaluationResult,
) -> tuple[ComplaintPriority, bool]:
    """Never let an ML prediction downgrade a deterministic safety floor."""
    if not safety_result.requires_immediate_attention:
        return predicted_priority, False

    if _PRIORITY_RANK[predicted_priority] < _PRIORITY_RANK[safety_result.minimum_priority]:
        return safety_result.minimum_priority, True
    return predicted_priority, False
