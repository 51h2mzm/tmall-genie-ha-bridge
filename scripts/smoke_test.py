#!/usr/bin/env python3
"""Send mock Tmall Genie skill requests to a running bridge.

Usage:
  python3 smoke_test.py --base https://raspberrypi.tail4c407e.ts.net --secret <SKILL_PATH_SECRET>
  python3 smoke_test.py --base http://127.0.0.1:8080 --secret <secret> --intent query_env

Only read-only/safe intents are used by default. Do not pass control intents
unless you intend to operate the corresponding device.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_INTENTS = ["welcome", "query_env", "query_plug1_power"]


def call(base: str, secret: str, intent: str, utterance: str) -> dict:
    url = f"{base.rstrip('/')}/skill/{secret}"
    payload = {
        "sessionId": "smoke-test",
        "utterance": utterance,
        "intentName": intent,
        "slotEntities": [],
        "device": {"deviceOpenId": "smoke-test-device"},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, help="Cloud bridge base URL")
    parser.add_argument("--secret", required=True, help="SKILL_PATH_SECRET")
    parser.add_argument(
        "--intent",
        action="append",
        dest="intents",
        help="Intent to test; may be repeated",
    )
    parser.add_argument(
        "--utterance",
        default="查询温湿度",
        help="Utterance sent with each intent",
    )
    args = parser.parse_args()
    intents = args.intents or DEFAULT_INTENTS

    failed = False
    for intent in intents:
        try:
            result = call(args.base, args.secret, intent, args.utterance)
            reply = ((result.get("returnValue") or {}).get("reply")) or ""
            print(f"{intent}: {reply}")
        except urllib.error.HTTPError as exc:
            failed = True
            print(f"{intent}: HTTP {exc.code} {exc.read().decode('utf-8', 'replace')[:300]}")
        except Exception as exc:  # noqa: BLE001
            failed = True
            print(f"{intent}: ERROR {exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
