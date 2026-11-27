from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from demo import event

app = FastAPI()


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/v1/demo")
def demo():
    return StreamingResponse((event("delta", {"text": "你好"}), event("done", {})),
                             media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
