from datetime import timedelta
from typing import Any, Mapping

from .errors import http_error, require_enum, require_number, require_object, require_string
from .store import Store, append_audit
from .utils import new_id, now_iso, parse_iso, random_digits, read_bearer_token

LOGIN_TTL = timedelta(minutes=10)
SESSION_TTL = timedelta(hours=12)
INVITE_TTL = timedelta(days=7)


def request_magic_link(store: Store, body: dict[str, Any]) -> dict[str, Any]:
    require_object(body, "body")
    email = normalize_email(require_string(body.get("email"), "email", {"maxLength": 254}))
    guardian_id = store.guardians_by_email.get(email)

    if not guardian_id:
        append_audit(
            store,
            {
                "type": "auth.request_denied",
                "email": email,
                "reason": "invite_only_guardian_not_found",
            },
        )
        raise http_error(
            403,
            "INVITE_REQUIRED",
            "This app is invite-only. Ask an existing guardian to send an invite.",
        )

    challenge_id = new_id("login")
    magic_link_token = new_id("magic")
    challenge = {
        "id": challenge_id,
        "email": email,
        "guardianId": guardian_id,
        "otp": random_digits(6),
        "magicLinkToken": magic_link_token,
        "expiresAt": (parse_iso(now_iso()) + LOGIN_TTL).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "consumedAt": None,
        "createdAt": now_iso(),
    }

    store.login_challenges[challenge_id] = challenge
    append_audit(
        store,
        {
            "type": "auth.link_requested",
            "guardianId": guardian_id,
            "email": email,
            "challengeId": challenge_id,
        },
    )

    return {
        "delivery": "development",
        "message": "Magic link and OTP generated for local development.",
        "challengeId": challenge_id,
        "magicLink": f"/v1/auth/verify-otp?token={magic_link_token}",
        "otp": challenge["otp"],
        "expiresAt": challenge["expiresAt"],
    }


def verify_otp(store: Store, body: dict[str, Any]) -> dict[str, Any]:
    require_object(body, "body")
    email = normalize_email(require_string(body.get("email"), "email", {"maxLength": 254}))
    otp = require_string(body.get("otp"), "otp", {"maxLength": 12})
    magic_link_token = require_string(
        body.get("magicLinkToken"), "magicLinkToken", {"maxLength": 128}
    )

    challenge = next(
        (
            candidate
            for candidate in store.login_challenges.values()
            if candidate["email"] == email
            and candidate["otp"] == otp
            and candidate["magicLinkToken"] == magic_link_token
        ),
        None,
    )

    if not challenge:
        raise http_error(401, "INVALID_OTP", "OTP or magic link token is invalid.")

    if challenge.get("consumedAt"):
        raise http_error(409, "LOGIN_REPLAYED", "This login challenge has already been used.")

    if parse_iso(challenge["expiresAt"]) <= parse_iso(now_iso()):
        raise http_error(401, "LOGIN_EXPIRED", "This login challenge has expired.")

    challenge["consumedAt"] = now_iso()
    token = new_id("token")
    guardian = store.guardians[challenge["guardianId"]]
    session = {
        "token": token,
        "guardianId": guardian["id"],
        "householdId": guardian["householdId"],
        "expiresAt": (parse_iso(now_iso()) + SESSION_TTL).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "createdAt": now_iso(),
    }
    store.tokens[token] = session

    append_audit(
        store,
        {
            "type": "auth.otp_verified",
            "guardianId": guardian["id"],
            "householdId": guardian["householdId"],
        },
    )

    return {
        "token": token,
        "tokenType": "Bearer",
        "expiresAt": session["expiresAt"],
        "guardian": sanitize_guardian(guardian),
    }


def create_invite(
    store: Store, body: dict[str, Any], headers: Mapping[str, str]
) -> dict[str, Any]:
    guardian = require_guardian_from_headers(store, headers)
    require_object(body, "body")
    role = require_enum(body.get("role"), "role", ["guardian", "student"])

    invite = {
        "code": random_digits(8),
        "householdId": guardian["householdId"],
        "createdByGuardianId": guardian["id"],
        "role": role,
        "createdAt": now_iso(),
        "expiresAt": (parse_iso(now_iso()) + INVITE_TTL).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "redeemedAt": None,
        "redeemedById": None,
        "metadata": {},
    }

    if role == "student":
        invite["metadata"]["studentName"] = require_string(
            body.get("studentName"), "studentName", {"maxLength": 80}
        )
        invite["metadata"]["gradeLevel"] = require_number(
            body.get("gradeLevel"), "gradeLevel", {"min": 0, "max": 6}
        )

    store.invite_codes[invite["code"]] = invite
    append_audit(
        store,
        {
            "type": "invite.created",
            "householdId": guardian["householdId"],
            "guardianId": guardian["id"],
            "role": role,
            "inviteCode": invite["code"],
        },
    )

    return sanitize_invite(invite)


def redeem_invite(store: Store, body: dict[str, Any]) -> dict[str, Any]:
    require_object(body, "body")
    code = require_string(body.get("code"), "code", {"maxLength": 32})
    invite = store.invite_codes.get(code)

    if not invite:
        raise http_error(404, "INVITE_NOT_FOUND", "Invite code was not found.")

    if invite.get("redeemedAt"):
        raise http_error(409, "INVITE_REDEEMED", "Invite code has already been redeemed.")

    if parse_iso(invite["expiresAt"]) <= parse_iso(now_iso()):
        raise http_error(410, "INVITE_EXPIRED", "Invite code has expired.")

    if invite["role"] == "guardian":
        return redeem_guardian_invite(store, invite, body)

    return redeem_student_invite(store, invite, body)


def require_guardian_from_headers(
    store: Store, headers: Mapping[str, str]
) -> dict[str, Any]:
    token = read_bearer_token(headers)
    if not token:
        raise http_error(401, "AUTH_REQUIRED", "Guardian authentication is required.")

    session = store.tokens.get(token)
    if not session:
        raise http_error(401, "INVALID_TOKEN", "Authentication token is invalid.")

    if parse_iso(session["expiresAt"]) <= parse_iso(now_iso()):
        raise http_error(401, "TOKEN_EXPIRED", "Authentication token has expired.")

    guardian = store.guardians.get(session["guardianId"])
    if not guardian:
        raise http_error(401, "INVALID_TOKEN", "Guardian account no longer exists.")

    return guardian


def redeem_guardian_invite(
    store: Store, invite: dict[str, Any], body: dict[str, Any]
) -> dict[str, Any]:
    email = normalize_email(require_string(body.get("email"), "email", {"maxLength": 254}))
    if email in store.guardians_by_email:
        raise http_error(409, "GUARDIAN_EXISTS", "A guardian with that email already exists.")

    guardian = {
        "id": new_id("guardian"),
        "email": email,
        "householdId": invite["householdId"],
        "createdAt": now_iso(),
    }
    store.guardians[guardian["id"]] = guardian
    store.guardians_by_email[email] = guardian["id"]

    household = store.households[invite["householdId"]]
    household["guardianIds"].append(guardian["id"])

    invite["redeemedAt"] = now_iso()
    invite["redeemedById"] = guardian["id"]
    append_audit(
        store,
        {
            "type": "invite.redeemed",
            "householdId": invite["householdId"],
            "role": invite["role"],
            "guardianId": guardian["id"],
        },
    )

    return {
        "role": "guardian",
        "guardian": sanitize_guardian(guardian),
    }


def redeem_student_invite(
    store: Store, invite: dict[str, Any], body: dict[str, Any]
) -> dict[str, Any]:
    name = (
        require_string(body.get("studentName"), "studentName", {"maxLength": 80})
        if body.get("studentName")
        else invite["metadata"]["studentName"]
    )
    grade_level = (
        require_number(body.get("gradeLevel"), "gradeLevel", {"min": 0, "max": 6})
        if isinstance(body.get("gradeLevel"), (int, float)) and not isinstance(body.get("gradeLevel"), bool)
        else invite["metadata"]["gradeLevel"]
    )

    student = {
        "id": new_id("student"),
        "householdId": invite["householdId"],
        "name": name,
        "gradeLevel": grade_level,
        "createdAt": now_iso(),
    }
    store.students[student["id"]] = student

    household = store.households[invite["householdId"]]
    household["studentIds"].append(student["id"])

    invite["redeemedAt"] = now_iso()
    invite["redeemedById"] = student["id"]
    append_audit(
        store,
        {
            "type": "invite.redeemed",
            "householdId": invite["householdId"],
            "role": invite["role"],
            "studentId": student["id"],
        },
    )

    return {
        "role": "student",
        "student": student,
    }


def sanitize_guardian(guardian: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": guardian["id"],
        "email": guardian["email"],
        "householdId": guardian["householdId"],
    }


def sanitize_invite(invite: dict[str, Any]) -> dict[str, Any]:
    return {
        "code": invite["code"],
        "householdId": invite["householdId"],
        "role": invite["role"],
        "expiresAt": invite["expiresAt"],
        "redeemedAt": invite["redeemedAt"],
        "metadata": invite["metadata"],
    }


def normalize_email(email: str) -> str:
    return email.strip().lower()
