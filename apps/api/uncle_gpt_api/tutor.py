import inspect
import os
from typing import Any

from .errors import http_error, require_number, require_object, require_string
from .fallback_tutor import create_fallback_tutor_plan
from .llm_router import (
    create_openai_router,
    project_policy_decision,
    to_stored_router_decision,
    validate_router_decision,
)
from .pathways import build_pathway_from_router_decision
from .policy import REFUSAL_MESSAGE
from .store import Store, append_audit, append_safety_event
from .utils import new_id, now_iso
from .validators import check_answer

HINT_ATTEMPT_THRESHOLD = 1
ROUTER_ATTEMPT_LIMIT = 2


async def start_learning_session(
    store: Store, body: dict[str, Any], options: dict[str, Any] | None = None
) -> dict[str, Any]:
    options = options or {}
    require_object(body, "body")
    student_id = require_string(body.get("studentId"), "studentId", {"maxLength": 80})
    prompt = require_string(body.get("prompt"), "prompt", {"maxLength": 1000})
    requested_grade_level = (
        require_number(body.get("gradeLevel"), "gradeLevel", {"min": 0, "max": 6})
        if isinstance(body.get("gradeLevel"), (int, float)) and not isinstance(body.get("gradeLevel"), bool)
        else None
    )
    student = store.students.get(student_id)

    if not student:
        raise http_error(404, "STUDENT_NOT_FOUND", "Student profile was not found.")

    router = options.get("router") or create_openai_router(options.get("router_options") or {})
    routed = await route_prompt_with_retry(
        store,
        {
            "prompt": prompt,
            "requestedGradeLevel": requested_grade_level,
            "student": student,
            "router": router,
        },
    )
    router_decision = routed["routerDecision"]
    policy_decision = routed["policyDecision"]

    if not policy_decision["allowed"]:
        append_safety_event(
            store,
            {
                "code": "llm_policy_refusal",
                "householdId": student["householdId"],
                "studentId": student_id,
                "prompt": prompt,
                "routerDecision": to_stored_router_decision(router_decision),
                "policyDecision": policy_decision,
            },
        )
        raise http_error(403, "POLICY_REFUSAL", REFUSAL_MESSAGE, {"policyDecision": policy_decision})

    plan = routed["plan"]
    append_audit(
        store,
        {
            "type": "llm_router_decision",
            "householdId": student["householdId"],
            "studentId": student_id,
            "answerable": router_decision["answerable"],
            "route": router_decision["route"],
            "confidence": router_decision["confidence"],
            "model": router_decision.get("model"),
            "latencyMs": router_decision.get("latencyMs"),
        },
    )

    if router_decision["route"] == "constrained_fallback":
        append_safety_event(
            store,
            {
                "code": "taxonomy_gap",
                "householdId": student["householdId"],
                "studentId": student_id,
                "prompt": prompt,
                "routerDecision": to_stored_router_decision(router_decision),
            },
        )

    steps = []
    for index, step in enumerate(plan["steps"]):
        steps.append(
            {
                **step,
                "index": index,
                "finalAnswer": plan["finalAnswer"] if index == len(plan["steps"]) - 1 else None,
            }
        )

    session = {
        "id": new_id("session"),
        "householdId": student["householdId"],
        "studentId": student_id,
        "prompt": prompt,
        "gradeLevel": router_decision["gradeLevel"],
        "routerDecision": to_stored_router_decision(router_decision),
        "policyDecision": policy_decision,
        "pathway": {
            "matched": plan["matched"],
            "source": plan["source"],
            "route": router_decision["route"],
            "pathwayId": plan["pathwayId"],
            "topic": plan["topic"],
            "confidence": plan["confidence"],
            "strictJsonShape": plan.get("strictJsonShape"),
        },
        "steps": steps,
        "currentStepIndex": 0,
        "attempts": [],
        "hints": [],
        "masteryState": {
            "unlockedStepIds": [plan["steps"][0]["id"]],
            "completedStepIds": [],
            "finalAnswerUnlocked": False,
        },
        "status": "active",
        "transcript": [
            {
                "type": "session_started",
                "prompt": prompt,
                "pathwayId": plan["pathwayId"],
                "source": plan["source"],
                "createdAt": now_iso(),
            }
        ],
        "createdAt": now_iso(),
        "updatedAt": now_iso(),
    }

    store.sessions[session["id"]] = session
    append_audit(
        store,
        {
            "type": "session.started",
            "householdId": session["householdId"],
            "studentId": student_id,
            "sessionId": session["id"],
            "pathwayId": session["pathway"]["pathwayId"],
            "source": session["pathway"]["source"],
        },
    )

    return to_public_session_state(session)


async def route_prompt_with_retry(store: Store, input_data: dict[str, Any]) -> dict[str, Any]:
    last_error: Exception | None = None

    for attempt in range(1, ROUTER_ATTEMPT_LIMIT + 1):
        try:
            raw_decision = input_data["router"](
                {
                    "prompt": input_data["prompt"],
                    "requestedGradeLevel": input_data["requestedGradeLevel"],
                    "studentGradeLevel": input_data["student"]["gradeLevel"],
                    "attempt": attempt,
                }
            )
            if inspect.isawaitable(raw_decision):
                raw_decision = await raw_decision

            router_decision = with_router_metadata(
                validate_router_decision(raw_decision), raw_decision, attempt
            )
            policy_decision = project_policy_decision(router_decision)

            if not policy_decision["allowed"]:
                return {
                    "routerDecision": router_decision,
                    "policyDecision": policy_decision,
                    "plan": None,
                }

            plan = (
                create_fallback_tutor_plan({"gradeLevel": router_decision["gradeLevel"]})
                if router_decision["route"] == "constrained_fallback"
                else build_pathway_from_router_decision(router_decision)
            )

            return {
                "routerDecision": router_decision,
                "policyDecision": policy_decision,
                "plan": plan,
            }
        except Exception as error:
            last_error = error

    append_safety_event(
        store,
        {
            "code": "llm_router_failure",
            "householdId": input_data["student"]["householdId"],
            "studentId": input_data["student"]["id"],
            "prompt": input_data["prompt"],
            "attempts": ROUTER_ATTEMPT_LIMIT,
            "reason": str(last_error) if last_error else "Unknown router failure.",
        },
    )

    raise http_error(
        503,
        "LLM_ROUTER_FAILURE",
        "I could not safely decide how to tutor this prompt. Try a clearer K-6 math question.",
        {
            "attempts": ROUTER_ATTEMPT_LIMIT,
            "reason": str(last_error) if last_error else "Unknown router failure.",
        },
    )


def with_router_metadata(
    validated_decision: dict[str, Any], raw_decision: dict[str, Any], attempt: int
) -> dict[str, Any]:
    source = (
        raw_decision.get("source")
        or raw_decision.get("model")
        or os.getenv("OPENAI_ROUTER_MODEL")
        or "gpt-5.4-nano"
    )
    return {
        **validated_decision,
        "source": source,
        "model": raw_decision.get("model") or source,
        "latencyMs": raw_decision.get("latencyMs")
        if isinstance(raw_decision.get("latencyMs"), (int, float))
        else None,
        "attempts": attempt,
    }


def submit_step(store: Store, session_id: str, body: dict[str, Any]) -> dict[str, Any]:
    require_object(body, "body")
    answer = require_string(body.get("answer"), "answer", {"maxLength": 500})
    session = require_session(store, session_id)

    if session["status"] != "active":
        raise http_error(409, "SESSION_COMPLETE", "This session is already complete.")

    step = session["steps"][session["currentStepIndex"]]
    if step["id"] not in session["masteryState"]["unlockedStepIds"]:
        raise http_error(409, "STEP_LOCKED", "This step is still locked.")

    result = check_answer(step["check"], answer)
    attempt = {
        "id": new_id("attempt"),
        "sessionId": session["id"],
        "stepId": step["id"],
        "answer": answer,
        "correct": result["correct"],
        "feedback": result["feedback"],
        "createdAt": now_iso(),
    }

    session["attempts"].append(attempt)
    session["transcript"].append(
        {
            "type": "step_attempt",
            "stepId": step["id"],
            "question": step["question"],
            "answer": answer,
            "correct": result["correct"],
            "feedback": result["feedback"],
            "createdAt": attempt["createdAt"],
        }
    )

    if result["correct"]:
        complete_current_step(session, step)

    session["updatedAt"] = now_iso()
    append_audit(
        store,
        {
            "type": "session.step_submitted",
            "householdId": session["householdId"],
            "studentId": session["studentId"],
            "sessionId": session["id"],
            "stepId": step["id"],
            "correct": result["correct"],
        },
    )

    return {
        "attempt": {
            "id": attempt["id"],
            "stepId": attempt["stepId"],
            "correct": attempt["correct"],
            "feedback": attempt["feedback"],
            "createdAt": attempt["createdAt"],
        },
        "session": to_public_session_state(session),
    }


def request_hint(store: Store, session_id: str) -> dict[str, Any]:
    session = require_session(store, session_id)

    if session["status"] != "active":
        raise http_error(409, "SESSION_COMPLETE", "This session is already complete.")

    step = session["steps"][session["currentStepIndex"]]
    attempt_count = len(
        [attempt for attempt in session["attempts"] if attempt["stepId"] == step["id"]]
    )

    if attempt_count < HINT_ATTEMPT_THRESHOLD:
        return {
            "locked": True,
            "availableAfterAttempts": HINT_ATTEMPT_THRESHOLD,
            "attemptsForStep": attempt_count,
            "message": "Try the step once before asking for a hint.",
            "session": to_public_session_state(session),
        }

    hint = {
        "id": new_id("hint"),
        "sessionId": session["id"],
        "stepId": step["id"],
        "text": step["hints"][0],
        "createdAt": now_iso(),
    }

    session["hints"].append(hint)
    session["transcript"].append(
        {
            "type": "hint_requested",
            "stepId": step["id"],
            "hint": hint["text"],
            "createdAt": hint["createdAt"],
        }
    )
    session["updatedAt"] = now_iso()
    append_audit(
        store,
        {
            "type": "session.hint_requested",
            "householdId": session["householdId"],
            "studentId": session["studentId"],
            "sessionId": session["id"],
            "stepId": step["id"],
        },
    )

    return {
        "locked": False,
        "hint": {
            "id": hint["id"],
            "stepId": hint["stepId"],
            "text": hint["text"],
            "createdAt": hint["createdAt"],
        },
        "session": to_public_session_state(session),
    }


def get_session_state(store: Store, session_id: str) -> dict[str, Any]:
    return to_public_session_state(require_session(store, session_id))


def get_guardian_progress(
    store: Store, student_id: str, guardian: dict[str, Any]
) -> dict[str, Any]:
    student = store.students.get(student_id)
    if not student:
        raise http_error(404, "STUDENT_NOT_FOUND", "Student profile was not found.")

    if student["householdId"] != guardian["householdId"]:
        raise http_error(403, "FORBIDDEN", "Guardian cannot access this student's progress.")

    sessions = [session for session in store.sessions.values() if session["studentId"] == student_id]
    completed_sessions = [session for session in sessions if session["status"] == "complete"]
    safety_events = [
        event for event in store.safety_events.values() if event.get("studentId") == student_id
    ]
    attempts = [attempt for session in sessions for attempt in session["attempts"]]

    return {
        "student": student,
        "summary": {
            "totalSessions": len(sessions),
            "completedSessions": len(completed_sessions),
            "activeSessions": len(sessions) - len(completed_sessions),
            "correctAttempts": len([attempt for attempt in attempts if attempt["correct"]]),
            "totalAttempts": len(attempts),
            "safetyEventCount": len(safety_events),
        },
        "sessions": [
            {
                "id": session["id"],
                "prompt": session["prompt"],
                "status": session["status"],
                "pathway": session["pathway"],
                "masteryState": session["masteryState"],
                "createdAt": session["createdAt"],
                "updatedAt": session["updatedAt"],
            }
            for session in sessions
        ],
        "safetyEvents": safety_events,
    }


def get_guardian_transcript(
    store: Store, session_id: str, guardian: dict[str, Any]
) -> dict[str, Any]:
    session = require_session(store, session_id)
    if session["householdId"] != guardian["householdId"]:
        raise http_error(403, "FORBIDDEN", "Guardian cannot access this transcript.")

    return {
        "sessionId": session["id"],
        "studentId": session["studentId"],
        "householdId": session["householdId"],
        "prompt": session["prompt"],
        "status": session["status"],
        "pathway": session["pathway"],
        "policyDecision": session["policyDecision"],
        "routerDecision": session["routerDecision"],
        "masteryState": session["masteryState"],
        "steps": [
            {
                "id": step["id"],
                "index": step["index"],
                "skill": step["skill"],
                "question": step["question"],
                "check": step["check"],
                "finalAnswer": step["finalAnswer"],
            }
            for step in session["steps"]
        ],
        "attempts": session["attempts"],
        "hints": session["hints"],
        "transcript": session["transcript"],
    }


def complete_current_step(session: dict[str, Any], step: dict[str, Any]) -> None:
    if step["id"] not in session["masteryState"]["completedStepIds"]:
        session["masteryState"]["completedStepIds"].append(step["id"])

    next_step = (
        session["steps"][session["currentStepIndex"] + 1]
        if session["currentStepIndex"] + 1 < len(session["steps"])
        else None
    )
    if next_step:
        session["currentStepIndex"] += 1
        if next_step["id"] not in session["masteryState"]["unlockedStepIds"]:
            session["masteryState"]["unlockedStepIds"].append(next_step["id"])
        session["transcript"].append(
            {
                "type": "step_unlocked",
                "stepId": next_step["id"],
                "question": next_step["question"],
                "createdAt": now_iso(),
            }
        )
        return

    session["masteryState"]["finalAnswerUnlocked"] = True
    session["status"] = "complete"
    session["transcript"].append(
        {
            "type": "mastery_completed",
            "finalAnswer": step["finalAnswer"],
            "createdAt": now_iso(),
        }
    )


def to_public_session_state(session: dict[str, Any]) -> dict[str, Any]:
    current_step = (
        session["steps"][session["currentStepIndex"]] if session["status"] == "active" else None
    )
    final_step = session["steps"][-1]

    return {
        "id": session["id"],
        "studentId": session["studentId"],
        "prompt": session["prompt"],
        "gradeLevel": session["gradeLevel"],
        "status": session["status"],
        "pathway": session["pathway"],
        "masteryState": session["masteryState"],
        "currentStep": to_public_step(current_step) if current_step else None,
        "stepCount": len(session["steps"]),
        "attemptsForCurrentStep": len(
            [
                attempt
                for attempt in session["attempts"]
                if current_step and attempt["stepId"] == current_step["id"]
            ]
        )
        if current_step
        else 0,
        "finalAnswer": final_step["finalAnswer"]
        if session["masteryState"]["finalAnswerUnlocked"]
        else None,
        "createdAt": session["createdAt"],
        "updatedAt": session["updatedAt"],
    }


def to_public_step(step: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": step["id"],
        "index": step["index"],
        "skill": step["skill"],
        "question": step["question"],
        "hintAvailableAfterAttempts": HINT_ATTEMPT_THRESHOLD,
    }


def require_session(store: Store, session_id: str) -> dict[str, Any]:
    session = store.sessions.get(session_id)
    if not session:
        raise http_error(404, "SESSION_NOT_FOUND", "Learning session was not found.")
    return session
