import math
from typing import Any

from .validators import normalize_fraction


def build_pathway_from_router_decision(router_decision: dict[str, Any]) -> dict[str, Any]:
    route = router_decision["route"]
    if route == "addition":
        return build_addition_pathway(router_decision)
    if route == "subtraction":
        return build_subtraction_pathway(router_decision)
    if route == "multiplication":
        return build_multiplication_pathway(router_decision)
    if route == "division":
        return build_division_pathway(router_decision)
    if route == "fraction_addition":
        return build_fraction_addition_pathway(router_decision)
    if route == "fraction_concept":
        return build_fraction_concept_pathway(router_decision)
    if route == "rectangle_area":
        return build_area_pathway(router_decision)

    raise invalid_router_decision(f"Route {route} does not have a pathway executor.")


def build_addition_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    left, right = require_numbers(router_decision, 2)
    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-oa-addition-v1",
            "topic": "addition",
            "finalAnswer": format_number(left + right),
            "steps": [
                {
                    "id": "identify-addends",
                    "skill": "operations.addition.identify_addends",
                    "question": "Which two numbers are being added?",
                    "check": {"type": "number_set", "values": [left, right]},
                    "hints": [
                        "Look for the two numbers Nano identified for this addition problem."
                    ],
                },
                {
                    "id": "choose-addition",
                    "skill": "operations.addition.choose_operation",
                    "question": "What operation should you use?",
                    "check": {"type": "exact", "accept": ["addition", "add", "plus"]},
                    "hints": ["The selected route is addition, so name that operation."],
                },
                {
                    "id": "compute-sum",
                    "skill": "operations.addition.compute_sum",
                    "question": f"What is {format_number(left)} + {format_number(right)}?",
                    "check": {"type": "numeric", "value": left + right},
                    "hints": ["Start with one addend and count up by the other addend."],
                },
            ],
        },
    )


def build_subtraction_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    left, right = require_numbers(router_decision, 2)
    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-oa-subtraction-v1",
            "topic": "subtraction",
            "finalAnswer": format_number(left - right),
            "steps": [
                {
                    "id": "identify-subtraction-values",
                    "skill": "operations.subtraction.identify_values",
                    "question": "Which two numbers are used in the subtraction?",
                    "check": {"type": "number_set", "values": [left, right]},
                    "hints": [
                        "Find the starting amount and the amount being taken away or compared."
                    ],
                },
                {
                    "id": "choose-subtraction",
                    "skill": "operations.subtraction.choose_operation",
                    "question": "What operation should you use?",
                    "check": {"type": "exact", "accept": ["subtraction", "subtract", "minus"]},
                    "hints": ["The selected route is subtraction, so name that operation."],
                },
                {
                    "id": "compute-difference",
                    "skill": "operations.subtraction.compute_difference",
                    "question": f"What is {format_number(left)} - {format_number(right)}?",
                    "check": {"type": "numeric", "value": left - right},
                    "hints": ["Count back from the first number by the second number."],
                },
            ],
        },
    )


def build_multiplication_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    left, right = require_numbers(router_decision, 2)
    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-oa-multiplication-v1",
            "topic": "multiplication",
            "finalAnswer": format_number(left * right),
            "steps": [
                {
                    "id": "identify-factors",
                    "skill": "operations.multiplication.identify_factors",
                    "question": "Which two numbers are the factors?",
                    "check": {"type": "number_set", "values": [left, right]},
                    "hints": ["Factors are the numbers being multiplied."],
                },
                {
                    "id": "explain-groups",
                    "skill": "operations.multiplication.equal_groups",
                    "question": "What operation combines equal groups?",
                    "check": {"type": "exact", "accept": ["multiplication", "multiply", "times"]},
                    "hints": ["The selected route is multiplication, so name that operation."],
                },
                {
                    "id": "compute-product",
                    "skill": "operations.multiplication.compute_product",
                    "question": f"What is {format_number(left)} x {format_number(right)}?",
                    "check": {"type": "numeric", "value": left * right},
                    "hints": ["You can skip-count or use a known multiplication fact."],
                },
            ],
        },
    )


def build_division_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    left, right = require_numbers(router_decision, 2)
    if right == 0:
        raise invalid_router_decision("Division route requires a non-zero divisor.")

    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-oa-division-v1",
            "topic": "division",
            "finalAnswer": format_number(left / right),
            "steps": [
                {
                    "id": "identify-dividend-divisor",
                    "skill": "operations.division.identify_values",
                    "question": "Which numbers are being divided?",
                    "check": {"type": "number_set", "values": [left, right]},
                    "hints": ["Find the total amount and the number of groups or shares."],
                },
                {
                    "id": "choose-division",
                    "skill": "operations.division.choose_operation",
                    "question": "What operation makes equal shares or equal groups?",
                    "check": {"type": "exact", "accept": ["division", "divide"]},
                    "hints": ["The selected route is division, so name that operation."],
                },
                {
                    "id": "compute-quotient",
                    "skill": "operations.division.compute_quotient",
                    "question": f"What is {format_number(left)} / {format_number(right)}?",
                    "check": {"type": "numeric", "value": left / right},
                    "hints": ["Ask how many times the second number fits into the first number."],
                },
            ],
        },
    )


def build_fraction_addition_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    left, right = require_fractions(router_decision, 2)
    common_denominator = lcm(left["denominator"], right["denominator"])
    numerator = (
        left["numerator"] * (common_denominator / left["denominator"])
        + right["numerator"] * (common_denominator / right["denominator"])
    )
    simplified = normalize_fraction(numerator, common_denominator)

    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-nf-fraction-addition-v1",
            "topic": "fraction_addition",
            "finalAnswer": f"{simplified['numerator']}/{simplified['denominator']}",
            "steps": [
                {
                    "id": "identify-denominators",
                    "skill": "fractions.addition.identify_denominators",
                    "question": "What are the denominators?",
                    "check": {
                        "type": "number_set",
                        "values": [left["denominator"], right["denominator"]],
                    },
                    "hints": ["The denominator is the bottom number in each fraction."],
                },
                {
                    "id": "find-common-denominator",
                    "skill": "fractions.addition.common_denominator",
                    "question": "What common denominator can both fractions use?",
                    "check": {"type": "numeric", "value": common_denominator},
                    "hints": ["Use a number both denominators divide into evenly."],
                },
                {
                    "id": "add-fractions",
                    "skill": "fractions.addition.compute_sum",
                    "question": "What is the simplified sum?",
                    "check": {
                        "type": "fraction",
                        "numerator": simplified["numerator"],
                        "denominator": simplified["denominator"],
                    },
                    "hints": [
                        "Convert to the common denominator, add numerators, then simplify."
                    ],
                },
            ],
        },
    )


def build_fraction_concept_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-nf-fraction-concept-v1",
            "topic": "fraction_concept",
            "finalAnswer": "A fraction names equal parts of a whole.",
            "steps": [
                {
                    "id": "define-denominator",
                    "skill": "fractions.concept.denominator",
                    "question": "What does the denominator tell you?",
                    "check": {"type": "text_contains", "terms": ["equal", "parts"]},
                    "hints": [
                        "Look at the bottom number. It tells how many equal parts the whole has."
                    ],
                },
                {
                    "id": "define-numerator",
                    "skill": "fractions.concept.numerator",
                    "question": "What does the numerator tell you?",
                    "check": {"type": "text_contains", "terms": ["parts"]},
                    "hints": [
                        "Look at the top number. It tells how many parts are being counted."
                    ],
                },
            ],
        },
    )


def build_area_pathway(router_decision: dict[str, Any]) -> dict[str, Any]:
    length, width = require_numbers(router_decision, 2)
    return build_match(
        router_decision,
        {
            "pathwayId": "ccss-md-rectangle-area-v1",
            "topic": "rectangle_area",
            "finalAnswer": format_number(length * width),
            "steps": [
                {
                    "id": "identify-dimensions",
                    "skill": "measurement.area.identify_dimensions",
                    "question": "What are the rectangle dimensions?",
                    "check": {"type": "number_set", "values": [length, width]},
                    "hints": [
                        "Find the length and width Nano identified for this rectangle."
                    ],
                },
                {
                    "id": "choose-area-operation",
                    "skill": "measurement.area.choose_operation",
                    "question": "What operation finds the area of a rectangle?",
                    "check": {"type": "exact", "accept": ["multiplication", "multiply", "times"]},
                    "hints": ["Rectangle area is length times width."],
                },
                {
                    "id": "compute-area",
                    "skill": "measurement.area.compute",
                    "question": f"What is {format_number(length)} x {format_number(width)}?",
                    "check": {"type": "numeric", "value": length * width},
                    "hints": ["Multiply the length by the width."],
                },
            ],
        },
    )


def require_numbers(router_decision: dict[str, Any], count: int) -> list[int | float]:
    numbers = router_decision.get("extractedInputs", {}).get("numbers")
    if not isinstance(numbers, list) or len(numbers) < count:
        raise invalid_router_decision(
            f"{router_decision['route']} route requires at least {count} extracted numbers."
        )

    return numbers[:count]


def require_fractions(router_decision: dict[str, Any], count: int) -> list[dict[str, int | float]]:
    fractions = router_decision.get("extractedInputs", {}).get("fractions")
    if not isinstance(fractions, list) or len(fractions) < count:
        raise invalid_router_decision(
            f"{router_decision['route']} route requires at least {count} extracted fractions."
        )

    return fractions[:count]


def build_match(router_decision: dict[str, Any], match: dict[str, Any]) -> dict[str, Any]:
    return {
        "matched": True,
        "source": "llm_router_pathway",
        "gradeLevel": router_decision["gradeLevel"],
        "confidence": router_decision["confidence"],
        **match,
    }


def invalid_router_decision(message: str) -> RuntimeError:
    error = RuntimeError(message)
    error.code = "LLM_ROUTER_INVALID"
    return error


def lcm(a: int | float, b: int | float) -> int:
    return abs(int(a) * int(b)) // math.gcd(int(a), int(b))


def format_number(value: int | float) -> str:
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)
