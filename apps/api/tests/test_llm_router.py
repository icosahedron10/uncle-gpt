import asyncio
import json

import pytest

from helpers import make_router_decision
from uncle_gpt_api.llm_router import (
    ROUTER_RESPONSE_SCHEMA,
    create_openai_router,
    extract_output_text,
    validate_router_decision,
)


def test_openai_router_sends_strict_structured_output_schema_and_parses_output_text() -> None:
    captured = {}
    router_decision = make_router_decision(
        route="multiplication", extractedInputs={"numbers": [4, 5]}
    )

    async def post_impl(url, headers, body, timeout_ms):
        assert url == "https://api.openai.com/v1/responses"
        captured["body"] = body
        return {"output_text": json.dumps(router_decision)}

    router = create_openai_router(
        {
            "api_key": "test-key",
            "model": "gpt-5.4-nano",
            "post_impl": post_impl,
            "timeout_ms": 1000,
        }
    )
    result = asyncio.run(
        router(
            {
                "prompt": "What is 4 x 5?",
                "requestedGradeLevel": 3,
                "studentGradeLevel": 3,
                "attempt": 1,
            }
        )
    )

    assert result["route"] == "multiplication"
    assert result["model"] == "gpt-5.4-nano"
    assert captured["body"]["text"]["format"]["type"] == "json_schema"
    assert captured["body"]["text"]["format"]["strict"] is True
    assert captured["body"]["text"]["format"]["schema"] == ROUTER_RESPONSE_SCHEMA


def test_extract_output_text_supports_responses_output_content_shape() -> None:
    text = extract_output_text(
        {
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(make_router_decision()),
                        }
                    ],
                }
            ]
        }
    )

    assert text is not None
    assert "addition" in text


def test_validate_router_decision_rejects_unsupported_routes() -> None:
    with pytest.raises(RuntimeError, match="route is not supported"):
        validate_router_decision(make_router_decision(route="essay_writer"))


def test_validate_router_decision_rejects_answerable_refusal_routes() -> None:
    with pytest.raises(RuntimeError, match="must not be answerable"):
        validate_router_decision(
            make_router_decision(answerable=True, route="refuse", refusalCode="not_math")
        )
