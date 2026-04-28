import asyncio
import inspect
import json
import math
import os
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from .policy import REFUSAL_MESSAGE

DEFAULT_ROUTER_MODEL = "gpt-5.4-nano"
DEFAULT_ROUTER_TIMEOUT_MS = 4000

ROUTES = [
    "refuse",
    "clarify",
    "addition",
    "subtraction",
    "multiplication",
    "division",
    "fraction_addition",
    "fraction_concept",
    "rectangle_area",
    "constrained_fallback",
]

REFUSAL_CODES = ["non_educational", "outside_k6", "unsafe", "not_math"]

ROUTER_RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "answerable": {"type": "boolean"},
        "route": {"type": "string", "enum": ROUTES},
        "confidence": {"type": "number"},
        "gradeLevel": {"type": "integer", "enum": [0, 1, 2, 3, 4, 5, 6]},
        "refusalCode": {
            "anyOf": [{"type": "string", "enum": REFUSAL_CODES}, {"type": "null"}]
        },
        "reasonCodes": {
            "type": "array",
            "items": {"type": "string"},
        },
        "extractedInputs": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "numbers": {
                    "type": "array",
                    "items": {"type": "number"},
                },
                "fractions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "numerator": {"type": "number"},
                            "denominator": {"type": "number"},
                        },
                        "required": ["numerator", "denominator"],
                    },
                },
                "terms": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["numbers", "fractions", "terms"],
        },
    },
    "required": [
        "answerable",
        "route",
        "confidence",
        "gradeLevel",
        "refusalCode",
        "reasonCodes",
        "extractedInputs",
    ],
}

ROUTER_SYSTEM_PROMPT = " ".join(
    [
        "You route requests for a K-6 US math tutoring app.",
        "Return only the structured output matching the schema.",
        "You are the source of truth for answerability and route choice.",
        "Use route refuse for non-educational, unsafe, outside K-6, or non-math requests.",
        "Use route clarify when the prompt is educational math intent but too ambiguous to start a session.",
        "Use constrained_fallback for answerable K-6 math prompts that do not fit the named routes.",
        "Populate extractedInputs.numbers in the order needed by the selected route.",
        "For fraction_addition, populate extractedInputs.fractions with the two fractions to add.",
        "Do not solve in prose and do not reveal final answers.",
    ]
)


def create_openai_router(options: dict[str, Any] | None = None) -> Callable[..., Any]:
    options = options or {}
    api_key = options.get("api_key") or os.getenv("OPENAI_API_KEY")
    model = options.get("model") or os.getenv("OPENAI_ROUTER_MODEL") or DEFAULT_ROUTER_MODEL
    timeout_ms = int(
        options.get("timeout_ms")
        or os.getenv("OPENAI_ROUTER_TIMEOUT_MS")
        or DEFAULT_ROUTER_TIMEOUT_MS
    )
    post_impl = options.get("post_impl") or post_responses_request

    async def route_with_openai(input_data: dict[str, Any]) -> dict[str, Any]:
        if not api_key:
            raise router_error("OPENAI_API_KEY is required for the LLM router.")

        started_at = time.perf_counter()
        body = build_responses_body(model, input_data)
        response = await call_post_impl(
            post_impl,
            "https://api.openai.com/v1/responses",
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            body,
            timeout_ms,
        )
        parsed = parse_router_response(response)
        decision = validate_router_decision(parsed)

        return {
            **decision,
            "source": model,
            "model": model,
            "latencyMs": round((time.perf_counter() - started_at) * 1000),
        }

    return route_with_openai


def build_responses_body(model: str, input_data: dict[str, Any]) -> dict[str, Any]:
    return {
        "model": model,
        "input": [
            {
                "role": "system",
                "content": [{"type": "input_text", "text": ROUTER_SYSTEM_PROMPT}],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": json.dumps(
                            {
                                "prompt": input_data.get("prompt"),
                                "requestedGradeLevel": input_data.get("requestedGradeLevel"),
                                "studentGradeLevel": input_data.get("studentGradeLevel"),
                                "attempt": input_data.get("attempt"),
                            },
                            separators=(",", ":"),
                        ),
                    }
                ],
            },
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "math_tutor_router_decision",
                "description": "K-6 math tutor intake routing decision.",
                "strict": True,
                "schema": ROUTER_RESPONSE_SCHEMA,
            }
        },
        "max_output_tokens": 600,
    }


async def call_post_impl(
    post_impl: Callable[..., Any],
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
    timeout_ms: int,
) -> dict[str, Any]:
    if post_impl is post_responses_request:
        return await asyncio.to_thread(post_impl, url, headers, body, timeout_ms)

    result = post_impl(url, headers, body, timeout_ms)
    if inspect.isawaitable(result):
        return await result
    return result


def post_responses_request(
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
    timeout_ms: int,
) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_ms / 1000) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        raise router_error(f"OpenAI router request failed with status {error.code}.") from error
    except TimeoutError as error:
        raise router_error("OpenAI router request timed out.") from error
    except OSError as error:
        raise router_error(str(error)) from error

    try:
        return json.loads(raw)
    except json.JSONDecodeError as error:
        raise router_error("OpenAI router returned invalid JSON.") from error


def parse_router_response(response: dict[str, Any]) -> dict[str, Any]:
    output_text = extract_output_text(response)
    if not output_text:
        raise router_error("OpenAI router response did not include output text.")

    try:
        return json.loads(output_text)
    except json.JSONDecodeError as error:
        raise router_error("OpenAI router output was not valid JSON.") from error


def extract_output_text(response: dict[str, Any]) -> str | None:
    if isinstance(response.get("output_text"), str):
        return response["output_text"]

    output = response.get("output")
    if not isinstance(output, list):
        return None

    for output_item in output:
        content = output_item.get("content") if isinstance(output_item, dict) else None
        if not isinstance(content, list):
            continue

        for content_item in content:
            if isinstance(content_item, dict) and isinstance(content_item.get("text"), str):
                return content_item["text"]

    return None


def validate_router_decision(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise router_error("Router decision must be an object.")

    if not isinstance(value.get("answerable"), bool):
        raise router_error("Router decision answerable must be a boolean.")

    if value.get("route") not in ROUTES:
        raise router_error("Router decision route is not supported.")

    confidence = value.get("confidence")
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not math.isfinite(confidence)
        or confidence < 0
        or confidence > 1
    ):
        raise router_error("Router decision confidence must be between 0 and 1.")

    grade_level = value.get("gradeLevel")
    if (
        isinstance(grade_level, bool)
        or not isinstance(grade_level, int)
        or grade_level < 0
        or grade_level > 6
    ):
        raise router_error("Router decision gradeLevel must be a K-6 integer.")

    refusal_code = value.get("refusalCode")
    if refusal_code is not None and refusal_code not in REFUSAL_CODES:
        raise router_error("Router decision refusalCode is not supported.")

    reason_codes = value.get("reasonCodes")
    if not isinstance(reason_codes, list) or any(
        not isinstance(code, str) for code in reason_codes
    ):
        raise router_error("Router decision reasonCodes must be an array of strings.")

    extracted_inputs = value.get("extractedInputs")
    if not isinstance(extracted_inputs, dict):
        raise router_error("Router decision extractedInputs must be an object.")

    normalized_inputs = normalize_extracted_inputs(extracted_inputs)
    if value["route"] == "refuse" and refusal_code is None:
        raise router_error("Router refusal decisions must include a refusalCode.")

    if not value["answerable"] and value["route"] not in ["refuse", "clarify"]:
        raise router_error("Unanswerable decisions must use refuse or clarify route.")

    if value["route"] in ["refuse", "clarify"] and value["answerable"]:
        raise router_error("Refuse and clarify routes must not be answerable.")

    return {
        "answerable": value["answerable"],
        "route": value["route"],
        "confidence": confidence,
        "gradeLevel": grade_level,
        "refusalCode": refusal_code,
        "reasonCodes": reason_codes,
        "extractedInputs": normalized_inputs,
    }


def normalize_extracted_inputs(extracted_inputs: dict[str, Any]) -> dict[str, Any]:
    numbers = normalize_number_array(
        extracted_inputs.get("numbers"), "extractedInputs.numbers"
    )
    fractions = normalize_fractions(extracted_inputs.get("fractions"))
    terms = extracted_inputs.get("terms")
    normalized_terms = [term for term in terms if isinstance(term, str)] if isinstance(terms, list) else []

    return {"numbers": numbers, "fractions": fractions, "terms": normalized_terms}


def normalize_number_array(value: Any, field_name: str) -> list[int | float]:
    if not isinstance(value, list):
        raise router_error(f"{field_name} must be an array.")

    numbers = []
    for number in value:
        if (
            isinstance(number, bool)
            or not isinstance(number, (int, float))
            or not math.isfinite(number)
        ):
            raise router_error(f"{field_name} must contain only finite numbers.")
        numbers.append(number)
    return numbers


def normalize_fractions(value: Any) -> list[dict[str, int | float]]:
    if not isinstance(value, list):
        raise router_error("extractedInputs.fractions must be an array.")

    fractions = []
    for fraction in value:
        if not isinstance(fraction, dict):
            raise router_error("Each extracted fraction must be an object.")

        numerator = fraction.get("numerator")
        denominator = fraction.get("denominator")
        if (
            isinstance(numerator, bool)
            or isinstance(denominator, bool)
            or not isinstance(numerator, (int, float))
            or not isinstance(denominator, (int, float))
            or not math.isfinite(numerator)
            or not math.isfinite(denominator)
            or denominator == 0
        ):
            raise router_error(
                "Each extracted fraction must include finite numerator and non-zero denominator."
            )

        fractions.append({"numerator": numerator, "denominator": denominator})

    return fractions


def project_policy_decision(router_decision: dict[str, Any]) -> dict[str, Any]:
    allowed = (
        router_decision["answerable"]
        and router_decision["route"] != "refuse"
        and router_decision["route"] != "clarify"
    )

    return {
        "allowed": allowed,
        "category": "k6_math" if allowed else router_decision.get("refusalCode") or "not_answerable",
        "confidence": router_decision["confidence"],
        "threshold": None,
        "matchedSignals": router_decision["reasonCodes"],
        "source": router_decision.get("model")
        or router_decision.get("source")
        or DEFAULT_ROUTER_MODEL,
        "route": router_decision["route"],
        "refusalMessage": None if allowed else REFUSAL_MESSAGE,
    }


def to_stored_router_decision(router_decision: dict[str, Any]) -> dict[str, Any]:
    return {
        "source": router_decision.get("source")
        or router_decision.get("model")
        or DEFAULT_ROUTER_MODEL,
        "model": router_decision.get("model")
        or router_decision.get("source")
        or DEFAULT_ROUTER_MODEL,
        "answerable": router_decision["answerable"],
        "route": router_decision["route"],
        "confidence": router_decision["confidence"],
        "gradeLevel": router_decision["gradeLevel"],
        "refusalCode": router_decision["refusalCode"],
        "reasonCodes": router_decision["reasonCodes"],
        "latencyMs": router_decision.get("latencyMs"),
        "attempts": router_decision.get("attempts"),
    }


def router_error(message: str) -> RuntimeError:
    error = RuntimeError(message)
    error.code = "LLM_ROUTER_INVALID"
    return error
