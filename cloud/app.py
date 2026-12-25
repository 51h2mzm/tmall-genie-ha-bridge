from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

import push

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("genie-bridge")

AGENT_SECRET = os.getenv("AGENT_SECRET", "")
SKILL_PATH_SECRET = os.getenv("SKILL_PATH_SECRET", "")
TMALL_TOKEN = os.getenv("TMALL_TOKEN", "")
NOTIFY_SECRET = os.getenv("NOTIFY_SECRET", "")
SKILL_TIMEOUT = float(os.getenv("SKILL_TIMEOUT", "1.6"))
STATIC_DIR = Path(__file__).resolve().parent / "static" / "aligenie"

app = FastAPI(title="Tmall Genie -> Home Assistant bridge", version="0.1.0")


class AgentConnection:
    def __init__(self, websocket: WebSocket) -> None:
        self.websocket = websocket
        self.send_lock = asyncio.Lock()
        self.name = "unknown"

    async def send(self, payload: dict[str, Any]) -> None:
        async with self.send_lock:
            await self.websocket.send_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            )


class AgentHub:
    """Maintains the outbound WebSocket connection from the Raspberry Pi."""

    def __init__(self) -> None:
        self.agents: list[AgentConnection] = []
        self.pending: dict[str, asyncio.Future[str]] = {}

    def add(self, connection: AgentConnection) -> None:
        self.agents.append(connection)
        logger.info("agent connected: %s (total=%d)", connection.name, len(self.agents))

    def remove(self, connection: AgentConnection) -> None:
        if connection in self.agents:
            self.agents.remove(connection)
        logger.info("agent disconnected: %s (total=%d)", connection.name, len(self.agents))

    def resolve(self, request_id: str, speech: Optional[str], error: Optional[str]) -> None:
        future = self.pending.get(request_id)
        if future is None or future.done():
            return
        if error:
            future.set_exception(RuntimeError(error))
        else:
            future.set_result(speech or "")

    async def request(
        self,
        *,
        intent: str,
        text: str,
        slots: list[dict[str, Any]],
        session_id: str,
    ) -> str:
        if not self.agents:
            raise RuntimeError("no agent connected")

        request_id = uuid.uuid4().hex
        loop = asyncio.get_running_loop()
        future: asyncio.Future[str] = loop.create_future()
        self.pending[request_id] = future

        try:
            # A POC uses one Pi. If a cleanup race leaves an old connection first,
            # retry once with the next connection.
            last_error: Optional[Exception] = None
            for connection in list(self.agents):
                try:
                    await connection.send(
                        {
                            "type": "command",
                            "request_id": request_id,
                            "intent": intent,
                            "text": text,
                            "slots": slots,
                            "session_id": session_id,
                        }
                    )
                    return await asyncio.wait_for(future, timeout=SKILL_TIMEOUT)
                except asyncio.TimeoutError:
                    raise
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    logger.warning("send to agent failed: %s", exc)
            if last_error:
                raise last_error
            raise RuntimeError("no usable agent connection")
        finally:
            self.pending.pop(request_id, None)


hub = AgentHub()


def _skill_response(
    speech: str,
    *,
    return_code: str = "0",
    return_message: str = "",
) -> dict[str, Any]:
    return {
        "returnCode": return_code,
        "returnErrorSolution": "",
        "returnMessage": return_message,
        "returnValue": {
            "reply": speech,
            "resultType": "RESULT",
            "executeCode": "SUCCESS" if return_code == "0" else "EXECUTE_ERROR",
        },
    }


async def _handle_skill_request(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:  # noqa: BLE001
        logger.warning("skill request was not valid JSON")
        return JSONResponse(
            status_code=400,
            content=_skill_response("请求格式不正确。", return_code="1"),
        )

    if not isinstance(payload, dict):
        return JSONResponse(
            status_code=400,
            content=_skill_response("请求格式不正确。", return_code="1"),
        )

    if TMALL_TOKEN:
        incoming_token = str(payload.get("token") or "")
        if incoming_token != TMALL_TOKEN:
            logger.warning("rejected skill request with a bad token")
            return JSONResponse(
                status_code=403,
                content=_skill_response("技能鉴权失败。", return_code="1"),
            )

    intent = str(payload.get("intentName") or payload.get("intent") or "unknown")
    utterance = str(payload.get("utterance") or "")
    session_id = str(payload.get("sessionId") or "")
    slots = payload.get("slotEntities") or []
    if not isinstance(slots, list):
        slots = []

    # Capture the device identity for the later message-push step. This is a
    # device openId, not a Home Assistant credential.
    device = payload.get("device") or {}
    device_open_id = device.get("deviceOpenId") if isinstance(device, dict) else None
    if device_open_id:
        push.remember_device_open_id(device_open_id)
        logger.info("skill intent=%s deviceOpenId=%s", intent, device_open_id)

    logger.info(
        "skill intent=%s utterance=%r slots=%d",
        intent,
        utterance[:200],
        len(slots),
    )

    try:
        speech = await hub.request(
            intent=intent,
            text=utterance,
            slots=slots,
            session_id=session_id,
        )
    except asyncio.TimeoutError:
        logger.warning("agent response timed out for intent=%s", intent)
        speech = "我正在处理，请稍后再问我一次。"
    except Exception:  # noqa: BLE001
        logger.exception("skill request failed for intent=%s", intent)
        speech = "家庭助手暂时联系不上 Home Assistant。"

    return JSONResponse(content=_skill_response(speech or "我没有听清楚。"))


@app.get("/")
async def root() -> dict[str, str]:
    return {"service": "tmall-genie-ha-bridge", "status": "ok"}


@app.post("/")
async def skill_root(request: Request) -> JSONResponse:
    if SKILL_PATH_SECRET:
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    return await _handle_skill_request(request)


@app.post("/genie")
async def skill_genie(request: Request) -> JSONResponse:
    if SKILL_PATH_SECRET:
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    return await _handle_skill_request(request)


@app.post("/skill/{secret}")
async def skill_secret(secret: str, request: Request) -> JSONResponse:
    if not SKILL_PATH_SECRET or secret != SKILL_PATH_SECRET:
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    return await _handle_skill_request(request)


@app.post("/skill/{secret}/")
async def skill_secret_slash(secret: str, request: Request) -> JSONResponse:
    if not SKILL_PATH_SECRET or secret != SKILL_PATH_SECRET:
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    return await _handle_skill_request(request)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "agents": len(hub.agents),
        "pending": len(hub.pending),
        "skill_path_secret": bool(SKILL_PATH_SECRET),
        "tmall_token": bool(TMALL_TOKEN),
        "notify_secret": bool(NOTIFY_SECRET),
        "push_configured": push.configured(),
    }


@app.post("/notify")
async def notify(request: Request) -> JSONResponse:
    """Called by HA to make the speaker announce something.

    The endpoint is public only in the sense that it is reachable over HTTPS;
    it requires a separate bearer token and never exposes HA itself.
    """
    if not NOTIFY_SECRET:
        return JSONResponse(status_code=503, content={"ok": False, "detail": "NOTIFY_SECRET is not configured"})
    if request.headers.get("authorization", "") != f"Bearer {NOTIFY_SECRET}":
        return JSONResponse(status_code=403, content={"ok": False, "detail": "forbidden"})

    try:
        payload = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse(status_code=400, content={"ok": False, "detail": "invalid JSON"})
    text = str((payload or {}).get("text") or "").strip()
    if not text:
        return JSONResponse(status_code=400, content={"ok": False, "detail": "text is required"})

    if not push.configured():
        return JSONResponse(status_code=503, content={"ok": False, "detail": "push is not configured"})

    ok, detail = await push.push_text(text)
    if not ok:
        logger.error("push failed: %s", detail)
        return JSONResponse(status_code=502, content={"ok": False, "detail": detail})
    return JSONResponse(content={"ok": True, "detail": detail})


@app.get("/aligenie/{filename}")
async def verification_file(filename: str) -> FileResponse:
    # Tmall's server-ownership check asks for a file such as
    # /aligenie/0386cdbe9a64dae813d2e8a2ebe5e5fb.txt.
    if "/" in filename or "\\" in filename or filename in {"", ".", ".."}:
        raise HTTPException(status_code=404, detail="Not Found")
    path = (STATIC_DIR / filename).resolve()
    if STATIC_DIR.resolve() not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(path)


@app.get("/{filename}.txt")
async def root_verification_file(filename: str) -> PlainTextResponse:
    # Some skill-platform flows ask for the verification file at the root.
    if "/" in filename or "\\" in filename or filename in {"", ".", ".."}:
        raise HTTPException(status_code=404, detail="Not Found")
    path = (STATIC_DIR / f"{filename}.txt").resolve()
    if STATIC_DIR.resolve() not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Not Found")
    return PlainTextResponse(path.read_text(encoding="utf-8"))


@app.websocket("/agent")
async def agent_websocket(websocket: WebSocket) -> None:
    await websocket.accept()

    if not AGENT_SECRET:
        logger.error("AGENT_SECRET is not configured; refusing agent connection")
        await websocket.close(code=1011, reason="AGENT_SECRET is not configured")
        return

    provided = ""
    authorization = websocket.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()
    if not provided:
        provided = str(websocket.query_params.get("secret") or "")

    if provided != AGENT_SECRET:
        logger.warning("rejected agent connection with a bad secret")
        await websocket.close(code=1008, reason="unauthorized")
        return

    connection = AgentConnection(websocket)
    hub.add(connection)
    try:
        while True:
            message = await websocket.receive_text()
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                logger.warning("ignored non-JSON agent message")
                continue
            if not isinstance(data, dict):
                continue

            message_type = data.get("type")
            if message_type == "response":
                hub.resolve(
                    str(data.get("request_id") or ""),
                    data.get("speech"),
                    data.get("error"),
                )
            elif message_type == "hello":
                connection.name = str(data.get("agent") or "pi")
                logger.info("agent hello: %s", data)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        logger.exception("agent websocket error")
    finally:
        hub.remove(connection)


# Keep the importable app uvicorn-friendly.
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8080")),
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )
