from __future__ import annotations

import asyncio
import inspect
import json
import logging
import os
import signal
from typing import Any

import httpx
import websockets

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("genie-pi-agent")

CLOUD_WS_URL = os.getenv("CLOUD_WS_URL", "").strip()
AGENT_SECRET = os.getenv("AGENT_SECRET", "").strip()
HA_URL = os.getenv("HA_URL", "http://127.0.0.1:8123").rstrip("/")
HA_TOKEN = os.getenv("HA_TOKEN", "").strip()
HA_SCRIPT = os.getenv("HA_SCRIPT", "genie_command").strip()
RECONNECT_DELAY = float(os.getenv("RECONNECT_DELAY", "5"))

# websockets 12/13 uses extra_headers; websockets 14+ uses
# additional_headers. Pick the right keyword for whatever is installed.
_CONNECT_PARAMS = inspect.signature(websockets.connect).parameters
_HEADER_KWARG = (
    "additional_headers" if "additional_headers" in _CONNECT_PARAMS else "extra_headers"
)


def _extract_speech(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    speech = payload.get("speech")
    if isinstance(speech, str) and speech.strip():
        return speech.strip()
    if isinstance(speech, dict):
        plain = speech.get("plain")
        if isinstance(plain, dict):
            value = plain.get("speech")
            if isinstance(value, str) and value.strip():
                return value.strip()
    response = payload.get("response")
    if isinstance(response, dict):
        return _extract_speech(response)
    return ""


async def call_home_assistant(intent: str, text: str) -> str:
    if not HA_TOKEN:
        return "Home Assistant 的长效访问令牌还没有配置。"

    async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
        response = await client.post(
            f"{HA_URL}/api/services/script/{HA_SCRIPT}?return_response",
            headers={"Authorization": f"Bearer {HA_TOKEN}"},
            json={"intent": intent, "text": text},
        )
        response.raise_for_status()
        data = response.json()

    return _extract_speech(data.get("service_response") or {})


async def handle_command(
    websocket: Any,
    send_lock: asyncio.Lock,
    message: dict[str, Any],
) -> None:
    request_id = str(message.get("request_id") or "")
    intent = str(message.get("intent") or "unknown")
    text = str(message.get("text") or "")
    logger.info("command request_id=%s intent=%s text=%r", request_id, intent, text[:200])

    try:
        speech = await call_home_assistant(intent, text)
        if not speech:
            speech = "Home Assistant 没有返回可以播报的内容。"
        payload = {
            "type": "response",
            "request_id": request_id,
            "speech": speech,
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("Home Assistant call failed for intent=%s", intent)
        payload = {
            "type": "response",
            "request_id": request_id,
            "error": str(exc),
        }

    try:
        async with send_lock:
            await websocket.send(json.dumps(payload, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        logger.exception("failed to send response to cloud bridge")


async def run_connection() -> None:
    headers = {"Authorization": f"Bearer {AGENT_SECRET}"}
    connect_kwargs: dict[str, Any] = {
        "ping_interval": 20,
        "ping_timeout": 20,
        "close_timeout": 5,
    }
    connect_kwargs[_HEADER_KWARG] = headers

    async with websockets.connect(CLOUD_WS_URL, **connect_kwargs) as websocket:
        logger.info("connected to cloud bridge: %s", CLOUD_WS_URL)
        await websocket.send(
            json.dumps(
                {
                    "type": "hello",
                    "agent": "raspberrypi-iny3",
                    "version": "0.1.0",
                },
                ensure_ascii=False,
            )
        )
        send_lock = asyncio.Lock()
        tasks: set[asyncio.Task[None]] = set()

        async for raw_message in websocket:
            try:
                message = json.loads(raw_message)
            except json.JSONDecodeError:
                logger.warning("ignored non-JSON message from cloud bridge")
                continue
            if not isinstance(message, dict) or message.get("type") != "command":
                continue

            task = asyncio.create_task(handle_command(websocket, send_lock, message))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

        for task in tasks:
            task.cancel()


async def main() -> None:
    if not CLOUD_WS_URL:
        raise SystemExit("CLOUD_WS_URL is not set")
    if not AGENT_SECRET:
        raise SystemExit("AGENT_SECRET is not set")
    if not HA_TOKEN:
        logger.warning("HA_TOKEN is not set; every voice command will fail")
    if not HA_URL:
        raise SystemExit("HA_URL is not set")

    stop = asyncio.Event()

    def _stop(*_: Any) -> None:
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _stop)
        except NotImplementedError:
            pass

    while not stop.is_set():
        try:
            await run_connection()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            if stop.is_set():
                break
            logger.warning("cloud connection lost: %s; reconnecting in %.0fs", exc, RECONNECT_DELAY)
            try:
                await asyncio.wait_for(stop.wait(), timeout=RECONNECT_DELAY)
            except asyncio.TimeoutError:
                pass


if __name__ == "__main__":
    asyncio.run(main())
