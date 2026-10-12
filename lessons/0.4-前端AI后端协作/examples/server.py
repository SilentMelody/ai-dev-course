"""本地 AI 后端：前端只和它说话，模型密钥藏在后端。

为什么要有这一层（0.4 课核心）：
- 前端是公开的，密钥一旦进浏览器 = 泄露给全世界；
- 前端只认我们自己定义的 /v1/chat 接口，供应商细节（URL、鉴权、流式格式）全藏在后端；
- 以后加缓存、限流、审计、换模型，前端一行不用改。

接口约定（自拟，保持 OpenAI 兼容风格）：
  POST /v1/chat
    请求: {"messages": [{"role": "user", "content": "..."}],
           "stream": true, "temperature": 0.7, "max_tokens": 1024}
    非流式: HTTP 200, application/json
            {"choices": [{"message": {"content": "..."}}], "usage": {...}}
    流式:   HTTP 200, text/event-stream
            data: {"choices": [{"delta": {"content": "你"}}]}
            data: [DONE]
  GET /      托管前端构建产物（examples/frontend/dist），未构建时返回提示页
  OPTIONS    CORS 预检放行（浏览器跨域 POST 前会先发）

运行（项目根目录）：
  source .venv/bin/activate
  python lessons/0.4-前端AI后端协作/examples/server.py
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
load_dotenv(PROJECT_ROOT / ".env")  # 从项目根目录读密钥

API_KEY = os.environ["DEEPSEEK_API_KEY"]
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
PORT = int(os.environ.get("AI_BACKEND_PORT", "8000"))
FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"


def build_deepseek_body(payload: dict) -> dict:
    """把前端请求翻译成 DeepSeek 请求——只透传需要的字段。"""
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
        # 开发期放行所有来源；生产环境应改成具体域名，见 README
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def do_OPTIONS(self):
        # 浏览器跨域 POST 前会先发预检（preflight），必须回 2xx 放行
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
                "<h1>AI 后端已启动</h1>"
                "<p>还没构建前端。二选一：</p>"
                "<ol>"
                "<li>开发模式：<code>cd examples/frontend &amp;&amp; npm run dev</code>，"
                "浏览器打开 <code>http://localhost:5173</code></li>"
                "<li>生产模式：<code>cd examples/frontend &amp;&amp; npm run build</code>，"
                "再刷新本页</li>"
                "</ol>",
                "text/html; charset=utf-8",
            )
            return

        rel = parsed.path.lstrip("/") or "index.html"
        target = (FRONTEND_DIST / rel).resolve()
        # 防目录穿越；SPA 找不到文件时回退到 index.html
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

        messages = payload.get("messages")
        if not messages or not isinstance(messages, list):
            self._send_json(400, {"error": "messages 字段缺失或为空"})
            return

        body = build_deepseek_body(payload)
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

    # ---------- 流式代理：上游 SSE 原样转发给浏览器 ----------
    def _proxy_stream(self, body: dict):
        with httpx.stream(
            "POST",
            f"{DEEPSEEK_BASE_URL}/chat/completions",
            json=body,
            headers=upstream_headers(),
            timeout=60,
            verify=False,
        ) as upstream:
            upstream.raise_for_status()  # 上游出错就还没发 200，还能回 JSON 错误

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            # SSE 没有 Content-Length，body 的结束靠"关闭连接"标记。
            # 必须显式 Connection: close，否则客户端会一直等后续数据
            self.send_header("Connection", "close")
            self.close_connection = True
            self._cors()
            self.end_headers()

            finished = False
            for line in upstream.iter_lines():
                if not line.startswith("data: "):
                    continue  # 空行 / 注释行直接跳过
                if line == "data: [DONE]":
                    finished = True
                try:
                    self.wfile.write((line + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    # 前端点了"停止"：浏览器断开了连接，别再写，直接结束
                    return
                if finished:
                    # 契约：见到 [DONE] 就是流结束。上游可能 keep-alive 不关连接，
                    # 必须主动 break，不能傻等 EOF（0.2 课客户端也是这么写的）
                    break

            # 保证我们自己的接口契约：结尾一定有 [DONE]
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
    # 每个连接一个线程：流式连接会长期占用线程，必须多线程，
    # 否则一个流会把其他请求全堵住。
    server = QuietThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"AI 后端已启动: http://127.0.0.1:{PORT}")
    print("POST /v1/chat  (stream: true 流式 SSE / false 普通 JSON)")
    print("GET  /         前端构建产物（examples/frontend/dist）")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
