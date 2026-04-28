import re
from fractions import Fraction
from typing import Any

from .utils import normalize_text, parse_numbers


def check_answer(check: dict[str, Any], answer: str) -> dict[str, Any]:
    if not isinstance(check, dict):
        raise RuntimeError("Step check is missing.")

    if not isinstance(answer, str) or len(answer.strip()) == 0:
        return {"correct": False, "feedback": "Type an answer before moving on."}

    check_type = check.get("type")
    if check_type == "numeric":
        return check_numeric_answer(check, answer)
    if check_type == "number_set":
        return check_number_set_answer(check, answer)
    if check_type == "exact":
        return check_exact_answer(check, answer)
    if check_type == "fraction":
        return check_fraction_answer(check, answer)
    if check_type == "text_contains":
        return check_text_contains_answer(check, answer)
    if check_type == "non_empty":
        correct = len(answer.strip()) >= check.get("minLength", 1)
        return {
            "correct": correct,
            "feedback": "That is enough to keep going." if correct else "Add a little more detail.",
        }

    raise RuntimeError(f"Unsupported step check type: {check_type}")


def check_numeric_answer(check: dict[str, Any], answer: str) -> dict[str, Any]:
    numbers = parse_numbers(answer)
    value = numbers[0] if len(numbers) == 1 else parse_float(answer.strip())
    expected = float(check["value"])
    tolerance = check.get("tolerance", 0.000001)
    correct = value is not None and abs(value - expected) <= tolerance

    return {
        "correct": correct,
        "feedback": "Correct. That unlocks the next step."
        if correct
        else "Not yet. Recheck the calculation.",
    }


def check_number_set_answer(check: dict[str, Any], answer: str) -> dict[str, Any]:
    actual = sorted(parse_numbers(answer))
    expected = sorted(check["values"])
    correct = len(actual) == len(expected) and all(
        actual_value == expected[index] for index, actual_value in enumerate(actual)
    )

    return {
        "correct": correct,
        "feedback": "Correct. Those are the needed numbers."
        if correct
        else "Not yet. Identify the numbers in the problem.",
    }


def check_exact_answer(check: dict[str, Any], answer: str) -> dict[str, Any]:
    actual = normalize_text(answer)
    allowed = [normalize_text(value) for value in check.get("accept", [check.get("value")])]
    correct = actual in allowed

    return {
        "correct": correct,
        "feedback": "Correct. That is the right idea."
        if correct
        else "Not yet. Think about the operation this step asks for.",
    }


def check_fraction_answer(check: dict[str, Any], answer: str) -> dict[str, Any]:
    actual = parse_fraction(answer)
    expected = normalize_fraction(check["numerator"], check["denominator"])
    correct = (
        actual is not None
        and actual["numerator"] == expected["numerator"]
        and actual["denominator"] == expected["denominator"]
    )

    return {
        "correct": correct,
        "feedback": "Correct. That fraction works."
        if correct
        else "Not yet. Check the numerator and denominator.",
    }


def check_text_contains_answer(check: dict[str, Any], answer: str) -> dict[str, Any]:
    actual = normalize_text(answer)
    missing = [term for term in check["terms"] if normalize_text(term) not in actual]
    correct = len(missing) == 0

    return {
        "correct": correct,
        "feedback": "Correct. That explanation is clear enough."
        if correct
        else "Not yet. Include the key math idea in your explanation.",
    }


def parse_fraction(value: Any) -> dict[str, int] | None:
    match = re.search(r"(-?\d+)\s*/\s*(-?\d+)", str(value or ""))
    if not match:
        return None
    return normalize_fraction(int(match.group(1)), int(match.group(2)))


def normalize_fraction(numerator: int | float, denominator: int | float) -> dict[str, int]:
    if denominator == 0:
        raise RuntimeError("Fraction denominator cannot be zero.")

    fraction = Fraction(numerator) / Fraction(denominator)
    return {
        "numerator": fraction.numerator,
        "denominator": fraction.denominator,
    }


def parse_float(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None
