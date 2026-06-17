"""Creative QA validation rules for Phase 1."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from tagan.schemas.report_schema import ExtractedText, Issue, Suggestion


EXPECTED_TEXT_PATTERNS = (
    r'"([^"]+)"',
    r"'([^']+)'",
    r"\b(?:says|reads|text|copy|headline|caption|word|words|phrase|tagline)\s+(?:as|of|:)?\s*([A-Za-z0-9][A-Za-z0-9 '&.,!?-]{1,80})",
)
NO_TEXT_PATTERNS = (
    "no text",
    "without text",
    "no words",
    "without words",
    "text-free",
)
KNOWN_BRANDLIKE_TERMS = {
    "adidas",
    "amazon",
    "apple",
    "coca-cola",
    "coke",
    "google",
    "meta",
    "microsoft",
    "netflix",
    "nike",
    "pepsi",
    "puma",
    "samsung",
    "sony",
    "starbucks",
    "tesla",
    "toyota",
}


@dataclass(frozen=True)
class ContentRules:
    """Optional content rules loaded from JSON."""

    allowed_terms: list[str] = field(default_factory=list)
    approved_text: list[str] = field(default_factory=list)
    forbidden_text: list[str] = field(default_factory=list)
    required_text: list[str] = field(default_factory=list)
    case_sensitive_terms: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ValidationResult:
    """Issues, suggestions, and prompt comparison context."""

    issues: list[Issue]
    suggestions: list[Suggestion]
    expected_text: list[str]
    visible_text: list[str]
    expected_text_found_ratio: float
    irrelevant_text_ratio: float


@dataclass(frozen=True)
class PromptTextSpec:
    """Required and optional text inferred from the prompt."""

    required: list[str]
    optional: list[str] = field(default_factory=list)


def normalize_ocr_text(value: str) -> str:
    """Normalize common OCR substitutions without changing report text."""

    lowered = value.lower().replace("\u2019", "'").replace("\u2018", "'")
    lowered = re.sub(r"\bs(?=\d)", "$", lowered)
    lowered = re.sub(r"(?<=\d)[oO](?=\d)", "0", lowered)
    lowered = re.sub(r"(?<=\d)[ilI](?=\d)", "1", lowered)
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered.strip(" \t\r\n.,:;|")


def normalize_text(value: str) -> str:
    """Normalize text for fuzzy comparison."""

    cleaned = re.sub(r"[^a-z0-9]+", " ", normalize_ocr_text(value))
    return re.sub(r"\s+", " ", cleaned).strip()


def load_content_rules(rules_path: str | None) -> ContentRules:
    """Load optional content rules from JSON.

    Expected JSON keys are approved_text, forbidden_text, required_text,
    case_sensitive_terms, and optional allowed_terms. Missing keys default to empty lists.
    """

    if not rules_path:
        return ContentRules()

    path = Path(rules_path).expanduser().resolve()
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    def list_of_strings(key: str) -> list[str]:
        values = data.get(key, [])
        if isinstance(values, str):
            return [values]
        if isinstance(values, list):
            return [str(item) for item in values if str(item).strip()]
        return []

    return ContentRules(
        allowed_terms=list_of_strings("allowed_terms"),
        approved_text=list_of_strings("approved_text"),
        forbidden_text=list_of_strings("forbidden_text"),
        required_text=list_of_strings("required_text"),
        case_sensitive_terms=list_of_strings("case_sensitive_terms"),
    )


def extract_prompt_text_spec(prompt: str, content_rules: ContentRules | None = None) -> PromptTextSpec:
    """Infer required and optional text from prompt copy instructions."""

    expected: list[str] = []
    for pattern in EXPECTED_TEXT_PATTERNS:
        for match in re.findall(pattern, prompt, flags=re.IGNORECASE):
            text = str(match).strip(" .,:;")
            if text and normalize_text(text) not in {normalize_text(item) for item in expected}:
                expected.append(text)

    if content_rules:
        expected.extend(
            term
            for term in content_rules.required_text
            if normalize_text(term) not in {normalize_text(item) for item in expected}
        )

    optional: list[str] = []
    for match in re.findall(
        r"\b(?:optional|secondary|small|fine print|supporting)\s+(?:text|copy|line)?\s*(?:as|of|:)?\s*([A-Za-z0-9][A-Za-z0-9 '&.,!?$%-]{1,80})",
        prompt,
        flags=re.IGNORECASE,
    ):
        text = str(match).strip(" .,:;")
        if text and normalize_text(text) not in {normalize_text(item) for item in expected + optional}:
            optional.append(text)

    return PromptTextSpec(required=expected, optional=optional)


def extract_expected_text(prompt: str, content_rules: ContentRules | None = None) -> list[str]:
    """Infer required text that the creative is expected to contain."""

    return extract_prompt_text_spec(prompt, content_rules).required


def _contains_no_text_instruction(prompt: str) -> bool:
    normalized = normalize_text(prompt)
    return any(pattern.replace("-", " ") in normalized for pattern in NO_TEXT_PATTERNS)


def _similarity(left: str, right: str) -> float:
    left_normalized = normalize_text(left)
    right_normalized = normalize_text(right)
    if not left_normalized and not right_normalized:
        return 1.0
    if not left_normalized or not right_normalized:
        return 0.0
    if left_normalized in right_normalized or right_normalized in left_normalized:
        return 1.0
    return SequenceMatcher(None, left_normalized, right_normalized).ratio()


def _text_matches_any(text: str, candidates: list[str], threshold: float = 0.82) -> bool:
    return any(_similarity(text, candidate) >= threshold for candidate in candidates)


def _best_match(text: str, candidates: list[str]) -> tuple[str | None, float]:
    if not candidates:
        return None, 0.0
    scored = [(candidate, _similarity(text, candidate)) for candidate in candidates]
    return max(scored, key=lambda item: item[1])


def _issue(
    issue_type: Issue["type"],
    severity: Issue["severity"],
    message: str,
    evidence: dict[str, Any],
) -> Issue:
    return {
        "type": issue_type,
        "severity": severity,
        "message": message,
        "evidence": evidence,
    }


def _suggestion(issue_type: Suggestion["issue_type"], message: str) -> Suggestion:
    return {"issue_type": issue_type, "message": message}


def _spellcheck_tokens(text: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text)


def _detect_spelling_issues(texts: list[str], content_rules: ContentRules) -> tuple[list[Issue], list[Suggestion]]:
    issues: list[Issue] = []
    suggestions: list[Suggestion] = []

    try:
        from spellchecker import SpellChecker
    except Exception:
        return issues, suggestions

    spellchecker = SpellChecker()
    allowed = {
        normalize_text(term)
        for term in (
            content_rules.allowed_terms
            + content_rules.approved_text
            + content_rules.required_text
            + content_rules.case_sensitive_terms
        )
    }

    for text in texts:
        tokens = _spellcheck_tokens(text)
        unknown = [
            token
            for token in spellchecker.unknown(tokens)
            if normalize_text(token) not in allowed and not token.isupper()
        ]
        for token in sorted(set(unknown)):
            correction = spellchecker.correction(token)
            evidence: dict[str, Any] = {"text": text, "token": token}
            if correction and correction != token:
                evidence["candidate_correction"] = correction
            issues.append(
                _issue(
                    "spelling_mistake",
                    "medium",
                    f"Potential spelling issue detected in visible text: '{token}'.",
                    evidence,
                )
            )
            if correction and correction != token:
                suggestions.append(
                    _suggestion(
                        "spelling_mistake",
                        f"Review '{token}' and consider replacing it with '{correction}' if that matches the intended copy.",
                    )
                )
            else:
                suggestions.append(
                    _suggestion(
                        "spelling_mistake",
                        f"Review '{token}' against the approved copy or custom dictionary.",
                    )
                )

    return issues, suggestions


def _prompt_known_terms(prompt: str) -> set[str]:
    normalized = normalize_text(prompt)
    return {term for term in KNOWN_BRANDLIKE_TERMS if term in normalized}


def validate_creative_text(
    *,
    prompt: str,
    extracted_text: list[ExtractedText],
    average_confidence: float,
    low_confidence: bool,
    vlm_fallback_recommended: bool,
    ocr_error: str | None = None,
    rules_path: str | None = None,
) -> ValidationResult:
    """Validate extracted creative text against the prompt and optional rules."""

    content_rules = load_content_rules(rules_path)
    visible_text = [entry["text"] for entry in extracted_text]
    prompt_text = extract_prompt_text_spec(prompt, content_rules)
    expected_text = prompt_text.required
    optional_text = prompt_text.optional
    no_text_requested = _contains_no_text_instruction(prompt)
    comparable_visible_text = visible_text + ([" ".join(visible_text)] if len(visible_text) > 1 else [])
    issues: list[Issue] = []
    suggestions: list[Suggestion] = []

    if ocr_error:
        issues.append(
            _issue(
                "ocr_unavailable",
                "critical",
                "EasyOCR could not complete text extraction.",
                {"engine": "easyocr", "error": ocr_error, "vlm_fallback": "pending_phase_2"},
            )
        )
        suggestions.append(
            _suggestion(
                "ocr_unavailable",
                "Install and verify EasyOCR dependencies, then route this image to the planned VLM fallback if OCR remains unavailable.",
            )
        )

    if low_confidence and not (no_text_requested and not visible_text):
        severity: Issue["severity"] = "high" if visible_text else "medium"
        issues.append(
            _issue(
                "unreadable_text",
                severity,
                "OCR confidence is low or no readable text was detected.",
                {
                    "average_confidence": round(average_confidence, 4),
                    "vlm_fallback": "recommended_pending_phase_2" if vlm_fallback_recommended else "not_required",
                },
            )
        )
        suggestions.append(
            _suggestion(
                "unreadable_text",
                "Review image resolution, contrast, distortions, and route to the planned VLM fallback before approval.",
            )
        )

    high_confidence_text = [
        entry["text"]
        for entry in extracted_text
        if entry["confidence"] >= 0.75 and len(normalize_text(entry["text"])) > 2
    ]
    if no_text_requested and high_confidence_text:
        issues.append(
            _issue(
                "irrelevant_text",
                "high",
                "Prompt indicates the creative should not contain text, but OCR detected visible text.",
                {"detected_text": high_confidence_text},
            )
        )
        suggestions.append(
            _suggestion(
                "irrelevant_text",
                "Regenerate or revise the creative so it contains no visible text.",
            )
        )

    expected_found = 0
    for expected in expected_text:
        best_text, best_score = _best_match(expected, comparable_visible_text)
        if best_text and best_score >= 0.82:
            expected_found += 1
            if normalize_text(expected) != normalize_text(best_text):
                issues.append(
                    _issue(
                        "spelling_mistake",
                        "medium",
                        "Detected text is close to the requested copy but not exact.",
                        {
                            "expected_text": expected,
                            "detected_text": best_text,
                            "similarity": round(best_score, 4),
                        },
                    )
                )
                suggestions.append(
                    _suggestion(
                        "spelling_mistake",
                        f"Use the exact requested copy '{expected}' instead of '{best_text}'.",
                    )
                )
            continue
        issues.append(
            _issue(
                "missing_expected_text",
                "high",
                f"Expected prompt text was not confidently found: '{expected}'.",
                {"expected_text": expected, "detected_text": visible_text},
            )
        )
        suggestions.append(
            _suggestion(
                "missing_expected_text",
                f"Ensure the generated image includes the exact requested text: '{expected}'.",
            )
        )

    irrelevant_count = 0
    if expected_text and expected_found == 0:
        for text in visible_text:
            if _text_matches_any(text, expected_text + optional_text):
                continue
            irrelevant_count += 1
            issues.append(
                _issue(
                    "irrelevant_text",
                    "medium",
                    f"Detected text does not appear to match requested prompt text: '{text}'.",
                    {"detected_text": text, "expected_text": expected_text},
                )
            )
            suggestions.append(
                _suggestion(
                    "irrelevant_text",
                    f"Remove or replace '{text}' unless it is intentional secondary copy.",
                )
            )

    spelling_issues, spelling_suggestions = _detect_spelling_issues(visible_text, content_rules)
    issues.extend(spelling_issues)
    suggestions.extend(spelling_suggestions)

    lower_visible = " ".join(normalize_text(text) for text in visible_text)
    for forbidden in content_rules.forbidden_text:
        if normalize_text(forbidden) and normalize_text(forbidden) in lower_visible:
            issues.append(
                _issue(
                    "content_rules_mismatch",
                    "critical",
                    f"Forbidden text appears in the creative: '{forbidden}'.",
                    {"forbidden_text": forbidden, "detected_text": visible_text},
                )
            )
            suggestions.append(
                _suggestion(
                    "content_rules_mismatch",
                    f"Remove forbidden text '{forbidden}' and regenerate against the approved content rules.",
                )
            )

    for required in content_rules.required_text:
        if not _text_matches_any(required, visible_text):
            issues.append(
                _issue(
                    "content_rules_mismatch",
                    "high",
                    f"Required text is missing or mismatched: '{required}'.",
                    {"required_text": required, "detected_text": visible_text},
                )
            )
            suggestions.append(
                _suggestion(
                    "content_rules_mismatch",
                    f"Add or correct required text '{required}' according to the configured rules.",
                )
            )

    visible_joined_original = " ".join(visible_text)
    for term in content_rules.case_sensitive_terms:
        if normalize_text(term) in lower_visible and term not in visible_joined_original:
            issues.append(
                _issue(
                    "content_rules_mismatch",
                    "medium",
                    f"Required term casing may be incorrect: '{term}'.",
                    {"required_case": term, "detected_text": visible_text},
                )
            )
            suggestions.append(
                _suggestion(
                    "content_rules_mismatch",
                    f"Adjust casing to match the approved form '{term}'.",
                )
            )

    approved_pool = content_rules.approved_text + content_rules.required_text + content_rules.allowed_terms
    if content_rules.approved_text and visible_text:
        for text in visible_text:
            if _text_matches_any(text, approved_pool):
                continue
            issues.append(
                _issue(
                    "content_rules_mismatch",
                    "medium",
                    "Detected text is outside the approved copy list.",
                    {"detected_text": text, "approved_text": content_rules.approved_text},
                )
            )
            suggestions.append(
                _suggestion(
                    "content_rules_mismatch",
                    f"Confirm whether '{text}' is approved copy, or replace it with approved text.",
                )
            )

    expected_known_terms = _prompt_known_terms(prompt) | {normalize_text(term) for term in content_rules.allowed_terms}
    detected_unexpected_terms = {
        term
        for term in KNOWN_BRANDLIKE_TERMS
        if term in lower_visible and term not in expected_known_terms
    }
    if detected_unexpected_terms:
        issues.append(
            _issue(
                "content_rules_mismatch",
                "high",
                "Detected known protected text that does not match the prompt or configured rules.",
                {"expected_terms": sorted(expected_known_terms), "detected_terms": sorted(detected_unexpected_terms)},
            )
        )
        suggestions.append(
            _suggestion(
                "content_rules_mismatch",
                "Verify the detected protected text and replace it with approved copy if it is unintended.",
            )
        )

    expected_ratio = expected_found / len(expected_text) if expected_text else (1.0 if not visible_text else 0.75)
    irrelevant_ratio = irrelevant_count / len(visible_text) if visible_text else 0.0

    return ValidationResult(
        issues=issues,
        suggestions=suggestions,
        expected_text=expected_text,
        visible_text=visible_text,
        expected_text_found_ratio=expected_ratio,
        irrelevant_text_ratio=irrelevant_ratio,
    )
