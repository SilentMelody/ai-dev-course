import { useEffect, useRef, useState } from 'react'

// 后端地址：0.4 课自己的后端（server.py），不是 DeepSeek 原生接口。
// 默认 8000；换端口/部署到别的机器时用 VITE_API_BASE 覆盖：
//   VITE_API_BASE=http://127.0.0.1:8021 npm run dev
const API_URL = (import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000') + '/v1/chat'

// 消费 SSE 流：把二进制流按 \n\n 切分成事件，逐条回调增量
// 这是 0.2 课手写解析在浏览器端的"同一件事"：fetch 只给字节，切分得自己来
async function consumeSSE(response, onDelta) {
  if (!response.body) {
    throw new Error('当前浏览器不支持流式读取（ReadableStream）')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) throw new Error("流中断，未收到结束标记")
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, '\n')

      let sep
      while ((sep = buffer.indexOf('\n\n')) !== -1) {
        const event = buffer.slice(0, sep)
        buffer = buffer.slice(sep + 2)
        for (const line of event.split('\n')) {
          if (!line.startsWith('data: ')) continue
          const data = line.slice(6).trim()
          if (data === '[DONE]') return
          const chunk = JSON.parse(data)
          onDelta({
            reasoning: chunk.choices?.[0]?.delta?.reasoning_content ?? '',
            content: chunk.choices?.[0]?.delta?.content ?? '',
          })
        }
      }
    }
  } finally {
    reader.releaseLock()
  }
}

export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [error, setError] = useState('')
  const [useStream, setUseStream] = useState(true)
  const abortRef = useRef(null)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleSend(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || abortRef.current) return

    // 接口契约：history 里只传 role + content（不含 reasoning 等展示字段）
    const history = messages
      .map(({ role, content }) => ({ role, content }))
      .filter((m) => m.content !== '')
      .concat([{ role: 'user', content: text }])

    setMessages((previous) => [
      ...previous, { role: 'user', content: text }, { role: 'assistant', content: '', reasoning: '' },
    ])
    setInput('')
    setError('')

    const controller = new AbortController()
    abortRef.current = controller
    setStreaming(true)

    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: history, stream: useStream, temperature: 0.7, max_tokens: 1024 }),
        signal: controller.signal,
      })
      if (!response.ok) {
        // 后端约定：错误也是 JSON。非 2xx 不硬解析，先给用户看状态码
        const detail = await response.text()
        throw new Error(`HTTP ${response.status}：${detail.slice(0, 200)}`)
      }
      function updateAnswer({ content, reasoning = '', usage }) {
        setMessages((prev) => {
          const next = [...prev]
          const last = next[next.length - 1]
          next[next.length - 1] = {
            ...last, reasoning: last.reasoning + reasoning, content: last.content + content,
            usage: usage ?? last.usage,
          }
          return next
        })
      }
      if (useStream) {
        await consumeSSE(response, updateAnswer)
      } else {
        const result = await response.json()
        const message = result.choices?.[0]?.message
        updateAnswer({
          content: message?.content ?? '', reasoning: message?.reasoning_content ?? '', usage: result.usage,
        })
      }
    } catch (err) {
      if (controller.signal.aborted) {
        setError('已停止生成')
      } else {
        setError(`请求失败：${err.message}`)
      }
    } finally {
      abortRef.current = null
      setStreaming(false)
    }
  }

  function handleStop() {
    abortRef.current?.abort()
  }

  function handleClear() {
    if (streaming) return
    setMessages([])
    setError('')
  }

  return (
    <div className="app">
      <header className="header">
        <h1>AI 聊天 · 0.4 课</h1>
        <span className="badge">POST /v1/chat · {useStream ? 'SSE' : 'JSON'}</span>
      </header>

      <main className="chat">
        {messages.length === 0 && (
          <div className="empty">
            先启动后端（server.py），再开始聊天
            <br />
            前端：React + fetch + ReadableStream
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="role">{m.role === 'user' ? '你' : 'AI'}</div>
            {m.reasoning && <div className="reasoning">🤔 思考中：{m.reasoning}</div>}
            <div className="bubble">
              {m.content || (streaming && i === messages.length - 1 ? '…' : '')}
            </div>
            {m.usage && <small>Token 用量：{m.usage.total_tokens ?? '未知'}</small>}
          </div>
        ))}
        <div ref={bottomRef} />
      </main>

      {error && <div className="error">{error}</div>}

      <form className="inputbar" onSubmit={handleSend}>
        <label>
          <input type="checkbox" checked={useStream} disabled={streaming}
            onChange={(event) => setUseStream(event.target.checked)} /> 流式输出
        </label>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="输入消息，Enter 发送"
          disabled={streaming}
          autoFocus
        />
        {streaming ? (
          <button type="button" className="stop" onClick={handleStop}>
            停止
          </button>
        ) : (
          <button type="submit">发送</button>
        )}
        <button type="button" className="ghost" onClick={handleClear} disabled={streaming}>
          清空
        </button>
      </form>
    </div>
  )
}
