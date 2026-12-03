import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import {
  convertToModelMessages,
  createUIMessageStream,
  createUIMessageStreamResponse,
  stepCountIs,
  streamText,
  tool,
  type ToolSet,
} from "ai";
import { z } from "zod";
import type { LessonUIMessage, ToolObservation, TraceEvent } from "@/lib/types";

/**
 * 第 0.5 课 · Route Handler：浏览器只和这里说话，密钥只存在于服务端。
 *
 * 路由约定（AI SDK 的 UI Message Stream）：
 *   POST /api/chat
 *   body: { messages: UIMessage[] }
 *   响应: text/event-stream，里面是 AI SDK 的 UI message chunks，
 *        其中夹带我们自定义的 `data-trace` part（见下方说明）。
 */

// 用 Node runtime：DeepSeek 的流式响应在 Node 下最稳。
// Edge runtime 也能跑，但可用的 Node API、超时限制不同，见 README「常见坑」。
export const runtime = "nodejs";

// 单次请求最长 60 秒（Vercel 等平台会读这个导出；本地 dev 不限制）。
export const maxDuration = 60;

/** Agent 循环的预算：最多 5 个「模型 → 工具 → 模型」的 step。 */
const MAX_STEPS = 5;

const SYSTEM_PROMPT = `你是图书借阅数据助手，回答必须基于工具返回的数据，不要编造数字。

规则：
1. 用户问某一周的借阅量时，调用 week_records。
2. 用户问所选周次的总借阅量时，调用 borrow_total，weeks 传入相应的周次。
3. 用户问两周相差多少时，先分别查两周，再调用 difference 计算差值。
4. 工具返回错误时，如实告诉用户哪一步失败了，不要猜一个数字。
5. 回答用简洁的中文，最后给出结论。`;

// 密钥只在服务端读取。变量名故意不带 NEXT_PUBLIC_ 前缀：
// 带这个前缀的变量会被 Next.js 内联进浏览器 bundle。
const deepseek = createOpenAICompatible({
  name: "deepseek",
  baseURL: process.env.DEEPSEEK_BASE_URL ?? "https://api.deepseek.com",
  apiKey: process.env.DEEPSEEK_API_KEY ?? "",
});

const model = deepseek(process.env.DEEPSEEK_MODEL ?? "deepseek-chat");

const RECORDS: Record<"week1" | "week2", number> = {
  week1: 12,
  week2: 15,
};

/**
 * 工具的 schema 用 zod 定义，AI SDK 会自动转成 JSON Schema 发给模型。
 * inputSchema 会同时用于「模型参数校验」和「TypeScript 类型推导」，
 * execute 的参数类型不需要手写。
 */
const tools = {
  week_records: tool({
    description: "查询某一周的图书借阅量。只支持 week1、week2 两周。",
    inputSchema: z.object({
      week: z.enum(["week1", "week2"]).describe("要查询的周次"),
    }),
    execute: async ({ week }) => ({ week, borrowed: RECORDS[week] }),
  }),
  borrow_total: tool({
    description: "查询选定周次的总借阅量，重复周次只计算一次。",
    inputSchema: z.object({ weeks: z.array(z.enum(["week1", "week2"])) }),
    execute: async ({ weeks }) => {
      const selected = [...new Set(weeks)];
      if (selected.length === 0) throw new Error("empty_weeks：至少指定一周。");
      return { weeks: selected, total: selected.reduce((sum, week) => sum + RECORDS[week], 0) };
    },
  }),
  difference: tool({
    description: "计算两个整数之差（a - b）。比较两周借阅量时使用。",
    inputSchema: z.object({
      a: z.number().int().describe("被减数"),
      b: z.number().int().describe("减数"),
    }),
    execute: async ({ a, b }) => ({ a, b, difference: a - b }),
  }),
} satisfies ToolSet;

function errorText(error: unknown): string {
  if (error instanceof Error) return error.message.slice(0, 300);
  if (typeof error === "string") return error.slice(0, 300);
  try {
    return JSON.stringify(error).slice(0, 300);
  } catch {
    return "未知错误";
  }
}

export async function POST(req: Request) {
  // 1. 密钥缺失时给出明确错误。这里返回普通 JSON，前端会显示在错误条里。
  if (!process.env.DEEPSEEK_API_KEY) {
    return Response.json(
      {
        error:
          "服务端缺少 DEEPSEEK_API_KEY。请在 web/.env.local 中配置，然后重启 dev server。",
      },
      { status: 500 },
    );
  }

  // 2. 校验请求体。messages 是 useChat 发来的 UIMessage 数组。
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "请求体不是合法 JSON。" }, { status: 400 });
  }

  const messages = (body as { messages?: unknown } | null)?.messages;
  if (!Array.isArray(messages) || messages.length === 0) {
    return Response.json(
      { error: "请求体缺少非空的 messages 数组。" },
      { status: 400 },
    );
  }

  const uiMessages = messages as LessonUIMessage[];

  /**
   * 为什么 trace 不用 response header 返回？
   *
   * HTTP header 必须在响应体开始前一次性发出，而 trace 要等工具执行完才产生；
   * 等 trace 齐了再发 header，就等于放弃流式。所以这里用 AI SDK 的自定义
   * data part：每个 step 结束时 writer.write 一条 `data-trace`，前端边收边渲染。
   * 注意：data part 只用于前端展示，convertToModelMessages 不会把它塞回模型上下文。
   */
  const traceStream = createUIMessageStream<LessonUIMessage>({
    originalMessages: uiMessages,
    execute: async ({ writer }) => {
      let step = 0;

      const result = streamText({
        model,
        system: SYSTEM_PROMPT,
        messages: convertToModelMessages(uiMessages),
        tools,
        temperature: 0,
        // AI SDK 5 移除了 maxSteps，等价写法是 stopWhen: stepCountIs(5)：
        // 最多 5 个 step，到上限后停止，不再多调一次模型。
        stopWhen: stepCountIs(MAX_STEPS),
        // 用户点「停止」→ fetch 断开 → Next.js 触发 req.signal → 上游请求取消。
        abortSignal: req.signal,
        onStepFinish: (stepResult) => {
          step += 1;

          // 3. 把这一步的每个工具调用写成一条 trace 事件。
          //    成功结果在 toolResults 里；抛错/参数校验失败在 content 的 tool-error 里。
          for (const call of stepResult.toolCalls) {
            const resultPart = stepResult.toolResults.find(
              (item) => item.toolCallId === call.toolCallId,
            );
            const errorPart = stepResult.content.find(
              (part) =>
                part.type === "tool-error" &&
                part.toolCallId === call.toolCallId,
            );
            // .find 不会自动把整个 stepResult.content 收窄成 tool-error，
            // 这里显式判一次类型，后面的 error 字段才可用。
            const toolError = errorPart?.type === "tool-error" ? errorPart : undefined;

            const observation: ToolObservation = toolError
              ? {
                  ok: false,
                  error: "tool_error",
                  message: errorText(toolError.error),
                  retryable: false,
                }
              : resultPart
                ? { ok: true, result: resultPart.output }
                : {
                    ok: false,
                    error: "missing_result",
                    message: "工具没有返回结果，也没有抛错。",
                    retryable: true,
                  };

            const args: Record<string, unknown> =
              call.input !== null &&
              typeof call.input === "object" &&
              !Array.isArray(call.input)
                ? (call.input as Record<string, unknown>)
                : { _raw: String(call.input) };

            const event: TraceEvent = {
              step,
              type: "tool",
              tool: call.toolName,
              args,
              status: observation.ok ? "ok" : "error",
              observation,
            };

            writer.write({ type: "data-trace", data: event });
          }

          // 4. 结束条件：非 tool-calls 表示模型给出了最终回答。
          if (stepResult.finishReason !== "tool-calls") {
            const finish: TraceEvent = {
              step,
              type: "finish",
              status: stepResult.finishReason === "error" ? "error" : "ok",
              answer: stepResult.text,
            };
            writer.write({ type: "data-trace", data: finish });
            return;
          }

          // 5. 预算耗尽：最后一步仍然是 tool-calls，说明没有得出最终答案。
          //    不要编一个答案，明确返回 limit，交给前端提示用户。
          if (step >= MAX_STEPS) {
            const limit: TraceEvent = {
              step,
              type: "limit",
              status: "error",
              observation: {
                ok: false,
                error: "step_limit",
                message: `达到最大步数 ${MAX_STEPS}，仍未得到最终答案。`,
                retryable: false,
              },
            };
            writer.write({ type: "data-trace", data: limit });
          }
        },
      });

      // 把 streamText 产出的 UI message chunks 合并进自定义流。
      // data-trace 和 text/tool parts 会按实际发生顺序交错到达浏览器。
      writer.merge(result.toUIMessageStream());
    },
    onError: (error) => {
      // onError 的返回值会作为错误 part 发给前端；服务端日志保留完整错误。
      if (req.signal.aborted) return "已停止生成";
      console.error("[api/chat] 流式生成失败：", error);
      return `模型调用失败：${errorText(error)}`;
    },
  });

  return createUIMessageStreamResponse({ stream: traceStream });
}
