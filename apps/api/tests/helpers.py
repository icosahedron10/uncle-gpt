from typing import Any


def make_router_decision(**overrides: Any) -> dict[str, Any]:
    extracted_inputs = {
        "numbers": [6, 7],
        "fractions": [],
        "terms": [],
        **overrides.get("extractedInputs", {}),
    }

    decision = {
        "answerable": True,
        "route": "addition",
        "confidence": 0.96,
        "gradeLevel": 3,
        "refusalCode": None,
        "reasonCodes": ["mock_router"],
        "extractedInputs": extracted_inputs,
        "source": "gpt-5.4-nano",
        "model": "gpt-5.4-nano",
        "latencyMs": 12,
    }
    decision.update(overrides)
    decision["extractedInputs"] = extracted_inputs
    return decision


def create_sequence_router(items: list[Any]) -> Any:
    calls = []
    index = 0

    async def router(input_data: dict[str, Any]) -> dict[str, Any]:
        nonlocal index
        calls.append(input_data)
        item = items[index]
        index += 1

        if isinstance(item, Exception):
            raise item

        if callable(item):
            return item(input_data)

        return item

    router.calls = calls
    return router
