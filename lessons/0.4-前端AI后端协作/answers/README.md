# 0.4 参考实现

- server.py 完成参数透传和空 messages 的 400 校验。密钥由服务端从项目根目录的 .env 读取。
- frontend/src/App.jsx 完成 AbortController、停止提示和流式模式切换。普通 JSON 响应一次性展示回答和 token 用量。

从仓库根目录启动后端。

    source .venv/bin/activate
    AI_BACKEND_PORT=8000 python3 lessons/0.4-前端AI后端协作/answers/server.py

在另一终端用原课的 Vite 工程作为脚手架，将答案放进临时目录后启动。

    lesson=lessons/0.4-前端AI后端协作
    work=$(mktemp -d)
    cp "$lesson"/examples/frontend/{package.json,package-lock.json,index.html,vite.config.js} "$work/"
    cp -R "$lesson/examples/frontend/src" "$work/"
    cp "$lesson/answers/frontend/src/App.jsx" "$work/src/App.jsx"
    cd "$work"
    npm ci
    npm run dev

验证空消息返回 400。

    curl -i http://127.0.0.1:8000/v1/chat -H 'Content-Type: application/json' -d '{"messages":[]}'

在网页依次启用和关闭「流式输出」发送同一个问题。流式把正文块依次渲染，在生成中可按「停止」并保留已出现的正文。非流式等待完整 JSON 再展示，可以取消仍在等待的请求。首字时间受模型和网络影响，应该在浏览器上实测。
