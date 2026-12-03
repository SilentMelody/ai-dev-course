"""Serve the learning site and use the root .env for DeepSeek requests."""

import argparse
from pathlib import Path
from typing import Literal

import httpx
import uvicorn
from dotenv import dotenv_values
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent
DEFAULT_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-v4-flash"


class Message(BaseModel):
    role: Literal["system", "user"]
    content: str = Field(min_length=1, max_length=65_536)


class Completion(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=2)
    max_tokens: int = Field(ge=1, le=1400)


def error_response(status: int, message: str, *, code: str | None = None) -> JSONResponse:
    error = {"message": message}
    if code:
        error["code"] = code
    return JSONResponse({"error": error}, status_code=status)


def create_app(env_file: Path = ROOT / ".env") -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.get("/api/deepseek/config")
    async def config():
        values = dotenv_values(env_file)
        configured = bool((values.get("DEEPSEEK_API_KEY") or "").strip())
        return JSONResponse({"configured": configured}, headers={"Cache-Control": "no-store"})

    @app.post("/api/deepseek/completions")
    async def completions(body: Completion, request: Request):
        origin = request.headers.get("origin")
        if origin is not None and origin != f"http://{request.headers['host']}":
            return error_response(403, "请求来源与本地学习站点不匹配。")

        values = dotenv_values(env_file)
        key = (values.get("DEEPSEEK_API_KEY") or "").strip()
        if not key:
            return error_response(503, "请先配置 API Key", code="missing_key")

        base_url = (values.get("DEEPSEEK_BASE_URL") or DEFAULT_URL).strip().rstrip("/")
        model = (values.get("DEEPSEEK_MODEL") or DEFAULT_MODEL).strip()
        try:
            async with httpx.AsyncClient(timeout=40, follow_redirects=False) as client:
                upstream = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        **body.model_dump(),
                        "model": model,
                        "thinking": {"type": "disabled"},
                        "stream": False,
                    },
                )
        except httpx.TimeoutException:
            return error_response(504, "连接 DeepSeek 超时，请重试。")
        except (httpx.RequestError, httpx.InvalidURL, ValueError):
            return error_response(502, "无法连接 DeepSeek，请检查 .env 中的 API 配置和网络。")

        try:
            data = upstream.json()
        except ValueError:
            data = None
        upstream_error = data.get("error") if isinstance(data, dict) else None
        if not upstream.is_success or upstream_error:
            detail = upstream_error.get("message") if isinstance(upstream_error, dict) else None
            detail = detail.replace(key, "••••")[:500] if isinstance(detail, str) else "模型服务返回错误。"
            status = upstream.status_code if 400 <= upstream.status_code < 600 else 502
            return error_response(status, detail)

        choices = data.get("choices") if isinstance(data, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            return error_response(502, "DeepSeek 没有返回可用的文本，请重试。")
        return {
            "choices": [{
                "message": {"content": content.replace(key, "••••")},
                "finish_reason": "length" if choice.get("finish_reason") == "length" else "stop",
            }]
        }

    app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="study")
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8764)
    options = parser.parse_args()
    uvicorn.run(create_app(), host="127.0.0.1", port=options.port)
