# uncle-gpt

K-6 math tutor for family use. The repo is organized as a local-server-first monorepo:

- `apps/api`: self-hosted FastAPI HTTP API with modular policy, pathway, tutor, auth, and session-store internals.
- `apps/mobile`: Expo React Native app shell for iOS and Android with `student` and `guardian` role flows.

## Current Scope

The backend uses FastAPI with an in-memory store so the core flows are runnable locally before choosing a database. It implements the public v1 contracts, GPT-5.4-nano structured-output intake routing, mastery-gated steps, constrained fallback shape for unmatched educational prompts, invite-only guardian/student onboarding, guardian auth with magic link plus OTP, and guardian transcript/progress visibility.

Nano is the source of truth for whether a prompt is answerable and which tutoring route to use. The server still controls structured-output validation, pathway execution, step locking, answer validation, hint thresholds, transcript retention, and final-answer gating.

## Requirements

- Python 3.12+ for the FastAPI backend.
- Node.js 20.19+ for Expo SDK 55 compatibility.
- npm for workspace scripts.
- Expo CLI through `npx expo` or a local install when running the mobile app.

Expo SDK 55 targets React Native 0.83 and React 19.2.

## Run

```bash
python -m pip install -r apps/api/requirements.txt
npm test
npm run dev:api
```

The API listens on `http://localhost:8787` by default.

Set these variables before starting session routes:

```bash
OPENAI_API_KEY=...
OPENAI_ROUTER_MODEL=gpt-5.4-nano
OPENAI_ROUTER_TIMEOUT_MS=4000
```

Development seed data:

- Guardian email: `guardian@example.com`
- Student ID: `student_dev`
- Household ID: `household_dev`

For remote family access, put an HTTPS tunnel in front of the local API and set the mobile app's API server field to that tunnel URL. For Android emulator local testing, use the host alias your emulator expects instead of `localhost`.

## API Contracts

Implemented v1 routes:

- `POST /v1/auth/request-link`
- `POST /v1/auth/verify-otp`
- `POST /v1/invites/create`
- `POST /v1/invites/redeem`
- `POST /v1/sessions/start`
- `POST /v1/sessions/{id}/submit-step`
- `POST /v1/sessions/{id}/request-hint`
- `GET /v1/sessions/{id}/state`
- `GET /v1/guardian/students/{id}/progress`
- `GET /v1/guardian/sessions/{id}/transcript`

Mutating routes support `Idempotency-Key`; guardian-only routes require `Authorization: Bearer <token>`.

## Test Coverage

The Node test suite covers:

- GPT-5.4-nano router schema requests and response parsing
- Nano-driven answerability/refusal decisions
- pathway execution from Nano-selected routes and extracted inputs
- taxonomy-gap fallback when Nano selects `constrained_fallback`
- locked-step mastery flow and final answer gating
- hint threshold behavior
- invite-only guardian login
- OTP replay protection
- guardian progress authorization boundaries
