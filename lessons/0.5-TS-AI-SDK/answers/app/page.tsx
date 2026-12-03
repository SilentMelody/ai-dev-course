"use client";

import { useChat } from "@ai-sdk/react";
import {
  DefaultChatTransport,
  getToolName,
  isToolUIPart,
  type ToolUIPart,
  type UITools,
} from "ai";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import {
  collectTrace,
  type LessonUIMessage,
  type TraceEvent,
} from "@/lib/types";

const SUGGESTIONS = [
  "第一周和第二周的图书借阅量分别是多少？相差多少？",
  "第二周比第一周多借了多少本？",
  "对比 week2 和 week1，并解释你的计算过程。",
];

const TYPE_LABEL: Record<TraceEvent["type"], string> = {
  tool: "工具调用",
  finish: "结束",
  limit: "步数上限",
};

/** 把任意值格式化成可读文本；工具参数/结果都走这里。 */
function pretty(value: unknown): string {
  if (value === undefined) return "—";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

export default function ChatPage() {
  const [input, setInput] = useState("");
  const [stopped, setStopped] = useState(false);

  // 必须 useMemo：transport 每次 render 都 new 的话会打断正在进行的请求。
  const transport = useMemo(
    () => new DefaultChatTransport<LessonUIMessage>({ api: "/api/chat" }),
    [],
  );

  const { messages, sendMessage, status, stop, error, clearError } =
    useChat<LessonUIMessage>({ transport });

  const busy = status === "submitted" || status === "streaming";
  const rounds = useMemo(() => {
    let round = 0;
    return messages.flatMap((message) => {
      if (message.role === "user") round += 1;
      const events = collectTrace([message]);
      if (!events.length) return [];
      const steps = new Map<number, TraceEvent[]>();
      for (const event of events) {
        const group = steps.get(event.step) ?? [];
        group.push(event);
        steps.set(event.step, group);
      }
      return [{ id: message.id, round, steps, count: events.length }];
    });
  }, [messages]);
  const eventCount = rounds.reduce((total, round) => total + round.count, 0);

  const messagesRef = useRef<HTMLDivElement>(null);
  const traceRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // 新消息/新 chunk 到达时贴到底部，保持「最新内容可见」。
  useEffect(() => {
    const el = messagesRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, status]);

  useEffect(() => {
    const el = traceRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [eventCount]);

  function send(text: string) {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setInput("");
    setStopped(false);
    clearError();
    void sendMessage({ text: trimmed });
    inputRef.current?.focus();
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    send(input);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // 输入法正在组词时回车不能当发送，否则中文打字会误触。
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send(input);
    }
  }

  const hint =
    status === "submitted"
      ? "已提交，等待模型响应…"
      : status === "streaming"
        ? "正在生成，点「停止」会中断上游请求"
        : status === "error"
          ? "请求失败，检查错误提示后重试"
          : stopped
            ? "已停止生成"
            : "Enter 发送 · Shift + Enter 换行";

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">TS</div>
          <div>
            <h1>TypeScript AI SDK 实验室</h1>
            <p>第 0.5 课 · 同一套 SSE / tool calling / trace，换 TS 全栈实现</p>
          </div>
        </div>
        <div className="badges">
          <span className="badge">Next.js 15</span>
          <span className="badge">AI SDK 5</span>
          <span className="badge accent">DeepSeek</span>
          <span className="badge">Node runtime</span>
        </div>
      </header>

      <div className="workspace">
        <section className="panel chat-panel">
          <div className="panel-head">
            <div className="panel-title">
              <span className={`live-dot ${busy ? "busy" : ""}`} />
              对话
            </div>
            <span className="panel-meta">
              useChat · {messages.length} messages
            </span>
          </div>

          <div className="messages" ref={messagesRef}>
            {messages.length === 0 ? (
              <div className="empty">
                <div className="empty-icon">⌘</div>
                <h2>问一个需要查数据的问题</h2>
                <p>
                  模型不会直接编数字：它会先调用 <code>week_records</code> 查借阅量，
                  需要比较时再调用 <code>difference</code>。右边会同步出现轨迹。
                </p>
                <div className="suggestions">
                  {SUGGESTIONS.map((text) => (
                    <button
                      key={text}
                      type="button"
                      className="suggestion"
                      disabled={busy}
                      onClick={() => send(text)}
                    >
                      {text}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((message, messageIndex) => (
                <article
                  key={message.id}
                  className={`msg ${message.role}`}
                >
                  <div className="avatar">
                    {message.role === "user" ? "你" : "AI"}
                  </div>
                  <div className="bubble">
                    {message.parts.map((part, index) => {
                      if (part.type === "text") {
                        return (
                          <p key={`${message.id}-text-${index}`} className="text-part">
                            {part.text}
                          </p>
                        );
                      }

                      if (isToolUIPart(part)) {
                        return (
                          <ToolCard
                            key={`${message.id}-tool-${index}`}
                            part={part}
                          />
                        );
                      }

                      // data-trace 只进右侧轨迹面板；reasoning 不直接展示给用户。
                      return null;
                    })}

                    {message.role === "assistant" &&
                    busy &&
                    messageIndex === messages.length - 1 &&
                    !hasVisiblePart(message) ? (
                      <span className="typing" aria-label="正在思考">
                        <i />
                        <i />
                        <i />
                      </span>
                    ) : null}
                  </div>
                </article>
              ))
            )}

            {busy && messages.at(-1)?.role === "user" ? (
              <div className="msg assistant">
                <div className="avatar">AI</div>
                <div className="bubble" aria-label="正在思考">
                  <span className="typing">
                    <i />
                    <i />
                    <i />
                  </span>
                </div>
              </div>
            ) : null}
          </div>

          {error && !(stopped && error.name === "AbortError") ? (
            <div className="error-bar" role="alert">
              <p>
                请求失败：{error.message}
                <br />
                若是 500，请检查 web/.env.local 和 dev server 终端日志。
              </p>
              <button type="button" onClick={() => clearError()}>
                清除
              </button>
            </div>
          ) : null}

          <form className="composer" onSubmit={handleSubmit}>
            <textarea
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="例如：第一周和第二周的借阅量相差多少？"
              aria-label="输入消息"
              rows={3}
            />
            <div className="composer-foot">
              <span className="hint">{hint}</span>
              <div className="actions">
                {busy ? (
                  <button
                    type="button"
                    className="btn danger"
                    onClick={() => {
                      setStopped(true);
                      void stop();
                    }}
                  >
                    停止
                  </button>
                ) : (
                  <button
                    type="submit"
                    className="btn primary"
                    disabled={!input.trim()}
                  >
                    发送
                  </button>
                )}
              </div>
            </div>
          </form>
        </section>

        <aside className="panel trace-panel">
          <div className="panel-head">
            <div className="panel-title">轨迹 trace</div>
            <span className="panel-meta">{eventCount} events</span>
          </div>

          <div className="trace-body" ref={traceRef}>
            {eventCount === 0 ? (
              <div className="trace-empty">
                <span>还没有事件。</span>
                <span>
                  发一条消息后，服务端会在每个 step 结束时推一条{" "}
                  <code>data-trace</code>。
                </span>
              </div>
            ) : (
              <div className="timeline">
                {rounds.map(({ id, round, steps }) => (
                  <section key={id} aria-label={`第 ${round} 轮`}>
                    <h3>第 {round} 轮</h3>
                    {Array.from(steps, ([step, events]) => (
                      <div key={step} className="trace-card">
                        <h4 className="trace-step">Step {step}</h4>
                        <ol>
                          {events.map((event, index) => (
                            <li key={index} className={`trace-item ${event.status}`}>
                              <div className="trace-head">
                                <strong>
                                  {event.type === "finish" ? "✓ " : event.type === "limit" ? "■ " : ""}
                                  {TYPE_LABEL[event.type]}{event.tool ? ` · ${event.tool}` : ""}
                                </strong>
                                <span className={`pill ${event.status}`}>{event.status}</span>
                              </div>
                              {event.args ? (
                                <details><summary>参数</summary><pre className="trace-args">{pretty(event.args)}</pre></details>
                              ) : null}
                              {event.observation ? (
                                <details open={event.status === "error"}>
                                  <summary>观察结果</summary>
                                  <pre className={`trace-obs ${event.status === "error" ? "error" : ""}`}>
                                    {pretty(event.observation)}
                                  </pre>
                                </details>
                              ) : null}
                              {event.answer ? <p className="trace-answer">{event.answer}</p> : null}
                            </li>
                          ))}
                        </ol>
                      </div>
                    ))}
                  </section>
                ))}
              </div>
            )}
          </div>

          <div className="panel-foot">
            密钥只在 Route Handler 中读取 · 前端永远拿不到 API key
          </div>
        </aside>
      </div>
    </main>
  );
}

function hasVisiblePart(message: LessonUIMessage): boolean {
  return message.parts.some((part) => {
    if (part.type === "text") return part.text.trim().length > 0;
    return isToolUIPart(part);
  });
}

function ToolCard({ part }: { part: ToolUIPart<UITools> }) {
  const name = getToolName(part);
  const state = part.state;

  const tone =
    state === "output-error" ? "error" : state === "output-available" ? "ok" : "running";
  const label = tone === "running" ? "running" : tone === "ok" ? "ok" : "error";

  return (
    <div className={`tool-card ${tone}`}>
      <div className="tool-card-head">
        <span className="tool-icon">⚙</span>
        <code>{name}</code>
        <span className={`pill ${tone}`}>{label}</span>
      </div>

      <div className="tool-row">
        <span>参数</span>
        <pre>{pretty(part.input)}</pre>
      </div>

      {state === "output-available" ? (
        <div className="tool-row">
          <span>结果</span>
          <pre>{pretty(part.output)}</pre>
        </div>
      ) : null}

      {state === "output-error" ? (
        <div className="tool-row">
          <span>错误</span>
          <pre className="error-text">{part.errorText}</pre>
        </div>
      ) : null}
    </div>
  );
}
