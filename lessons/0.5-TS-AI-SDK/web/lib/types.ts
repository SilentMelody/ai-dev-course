import type { UIMessage } from "ai";

/**
 * 轨迹事件的类型定义。
 *
 * 字段刻意与 Python 版对齐（见 lessons/4.2-ReAct模式/examples/react_agent.py）：
 * - 只放白名单字段，绝不放模型原文推理（reasoning_content）；
 * - tool 事件用 status 表示工具执行结果；
 * - observation 里放结构化结果或结构化错误，方便前端渲染和审计。
 */
export type TraceStatus = "ok" | "error";

/** 工具观察结果，结构对齐 Python 版的 {"ok": true, "result": ...} / {"ok": false, ...} */
export type ToolObservation =
  | { ok: true; result: unknown }
  | { ok: false; error: string; message: string; retryable?: boolean };

export interface TraceEvent {
  /** 第几个模型 step，从 1 开始。同一步可能有多条工具事件。 */
  step: number;
  type: "tool" | "finish" | "limit";
  /** 仅 type === "tool" 时存在。 */
  tool?: string;
  /** 仅 type === "tool" 时存在。 */
  args?: Record<string, unknown>;
  /**
   * 工具事件：ok / error。
   * limit 事件：Python 4.2 里用 "limit" 表示预算耗尽，本课为贴合前端三态，
   * 统一收敛为 "error"（type 仍然是 "limit"，前端能区分）。
   */
  status: TraceStatus;
  /** 仅 type === "tool" 时存在。 */
  observation?: ToolObservation;
  /** 仅 finish 事件存在，对齐 Python 版的 answer 字段。 */
  answer?: string;
}

/**
 * 服务端通过 AI SDK 的自定义 data part 推回前端的轨迹。
 * key 叫 trace，所以流里的 part.type 是 "data-trace"。
 */
export type LessonDataParts = {
  trace: TraceEvent;
};

/** 本课前后端共享的 UIMessage 类型：有 data part，没有 metadata。 */
export type LessonUIMessage = UIMessage<never, LessonDataParts>;

/**
 * 从消息 parts 中按到达顺序收集轨迹事件。
 * 除了 data-trace，其他 part（文本、工具调用卡片）都不参与轨迹面板。
 */
export function collectTrace(messages: LessonUIMessage[]): TraceEvent[] {
  const events: TraceEvent[] = [];
  for (const message of messages) {
    for (const part of message.parts) {
      if (part.type === "data-trace") {
        events.push(part.data);
      }
    }
  }
  return events;
}
