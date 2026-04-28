from typing import Any


def create_fallback_tutor_plan(input_data: dict[str, Any]) -> dict[str, Any]:
    return {
        "matched": False,
        "source": "constrained_gpt_fallback",
        "schemaVersion": "v1",
        "pathwayId": "fallback-constrained-json-v1",
        "topic": "unmatched_educational_math",
        "gradeLevel": input_data["gradeLevel"],
        "confidence": 0.41,
        "finalAnswer": "The session is ready for a guardian-reviewed custom math pathway.",
        "strictJsonShape": {
            "step": ["id", "skill", "question"],
            "hint": ["text", "availableAfterAttempts"],
            "check": ["type", "minLength"],
        },
        "steps": [
            {
                "id": "fallback-restate",
                "skill": "fallback.comprehension.restate_problem",
                "question": "Restate the math question in your own words.",
                "check": {"type": "non_empty", "minLength": 8},
                "hints": ["Name what the problem is asking you to find."],
            },
            {
                "id": "fallback-identify-math-idea",
                "skill": "fallback.comprehension.identify_math_idea",
                "question": "What math idea do you think this problem uses?",
                "check": {"type": "non_empty", "minLength": 4},
                "hints": [
                    "Examples include addition, fractions, measurement, shapes, or place value."
                ],
            },
        ],
    }
