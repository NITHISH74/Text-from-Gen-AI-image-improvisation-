"""TAGAN public API."""

from tagan.client import TAGAN
from tagan.core.analyzer import analyze_creative


def review_reasons(report: dict) -> list[str]:
    """Explain review conditions without changing raw scores or report status."""
    reasons = []
    if not report.get("extracted_text"):
        reasons.append("no_text_observed")
    if report.get("status") != "pass":
        reasons.append("creative_requires_review")
    policy = report.get("policy_validation")
    if policy and policy.get("status") != "pass":
        reasons.append("policy_requires_review")
    return reasons


def fix_creative(*args, **kwargs):
    """Run TAGAN's complete validation and auto-fix pipeline."""

    from tagan.auto_fix.engine import fix_creative as _fix_creative

    return _fix_creative(*args, **kwargs)


def fix(*args, **kwargs):
    """Alias for fix_creative."""

    return fix_creative(*args, **kwargs)

__all__ = ["TAGAN", "analyze_creative", "fix", "fix_creative", "review_reasons"]
