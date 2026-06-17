"""Offer, price, and date validation."""

from __future__ import annotations

import re
from datetime import date, datetime

from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion


PRICE_PATTERN = re.compile(r"\$\d+(?:\.\d{2})?")
STRICT_PRICE_PATTERN = re.compile(r"\$\d+\.\d{2}")
DATE_PATTERN = re.compile(r"\b\d{2}/\d{2}/\d{4}\b")
PERCENT_PATTERN = re.compile(r"\b\d{1,3}%\b")


class OfferValidator(BaseValidator):
    """Validate offer fields and simple price/date format consistency."""

    priority = 30

    def validate(self, context: dict) -> ValidationResult:
        combined_text = context.get("combined_text", "")
        issues: list[ValidationIssue] = []
        suggestions: list[ValidationSuggestion] = []

        required_fields = self.rules.offer_rules.required_fields
        price_pattern = (
            STRICT_PRICE_PATTERN
            if "$X.XX" in self.rules.offer_rules.allowed_formats
            else PRICE_PATTERN
        )
        if "price" in required_fields and not price_pattern.search(combined_text):
            issues.append(
                ValidationIssue(
                    type="offer_price_missing_or_invalid",
                    severity="high",
                    message="Required price is missing or does not match the allowed price pattern.",
                    evidence={"required_field": "price", "allowed_formats": self.rules.offer_rules.allowed_formats},
                )
            )
            suggestions.append(
                ValidationSuggestion(
                    issue_type="offer_price_missing_or_invalid",
                    message="Use a price format such as '$19.99'.",
                )
            )

        if "discount" in required_fields and not PERCENT_PATTERN.search(combined_text):
            issues.append(
                ValidationIssue(
                    type="offer_discount_missing_or_invalid",
                    severity="medium",
                    message="Required discount percentage is missing.",
                    evidence={"required_field": "discount"},
                )
            )
            suggestions.append(
                ValidationSuggestion(
                    issue_type="offer_discount_missing_or_invalid",
                    message="Add the approved discount percentage to the offer copy.",
                )
            )

        date_matches = DATE_PATTERN.findall(combined_text)
        if "date" in required_fields and not date_matches:
            issues.append(
                ValidationIssue(
                    type="offer_date_missing_or_invalid",
                    severity="high",
                    message="Required offer date is missing or invalid.",
                    evidence={"required_field": "date", "date_format": self.rules.date_rules.format},
                )
            )
            suggestions.append(
                ValidationSuggestion(
                    issue_type="offer_date_missing_or_invalid",
                    message="Add the offer date in MM/DD/YYYY format.",
                )
            )

        if self.rules.date_rules.future_only:
            for value in date_matches:
                parsed = datetime.strptime(value, "%m/%d/%Y").date()
                if parsed <= date.today():
                    issues.append(
                        ValidationIssue(
                            type="offer_date_not_future",
                            severity="high",
                            message="Offer date must be in the future.",
                            evidence={"detected_date": value},
                        )
                    )
                    suggestions.append(
                        ValidationSuggestion(
                            issue_type="offer_date_not_future",
                            message="Update the offer date to a future campaign date.",
                        )
                    )

        return ValidationResult(issues=issues, suggestions=suggestions)
