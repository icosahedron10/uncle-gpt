from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from uncle_gpt_api.main import create_app
from uncle_gpt_api.store import create_store
from uncle_gpt_api.utils import now_iso


def test_guardian_auth_enforces_invite_only_login_otp_invites_and_boundaries() -> None:
    store = create_store()
    client = TestClient(create_app(store=store))

    denied = client.post("/v1/auth/request-link", json={"email": "unknown@example.com"})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "INVITE_REQUIRED"

    challenge = client.post("/v1/auth/request-link", json={"email": "guardian@example.com"})
    assert challenge.status_code == 201
    challenge_body = challenge.json()

    magic_link_token = parse_qs(urlparse(challenge_body["magicLink"]).query)["token"][0]

    verified = client.post(
        "/v1/auth/verify-otp",
        json={
            "email": "guardian@example.com",
            "otp": challenge_body["otp"],
            "magicLinkToken": magic_link_token,
        },
    )
    assert verified.status_code == 200
    verified_body = verified.json()
    assert isinstance(verified_body["token"], str)

    replay = client.post(
        "/v1/auth/verify-otp",
        json={
            "email": "guardian@example.com",
            "otp": challenge_body["otp"],
            "magicLinkToken": magic_link_token,
        },
    )
    assert replay.status_code == 409
    assert replay.json()["error"]["code"] == "LOGIN_REPLAYED"

    invite = client.post(
        "/v1/invites/create",
        headers={"Authorization": f"Bearer {verified_body['token']}"},
        json={"role": "student", "studentName": "Jordan", "gradeLevel": 2},
    )
    assert invite.status_code == 201
    invite_body = invite.json()
    assert invite_body["role"] == "student"

    redeemed = client.post("/v1/invites/redeem", json={"code": invite_body["code"]})
    assert redeemed.status_code == 201
    redeemed_body = redeemed.json()
    assert redeemed_body["student"]["name"] == "Jordan"

    progress = client.get(
        f"/v1/guardian/students/{redeemed_body['student']['id']}/progress",
        headers={"Authorization": f"Bearer {verified_body['token']}"},
    )
    assert progress.status_code == 200
    assert progress.json()["student"]["id"] == redeemed_body["student"]["id"]

    store.households["household_other"] = {
        "id": "household_other",
        "name": "Other Household",
        "guardianIds": [],
        "studentIds": ["student_other"],
        "createdAt": now_iso(),
    }
    store.students["student_other"] = {
        "id": "student_other",
        "householdId": "household_other",
        "name": "Other",
        "gradeLevel": 4,
        "createdAt": now_iso(),
    }

    forbidden = client.get(
        "/v1/guardian/students/student_other/progress",
        headers={"Authorization": f"Bearer {verified_body['token']}"},
    )
    assert forbidden.status_code == 403
