from dataclasses import dataclass, field
from typing import Any

from .utils import new_id, now_iso


@dataclass
class Store:
    households: dict[str, dict[str, Any]] = field(default_factory=dict)
    guardians: dict[str, dict[str, Any]] = field(default_factory=dict)
    guardians_by_email: dict[str, str] = field(default_factory=dict)
    students: dict[str, dict[str, Any]] = field(default_factory=dict)
    invite_codes: dict[str, dict[str, Any]] = field(default_factory=dict)
    login_challenges: dict[str, dict[str, Any]] = field(default_factory=dict)
    tokens: dict[str, dict[str, Any]] = field(default_factory=dict)
    sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    safety_events: dict[str, dict[str, Any]] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)
    idempotency: dict[str, dict[str, Any]] = field(default_factory=dict)
    rate_limits: dict[str, dict[str, Any]] = field(default_factory=dict)


def create_store(seed: bool = True) -> Store:
    store = Store()
    if seed:
        seed_development_data(store)
    return store


def seed_development_data(store: Store) -> None:
    household_id = "household_dev"
    guardian_id = "guardian_dev"
    student_id = "student_dev"
    created_at = now_iso()

    store.households[household_id] = {
        "id": household_id,
        "name": "Development Household",
        "guardianIds": [guardian_id],
        "studentIds": [student_id],
        "createdAt": created_at,
    }

    store.guardians[guardian_id] = {
        "id": guardian_id,
        "email": "guardian@example.com",
        "householdId": household_id,
        "createdAt": created_at,
    }
    store.guardians_by_email["guardian@example.com"] = guardian_id

    store.students[student_id] = {
        "id": student_id,
        "householdId": household_id,
        "name": "Avery",
        "gradeLevel": 3,
        "createdAt": created_at,
    }


def append_audit(store: Store, event: dict[str, Any]) -> dict[str, Any]:
    audit_event = {
        "id": new_id("audit"),
        "createdAt": now_iso(),
        **event,
    }
    store.audit_log.append(audit_event)
    return audit_event


def append_safety_event(store: Store, event: dict[str, Any]) -> dict[str, Any]:
    safety_event = {
        "id": new_id("safety"),
        "createdAt": now_iso(),
        **event,
    }
    store.safety_events[safety_event["id"]] = safety_event
    append_audit(
        store,
        {
            "type": "safety_event",
            "safetyEventId": safety_event["id"],
            "householdId": safety_event.get("householdId"),
            "studentId": safety_event.get("studentId"),
            "code": safety_event.get("code"),
        },
    )
    return safety_event
