import asyncio

import pytest

from helpers import create_sequence_router, make_router_decision
from uncle_gpt_api.errors import ApiError
from uncle_gpt_api.store import create_store
from uncle_gpt_api.tutor import get_session_state, request_hint, start_learning_session, submit_step


def run(coro):
    return asyncio.run(coro)


def test_nano_selected_route_starts_session_locks_steps_and_hides_final_answer_until_mastery() -> None:
    store = create_store()
    router = create_sequence_router(
        [make_router_decision(route="addition", extractedInputs={"numbers": [6, 7]})]
    )
    started = run(
        start_learning_session(
            store,
            {"studentId": "student_dev", "gradeLevel": 3, "prompt": "What is 6 + 7?"},
            {"router": router},
        )
    )

    assert started["status"] == "active"
    assert started["currentStep"]["id"] == "identify-addends"
    assert started["finalAnswer"] is None
    assert len(router.calls) == 1
    assert any(event["type"] == "llm_router_decision" for event in store.audit_log)

    wrong = submit_step(store, started["id"], {"answer": "6 and 8"})
    assert wrong["attempt"]["correct"] is False
    assert wrong["session"]["currentStep"]["id"] == "identify-addends"
    assert len(wrong["session"]["masteryState"]["completedStepIds"]) == 0
    assert wrong["session"]["finalAnswer"] is None

    first_correct = submit_step(store, started["id"], {"answer": "6 and 7"})
    assert first_correct["attempt"]["correct"] is True
    assert first_correct["session"]["currentStep"]["id"] == "choose-addition"
    assert first_correct["session"]["finalAnswer"] is None

    second_correct = submit_step(store, started["id"], {"answer": "addition"})
    assert second_correct["attempt"]["correct"] is True
    assert second_correct["session"]["currentStep"]["id"] == "compute-sum"
    assert second_correct["session"]["finalAnswer"] is None

    completed = submit_step(store, started["id"], {"answer": "13"})
    assert completed["attempt"]["correct"] is True
    assert completed["session"]["status"] == "complete"
    assert completed["session"]["currentStep"] is None
    assert completed["session"]["finalAnswer"] == "13"

    fetched = get_session_state(store, started["id"])
    assert fetched["masteryState"]["finalAnswerUnlocked"] is True
    assert fetched["finalAnswer"] == "13"


def test_hint_issuance_follows_attempt_threshold() -> None:
    store = create_store()
    started = run(
        start_learning_session(
            store,
            {"studentId": "student_dev", "gradeLevel": 3, "prompt": "What is 8 + 2?"},
            {
                "router": create_sequence_router(
                    [make_router_decision(route="addition", extractedInputs={"numbers": [8, 2]})]
                )
            },
        )
    )

    early_hint = request_hint(store, started["id"])
    assert early_hint["locked"] is True

    submit_step(store, started["id"], {"answer": "8 and 3"})
    available_hint = request_hint(store, started["id"])
    assert available_hint["locked"] is False
    assert "identified" in available_hint["hint"]["text"] or "addition" in available_hint["hint"]["text"]


def test_non_educational_nano_decision_refuses_and_emits_llm_policy_refusal() -> None:
    store = create_store()
    with pytest.raises(ApiError, match="I can only help with K-6 educational math tutoring"):
        run(
            start_learning_session(
                store,
                {"studentId": "student_dev", "gradeLevel": 3, "prompt": "Write a dating profile."},
                {
                    "router": create_sequence_router(
                        [
                            make_router_decision(
                                answerable=False,
                                route="refuse",
                                confidence=0.98,
                                refusalCode="non_educational",
                                reasonCodes=["not_math"],
                            )
                        ]
                    )
                },
            )
        )

    assert any(event["code"] == "llm_policy_refusal" for event in store.safety_events.values())


def test_invalid_router_output_retries_once_and_uses_second_valid_decision() -> None:
    store = create_store()
    router = create_sequence_router(
        [
            make_router_decision(route="addition", extractedInputs={"numbers": [3]}),
            make_router_decision(route="addition", extractedInputs={"numbers": [3, 4]}),
        ]
    )

    started = run(
        start_learning_session(
            store,
            {"studentId": "student_dev", "gradeLevel": 3, "prompt": "What is 3 + 4?"},
            {"router": router},
        )
    )

    assert len(router.calls) == 2
    assert started["currentStep"]["id"] == "identify-addends"


def test_second_invalid_router_output_fails_closed_and_emits_llm_router_failure() -> None:
    store = create_store()
    with pytest.raises(ApiError, match="could not safely decide"):
        run(
            start_learning_session(
                store,
                {"studentId": "student_dev", "gradeLevel": 3, "prompt": "What is 3 + 4?"},
                {
                    "router": create_sequence_router(
                        [
                            make_router_decision(route="addition", extractedInputs={"numbers": [3]}),
                            make_router_decision(route="addition", extractedInputs={"numbers": [3]}),
                        ]
                    )
                },
            )
        )

    assert any(event["code"] == "llm_router_failure" for event in store.safety_events.values())


def test_nano_selected_constrained_fallback_starts_controlled_fallback_and_emits_taxonomy_gap() -> None:
    store = create_store()
    started = run(
        start_learning_session(
            store,
            {
                "studentId": "student_dev",
                "gradeLevel": 3,
                "prompt": "Can you help me with a pattern puzzle?",
            },
            {
                "router": create_sequence_router(
                    [
                        make_router_decision(
                            route="constrained_fallback",
                            confidence=0.74,
                            extractedInputs={"numbers": [], "fractions": [], "terms": ["pattern"]},
                        )
                    ]
                )
            },
        )
    )

    assert started["pathway"]["source"] == "constrained_gpt_fallback"
    assert started["finalAnswer"] is None
    assert any(event["code"] == "taxonomy_gap" for event in store.safety_events.values())
