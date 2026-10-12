import { useEffect, useRef, useState } from 'react'

// 练习版后端地址：exercise/server.py 默认监听 8001 端口。
// 换端口时用 VITE_API_BASE 覆盖：VITE_API_BASE=http://127.0.0.1:xxxx npm run dev
const API_URL = (import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8001') + '/v1/chat'

// 消费 SSE 流：把二进制流按 \n\n 切分成事件，逐条回调增量
async function consumeSSE(response, onDelta) {
  if (!response.body) {
    throw new Error('当前浏览器不支持流式读取（ReadableStream）')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')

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
}

export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [isStream, setIsStream] = useState(true)
  const [error, setError] = useState('')
  const [isStopped, setIsStopped] = useState(false)
  const controller = useRef(null)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleSend(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || streaming) return

    const history = messages
      .map(({ role, content }) => ({ role, content }))
      .filter((m) => m.content !== '')
      .concat([{ role: 'user', content: text }])

    setMessages([...history, { role: 'assistant', content: '', reasoning: '' }])
    setInput('')
    setError('')

    // TODO 题 3：实现"停止生成"按钮。
    // 1) 在 handleSend 里创建 AbortController，把 signal 传给 fetch
    // 2) 点击"停止"时调用 controller.abort()（需要 useRef 保存，让按钮和 fetch 共享）
    // 3) catch 里判断 err.name === 'AbortError'，提示"已停止生成"
    // 参考 examples/frontend/src/App.jsx 的完整实现。
    setStreaming(true)
    controller.current = new AbortController()
    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: history, stream: isStream, temperature: 0.7, max_tokens: 1024 }),
        // TODO 题 3：在这里加 signal: controller.signal
        signal: controller.current?.signal,
      })
      if (!response.ok) {
        const detail = await response.text()
        throw new Error(`HTTP ${response.status}：${detail.slice(0, 200)}`)
      }
      if (isStream) {
        await consumeSSE(response, ({ reasoning, content }) => {
          setMessages((prev) => {
            const next = [...prev]
            const last = next[next.length - 1]
            next[next.length - 1] = {
              ...last,
              reasoning: last.reasoning + reasoning,
              content: last.content + content,
            }
            return next
          })
        })
      } else {
        const data = await response.json()
        setMessages((prev) => {
          const next = [...prev]
          const last = next[next.length - 1]
          next[next.length - 1] = {
            ...last,
            content: last.content + data.choices[0].message.content,
          }
          return next
        })
      }
    } catch (err) {
      // TODO 题 3：先判断 AbortError，再走通用错误提示
      if (err.name === 'AbortError') {
        setError('已停止生成')
      } else {
        setError(`请求失败：${err.message}`)
      }
    } finally {
      setStreaming(false)
    }
  }

  function handleClear() {
    if (streaming) return
    setMessages([])
    setError('')
  }

  function handleStop() {
    if (!streaming) return
    controller.current.abort()
    setIsStopped(true)
  }

  function handleStreamChange(e) {
    setIsStream(e.target.checked)
  }

  return (
    <div className="app">
      <header className="header">
        <h1>AI 聊天 · 0.4 课练习</h1>
        <span className="badge">POST /v1/chat · SSE</span>
      </header>

      <main className="chat">
        {messages.length === 0 && (
          <div className="empty">
            先启动练习后端（exercise/server.py），再开始聊天
            <br />
            TODO：题 3 停止按钮 · 题 4 流式/非流式对比
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="role">{m.role === 'user' ? '你' : 'AI'}</div>
            {m.reasoning && <div className="reasoning">🤔 思考中：{m.reasoning}</div>}
            <div className="bubble">
              {m.content || (streaming && i === messages.length - 1 ? '…' : '')}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </main>

      {error && <div className="error">{error}</div>}

      <form className="inputbar" onSubmit={handleSend}>
        {/* TODO 题 4（选做）：加一个"流式/非流式"切换。
            stream=false 时后端返回普通 JSON（完整 content + usage 字段），
            对比首字延迟、打字机效果、能否中途停止。 */}
        <div><input type="checkbox" checked={isStream} onChange={handleStreamChange} /> 流式</div>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="输入消息，Enter 发送"
          disabled={streaming}
          autoFocus
        />
        {streaming ? (
          // TODO 题 3：把这里的禁用按钮换成"停止"按钮，点击触发 abort()
          <button type="button" onClick={handleStop}>
            停止生成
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
