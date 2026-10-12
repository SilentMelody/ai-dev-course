"""本地 AI 后端（练习版）：前端只和它说话，模型密钥藏在后端。

运行（项目根目录）：
  source .venv/bin/activate
  python lessons/0.4-前端AI后端协作/exercise/server.py

接口约定：
  POST /v1/chat
    请求: {"messages": [{"role": "user", "content": "..."}],
           "stream": true, "temperature": 0.7, "max_tokens": 1024}
    非流式: HTTP 200, application/json {choices, usage}
    流式:   HTTP 200, text/event-stream  data: {...} ... data: [DONE]
  GET /     托管前端构建产物（构建后可用）
  OPTIONS   CORS 预检放行

对照 examples/server.py，这里故意删掉了两个功能，编程题就是要你补回来。
"""

import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

# ---------- 配置 ----------
PROJECT_ROOT = Path(__file__).resolve().parents[3]  # llm_study 项目根目录
load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.environ["DEEPSEEK_API_KEY"]
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
PORT = int(os.environ.get("AI_BACKEND_PORT", "8001"))
FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"


def build_deepseek_body(payload: dict) -> dict:
    """把前端请求翻译成 DeepSeek 请求。

    TODO 题 1：把 temperature 和 max_tokens 从前端请求透传给 DeepSeek。
    现在这两个值写死了；改成从 payload 里取，前端没传时用默认值
    （temperature=0.7, max_tokens=1024），传了就原样透传。
    改完后用下面命令验证（应有 temperature/max_tokens 生效）：
      curl -X POST http://127.0.0.1:8001/v1/chat \
        -H 'Content-Type: application/json' \
        -d '{"messages":[{"role":"user","content":"你好"}],"stream":false,"max_tokens":30}'
    """
    return {
        "model": payload.get("model", DEEPSEEK_MODEL),
        "messages": payload.get("messages", []),
        "stream": bool(payload.get("stream", True)),
        "temperature": payload.get("temperature", 0.7),
        "max_tokens": payload.get("max_tokens", 1024),
    }


def upstream_headers() -> dict:
    return {"Authorization": f"Bearer {API_KEY}"}


class Handler(BaseHTTPRequestHandler):
    server_version = "AIBackend/0.1"

    # ---------- CORS ----------
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    # ---------- GET：托管前端 ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/v1/"):
            self._send_json(404, {"error": "接口不存在"})
            return

        if not FRONTEND_DIST.exists():
            self._send_text(
                200,
                "<h1>AI 后端（练习版）已启动</h1>"
                "<p>开发模式：<code>cd exercise/frontend &amp;&amp; npm run dev</code>，"
                "打开 <code>http://localhost:5173</code></p>",
                "text/html; charset=utf-8",
            )
            return

        rel = parsed.path.lstrip("/") or "index.html"
        target = (FRONTEND_DIST / rel).resolve()
        if not target.is_relative_to(FRONTEND_DIST.resolve()) or not target.is_file():
            target = FRONTEND_DIST / "index.html"
        ctype, _ = mimetypes.guess_type(str(target))
        self._send_file(200, target, ctype or "application/octet-stream")

    # ---------- POST /v1/chat ----------
    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/v1/chat":
            self._send_json(404, {"error": "接口不存在"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "请求体必须是合法 JSON"})
            return

        # TODO 题 2（选做）：加参数校验。
        # messages 缺失、不是数组、或为空时，返回 400 + {"error": "messages 字段缺失或为空"}。
        # 提示：用 self._send_json(400, {...})，参考上面的 JSON 解析失败分支。
        # 加完后验证：curl -X POST http://127.0.0.1:8001/v1/chat \
        #   -H 'Content-Type: application/json' -d '{"messages":[]}'
        # 应返回 400 而不是把空 messages 发给上游模型。

        body = build_deepseek_body(payload)
        print(body)

        if not payload.get("messages") or not isinstance(payload.get("messages"), list) or len(payload.get("messages")) == 0:
            self._send_json(400, {"error": "messages 字段缺失或为空"})
            return

        try:
            if payload.get("stream", True):
                self._proxy_stream(body)
            else:
                self._proxy_once(body)
        except httpx.HTTPStatusError as exc:
            self._send_json(502, {"error": f"上游模型服务错误：{exc.response.status_code}"})
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            self._send_json(502, {"error": f"连不上上游模型服务：{exc}"})

    # ---------- 非流式代理 ----------
    def _proxy_once(self, body: dict):
        with httpx.Client(verify=False, timeout=60) as client:
            resp = client.post(
                f"{DEEPSEEK_BASE_URL}/chat/completions",
                json=body,
                headers=upstream_headers(),
            )
            resp.raise_for_status()
        self._send_json(200, resp.json())

    # ---------- 流式代理 ----------
    def _proxy_stream(self, body: dict):
        with httpx.stream(
            "POST",
            f"{DEEPSEEK_BASE_URL}/chat/completions",
            json=body,
            headers=upstream_headers(),
            timeout=60,
            verify=False,
        ) as upstream:
            upstream.raise_for_status()

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            # SSE 没有 Content-Length，body 的结束靠"关闭连接"标记，
            # 必须显式 Connection: close，否则客户端会一直等
            self.send_header("Connection", "close")
            self.close_connection = True
            self._cors()
            self.end_headers()

            finished = False
            for line in upstream.iter_lines():
                if not line.startswith("data: "):
                    continue
                if line == "data: [DONE]":
                    finished = True
                try:
                    self.wfile.write((line + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    return
                if finished:
                    # 契约：见到 [DONE] 就是流结束，主动 break，不等连接关闭
                    break

            if not finished:
                try:
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    return

    # ---------- 响应工具 ----------
    def _send_json(self, status: int, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _send_text(self, status: int, text: str, ctype: str):
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, status: int, path: Path, ctype: str):
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {self.address_string()} {fmt % args}")


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    """客户端中途断开（点"停止"）会触发 ConnectionResetError，属正常现象，不刷屏。"""

    def handle_error(self, request, client_address):
        err = sys.exc_info()[1]
        if isinstance(err, (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def main():
    server = QuietThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"AI 后端（练习版）已启动: http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
