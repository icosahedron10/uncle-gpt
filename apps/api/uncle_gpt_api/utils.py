import hashlib
import json
import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Mapping


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def random_digits(length: int) -> str:
    minimum = 10 ** (length - 1)
    maximum = 10**length - 1
    return str(minimum + secrets.randbelow(maximum - minimum + 1))


def normalize_text(value: Any) -> str:
    lowered = str(value or "").lower()
    normalized = re.sub(r"[^\w\s./+-]", " ", lowered)
    return re.sub(r"\s+", " ", normalized).strip()


def parse_numbers(value: Any) -> list[float]:
    matches = re.findall(r"-?\d+(?:\.\d+)?", str(value or ""))
    return [float(match) if "." in match else int(match) for match in matches]


def read_bearer_token(headers: Mapping[str, str]) -> str | None:
    raw = headers.get("authorization") or headers.get("Authorization")
    if not isinstance(raw, str):
        return None

    match = re.match(r"^Bearer\s+(.+)$", raw, flags=re.IGNORECASE)
    return match.group(1).strip() if match else None


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def hash_object(value: Any) -> str:
    return hashlib.sha256(stable_json(value).encode("utf-8")).hexdigest()
