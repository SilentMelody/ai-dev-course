"""结合配置校验和依赖信号的本地 FastAPI 服务。"""

import json
import os
from collections.abc import Callable, Mapping

from fastapi import FastAPI
from fastapi.responses import JSONResponse, StreamingResponse

from practice import health_payload, load_config


def demo_events():
    for name, data in (("delta", {"text": "你好"}), ("done", {})):
        yield f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def create_app(
    env: Mapping[str, str],
    check_dependency: Callable[[], bool] = lambda: True,
) -> FastAPI:
    try:
        load_config(dict(env))
        configured = True
    except (TypeError, ValueError):
        configured = False

    service = FastAPI()

    def readiness() -> dict:
        try:
            dependency_ok = check_dependency() is True
        except Exception:
            dependency_ok = False
        return health_payload({"config": configured, "dependency": dependency_ok})

    @service.get("/healthz")
    def health():
        payload = readiness()
        return JSONResponse(payload, status_code=200 if payload["status"] == "ok" else 503)

    @service.get("/v1/demo")
    def demo():
        payload = readiness()
        if payload["status"] == "degraded":
            return JSONResponse(payload, status_code=503)
        return StreamingResponse(
            demo_events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
        )

    return service


# 样例的依赖是本地固定数据源。真实服务可换成带超时的就绪检查。
app = create_app(os.environ)
