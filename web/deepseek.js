"use strict";

const deepseekCacheKey = "xuejing.deepseek.key.v1";
const deepseekEndpoint = "https://api.deepseek.com/v1/chat/completions";
const deepseekModel = "deepseek-v4-flash";

function readDeepSeekKey() {
  try {
    return localStorage.getItem(deepseekCacheKey) || "";
  } catch {
    return "";
  }
}

async function hasDefaultDeepSeekKey() {
  if (location.protocol === "file:") return false;
  try {
    const response = await fetch("/api/deepseek/config", {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });
    return response.ok && (await response.json()).configured === true;
  } catch {
    return false;
  }
}

class DeepSeekKeyMissingError extends Error {
  constructor() {
    super("请先配置 API Key");
  }
}

async function requestDeepSeek(apiKey, messages, maxTokens, signal) {
  if (!apiKey && location.protocol === "file:") throw new DeepSeekKeyMissingError();
  const timeout = AbortSignal.timeout(45_000);
  let response;
  let raw;
  try {
    response = await fetch(apiKey ? deepseekEndpoint : "/api/deepseek/completions", {
      method: "POST",
      headers: apiKey
        ? { Authorization: "Bearer " + apiKey, "Content-Type": "application/json" }
        : { "Content-Type": "application/json" },
      credentials: "omit",
      redirect: "error",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      body: JSON.stringify({
        messages,
        max_tokens: maxTokens,
        ...(apiKey ? { model: deepseekModel, thinking: { type: "disabled" }, stream: false } : {}),
      }),
    });
    raw = await response.text();
  } catch (error) {
    if (error.name === "TimeoutError" || error.name === "AbortError") {
      throw new Error("DeepSeek 请求超时，请重试。");
    }
    throw new Error("无法连接 DeepSeek，请检查网络后重试。");
  }

  let body;
  try {
    body = JSON.parse(raw);
  } catch {}

  if (!apiKey && (response.status === 404 || response.status === 501 || body?.error?.code === "missing_key")) {
    throw new DeepSeekKeyMissingError();
  }

  if (!response.ok || body?.error) {
    const message = body?.error?.message;
    const detail =
      typeof message === "string" ? " · " + (apiKey ? message.replaceAll(apiKey, "••••") : message).slice(0, 500) : "";
    throw new Error("DeepSeek 请求失败（HTTP " + response.status + "）" + detail);
  }

  const choice = body?.choices?.[0];
  const content = choice?.message?.content;
  if (typeof content !== "string" || !content.trim()) {
    throw new Error("DeepSeek 没有返回可用的文本，请重试。");
  }
  return { text: content.trim(), truncated: choice.finish_reason === "length" };
}

function apiKeys(lessonId, anchor) {
  shell("api-keys", -1, "API Keys");
  const returnUrl = byId(lessonId)
    ? lessonUrl(lessonId) + "/code" + (isPracticeAnchor(anchor) ? "/" + anchor : "")
    : "";
  $("#main").innerHTML = `
    <div class="page-title"><h1>API Keys</h1><p>配置 DeepSeek，开启原课练习的模型批阅。</p></div>
    <form id="deepseek-form" class="panel api-panel" autocomplete="off">
      <h2>DeepSeek</h2>
      <div class="study-field" id="deepseek-key-label">API Key</div>
      <div id="deepseek-entry"></div>
      <p class="field-hint">手动保存的 Key 优先使用。未保存时，课程服务器读取项目 .env 中的 Key。</p>
      <p id="key-config-status" class="field-hint" aria-live="polite"></p>
      <div class="study-actions">
        <button id="test-key" class="outline" type="submit">测试连接</button>
        <button id="save-key" class="primary" type="button" disabled>保存</button>
        <button id="remove-key" class="outline" type="button" hidden>移除已保存的 Key</button>
      </div>
      <div id="key-status" aria-live="polite"></div>
    </form>
    ${returnUrl ? '<a class="back" href="' + returnUrl + '">← 返回示例与练习</a>' : ""}
  `;

  const form = $("#deepseek-form");
  const entry = $("#deepseek-entry");
  let input = null;
  const test = $("#test-key");
  const saveButton = $("#save-key");
  const remove = $("#remove-key");
  const status = $("#key-status");
  const configStatus = $("#key-config-status");
  let defaultConfigured = false;
  let verified = "";
  let testRequest = null;

  function report(text, tone = "") {
    status.className = "feedback " + tone;
    status.textContent = text;
    status.hidden = !text;
  }

  function beginEntry() {
    if (!input) {
      entry.innerHTML = `<input class="study-input" id="deepseek-key" type="password"
        aria-labelledby="deepseek-key-label" placeholder="输入 DeepSeek API Key"
        autocomplete="new-password" autocapitalize="off" spellcheck="false" maxlength="256" />`;
      input = entry.firstElementChild;
      input.oninput = () => {
        verified = "";
        saveButton.disabled = true;
        report("");
      };
    }
    input.focus();
  }

  function resetDraft() {
    testRequest?.abort();
    testRequest = null;
    input = null;
    verified = "";
    test.disabled = false;
    saveButton.disabled = true;
    // Wait for deliberate entry before creating a password field that a browser could fill.
    entry.innerHTML =
      '<button id="enter-deepseek-key" class="study-input key-entry" type="button">输入 DeepSeek API Key</button>';
    const enter = entry.firstElementChild;
    enter.onclick = beginEntry;
    return enter;
  }

  function renderConfigStatus() {
    const stored = Boolean(readDeepSeekKey());
    remove.hidden = !stored;
    configStatus.textContent = stored
      ? "当前使用浏览器保存的 Key。"
      : defaultConfigured
        ? "当前使用项目 .env 中的默认 Key。"
        : "尚未配置 API Key。";
  }

  async function refreshDefaultConfig() {
    defaultConfigured = await hasDefaultDeepSeekKey();
    renderConfigStatus();
  }

  resetDraft();
  renderConfigStatus();
  void refreshDefaultConfig();
  form.addEventListener("key-storage-change", () => {
    if (!readDeepSeekKey()) resetDraft();
    renderConfigStatus();
    void refreshDefaultConfig();
  });

  form.onsubmit = async (event) => {
    event.preventDefault();
    if (testRequest) return;
    const candidate = input?.value.trim() || "";
    verified = "";
    saveButton.disabled = true;
    if (candidate && !/^[\x21-\x7e]+$/.test(candidate)) {
      report("请输入完整的 DeepSeek API Key。", "retry");
      beginEntry();
      return;
    }

    const request = new AbortController();
    testRequest = request;
    test.disabled = true;
    entry.firstElementChild.disabled = true;
    report("正在调用 DeepSeek 测试连接…");
    try {
      await requestDeepSeek(candidate || readDeepSeekKey(), [{ role: "user", content: "请只回复 OK。" }], 32, request.signal);
      if (testRequest !== request) return;
      if (candidate) {
        verified = candidate;
        saveButton.disabled = input.value.trim() !== verified;
      }
      report(candidate ? "测试成功，可以保存。" : "当前 Key 连接成功。", "ok");
    } catch (error) {
      if (testRequest !== request) return;
      report(error.message, "retry");
      if (error instanceof DeepSeekKeyMissingError) beginEntry();
    } finally {
      if (testRequest === request) {
        testRequest = null;
        test.disabled = false;
        entry.firstElementChild.disabled = false;
      }
    }
  };

  saveButton.onclick = () => {
    if (!verified || input.value.trim() !== verified) return;
    try {
      localStorage.setItem(deepseekCacheKey, verified);
    } catch {
      report("浏览器无法保存 API Key，请检查存储权限和容量。", "retry");
      return;
    }
    resetDraft();
    renderConfigStatus();
    report("已保存 API Key，可以使用模型批阅。", "ok");
  };

  remove.onclick = () => {
    try {
      localStorage.removeItem(deepseekCacheKey);
      if (localStorage.getItem(deepseekCacheKey) !== null) throw new Error("Key still stored");
    } catch {
      report("浏览器无法移除 API Key。", "retry");
      return;
    }
    const enter = resetDraft();
    renderConfigStatus();
    void refreshDefaultConfig();
    report("已移除保存的 API Key。");
    enter.focus();
  };
}

window.addEventListener("storage", (event) => {
  if (event.key === deepseekCacheKey || event.key === null) {
    document.getElementById("deepseek-form")?.dispatchEvent(new Event("key-storage-change"));
  }
});
