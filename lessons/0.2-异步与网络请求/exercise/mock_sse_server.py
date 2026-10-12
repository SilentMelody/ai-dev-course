"""本地 mock LLM 流式服务端：模拟 OpenAI 形状的 SSE 响应，纯标准库实现。"""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8000


class StreamHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def write_sse(self, text: str) -> None:
        """按 SSE 格式写一个事件：data: 内容 + 空行结束。"""
        self.wfile.write(f"data: {text}\n\n".encode("utf-8"))
        self.wfile.flush()

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", 0))
        # self.rfile.read(length)
        messages = json.loads(self.rfile.read(length).decode("utf-8")).get("messages", [])
        last_user_message_contet = [x for x in messages if x["role"] == "user"][-1].get("content", "")
        print(last_user_message_contet)
        answer = f"你说的是：{last_user_message_contet}"

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        # 真实服务端（如 OpenAI）用 chunked 编码并保持连接；
        # 本地 demo 简化：不声明 Content-Length，靠关闭连接标记响应结束。
        self.send_header("Connection", "close")
        self.send_header("Access-Control-Allow-Origin", "*")  # 以后前端直连时需要
        self.end_headers()

        # 将 answer 按每2个字一个 chunk 分割
        chunks = [answer[i:i+2] for i in range(0, len(answer), 2)]
        for chunk in chunks:
            payload = {
                "id": "chatcmpl-demo",
                "object": "chat.completion.chunk",
                "choices": [{"delta": {"content": chunk}, "index": 0}],
            }
            self.write_sse(json.dumps(payload, ensure_ascii=False))
            time.sleep(0.5)  # 模拟真实生成速度

        self.write_sse("[DONE]")
        self.close_connection = True

    def log_message(self, *args):
        pass  # 静默，避免刷屏


if __name__ == "__main__":
    print(f"mock SSE server: http://127.0.0.1:{PORT}/v1/chat/completions")
    ThreadingHTTPServer(("127.0.0.1", PORT), StreamHandler).serve_forever()
