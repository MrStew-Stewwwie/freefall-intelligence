"""Property-level verification helpers for computer-use tasks.

These helpers are deliberately side-effect free. They let planners and
application adapters describe the intended state, rank visible controls, and
check observed values without performing input or bypassing the safety gate.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class DesiredProperty:
    """One property the task intends to change, plus values to preserve."""

    target: str
    property_name: str
    expected_value: str
    preserve: tuple[str, ...] = ()


@dataclass(frozen=True)
class TargetMatch:
    """A ranked candidate from an accessibility element table."""

    element: dict[str, Any]
    score: int
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class VerificationResult:
    """Read-back result for a desired property."""

    verified: bool
    expected: str
    actual: str | None
    reason: str


def _normalise(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    return " ".join(text.casefold().split())


def _labels(element: dict[str, Any]) -> tuple[str, ...]:
    return tuple(
        _normalise(element.get(key))
        for key in ("title", "label", "placeholder", "id", "help", "ancestor")
        if _normalise(element.get(key))
    )


def rank_targets(
    elements: Iterable[dict[str, Any]],
    *,
    target: str,
    property_name: str,
) -> list[TargetMatch]:
    """Rank editable, enabled controls for a named property.

    Exact target-label matches outrank partial matches. Non-editable text,
    disabled controls, and unrelated roles are not treated as safe field
    candidates. The function never chooses a target; callers must handle ties.
    """
    wanted = _normalise(target)
    prop = _normalise(property_name)
    matches: list[TargetMatch] = []
    editable_roles = {
        "axtextfield", "axtextarea", "axsearchfield", "axcombobox",
        "textfield", "textarea", "searchfield", "combobox",
    }
    for element in elements:
        if element.get("enabled") is False or element.get("editable") is False:
            continue
        role = _normalise(element.get("role"))
        if role not in editable_roles and element.get("editable") is not True:
            continue
        labels = _labels(element)
        score = 0
        reasons: list[str] = []
        for label in labels:
            if label == wanted:
                score = max(score, 100)
                reasons.append("exact target label")
            elif wanted and (wanted in label or label in wanted):
                score = max(score, 60)
                reasons.append("partial target label")
        if prop and any(prop in label for label in labels):
            score += 15
            reasons.append("property label match")
        if role in {"axtextfield", "axtextarea", "axsearchfield", "axcombobox"}:
            score += 5
            reasons.append("editable control role")
        if score:
            matches.append(TargetMatch(element=element, score=score, reasons=tuple(dict.fromkeys(reasons))))
    return sorted(matches, key=lambda match: (-match.score, str(match.element.get("n", ""))))


def unique_best_target(matches: Iterable[TargetMatch], *, minimum_score: int = 60) -> TargetMatch | None:
    """Return a target only when the best candidate is sufficiently clear."""
    ranked = list(matches)
    if not ranked or ranked[0].score < minimum_score:
        return None
    if len(ranked) > 1 and ranked[0].score == ranked[1].score:
        return None
    return ranked[0]


def verify_property(expected: str, actual: Any, *, property_name: str = "value") -> VerificationResult:
    """Compare a read-back value with the requested value.

    Missing values are never considered success. Matching is Unicode-aware,
    case-insensitive, and whitespace-normalized; callers should supply
    canonical representations for dates, times, and other structured values.
    """
    if actual is None:
        return VerificationResult(False, expected, None, f"{property_name} could not be read back")
    actual_text = str(actual)
    ok = _normalise(expected) == _normalise(actual_text)
    reason = "value matches requested state" if ok else f"{property_name} does not match requested state"
    return VerificationResult(ok, expected, actual_text, reason)


def preserved_values_match(before: dict[str, Any], after: dict[str, Any], fields: Iterable[str]) -> bool:
    """Check that unrelated fields listed by the plan remain unchanged."""
    return all(before.get(field) == after.get(field) for field in fields)
