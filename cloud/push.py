from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

import httpx

HOST = "openapi.aligenie.com"
PATH = "/v1.0/iap/notifications"
URL = f"https://{HOST}{PATH}"


def _now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hmac_sha256_hex(secret: str, message: str) -> str:
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def configured() -> bool:
    required = (
        "GENIE_PUSH_ACCESS_KEY",
        "GENIE_PUSH_ACCESS_SECRET",
        "GENIE_PUSH_TEMPLATE_ID",
        "GENIE_PUSH_SKILL_ID",
    )
    if not all(os.getenv(name, "") for name in required):
        return False
    target_type, target_id = _target()
    if not target_id:
        return False
    # OrganizationId is only required for the union-id target types.
    if target_type.endswith("_UNION_ID") and not os.getenv("GENIE_PUSH_ORG_ID", ""):
        return False
    return True


# The skill request carries device.deviceOpenId. Remember it so a later
# HA-initiated message can target the same speaker without another skill call.
_LAST_DEVICE_OPEN_ID: dict[str, str] = {"value": ""}


def remember_device_open_id(device_open_id: Optional[str]) -> None:
    if device_open_id:
        value = str(device_open_id).strip()
        # Smoke tests and latency probes must not replace the real speaker id.
        if value and value not in {"smoke-test-device", "latency-probe"}:
            _LAST_DEVICE_OPEN_ID["value"] = value


def _target() -> tuple[str, str]:
    target_id = os.getenv("GENIE_PUSH_TARGET_ID", "") or _LAST_DEVICE_OPEN_ID["value"]
    # The Java reference defaults to USER_OPEN_ID. This bridge defaults to the
    # device openId because that is what a custom skill request contains.
    target_type = os.getenv("GENIE_PUSH_TARGET_TYPE", "DEVICE_OPEN_ID")
    return target_type, target_id


async def push_text(text: str) -> tuple[bool, str]:
    if not configured():
        return False, "push not configured"

    target_type, target_id = _target()
    unicast = {
        "PlaceHolder": {
            os.getenv("GENIE_PUSH_PLACEHOLDER", "content"): text,
        },
        "MessageTemplateId": os.getenv("GENIE_PUSH_TEMPLATE_ID", ""),
        "EncodeType": "SKILL_ID",
        "EncodeKey": os.getenv("GENIE_PUSH_SKILL_ID", ""),
        "SendTarget": {
            "TargetIdentity": target_id,
            "TargetType": target_type,
        },
        "IsDebug": os.getenv("GENIE_PUSH_IS_DEBUG", "true").lower() != "false",
    }
    organization_id = os.getenv("GENIE_PUSH_ORG_ID", "")
    if organization_id:
        unicast["OrganizationId"] = organization_id
    body = {
        "NotificationUnicastRequest": unicast,
        "TenantInfo": {},
    }
    payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    headers = {
        "content-type": "application/json",
        "host": HOST,
        "x-acs-action": "PushNotifications",
        "x-acs-version": "iap_1.0",
        "x-acs-date": _now_iso(),
        "x-acs-signature-nonce": str(uuid.uuid4()),
    }
    canonical_headers = "".join(f"{key}:{value}\n" for key, value in sorted(headers.items()))
    signed_names = ";".join(sorted(headers))
    canonical_request = (
        f"PUT\n{PATH}\n\n"
        + canonical_headers
        + "\n"
        + signed_names
        + "\n"
        + _sha256_hex(payload)
    )
    string_to_sign = "ACS3-HMAC-SHA256\n" + _sha256_hex(canonical_request.encode("utf-8"))
    signature = _hmac_sha256_hex(
        os.getenv("GENIE_PUSH_ACCESS_SECRET", ""), string_to_sign
    )
    headers["authorization"] = (
        "ACS3-HMAC-SHA256 Credential="
        + os.getenv("GENIE_PUSH_ACCESS_KEY", "")
        + ", SignedHeaders="
        + signed_names
        + ", Signature="
        + signature
    )

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as client:
            response = await client.put(URL, headers=headers, content=payload)
        if response.status_code != 200:
            return False, f"HTTP {response.status_code}: {response.text[:1000]}"
        return True, response.text[:1000]
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
