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

async function requestDeepSeek(apiKey, messages, maxTokens, signal) {
  const timeout = AbortSignal.timeout(45_000);
  let response;
  let raw;
  try {
    response = await fetch(deepseekEndpoint, {
      method: "POST",
      headers: { Authorization: "Bearer " + apiKey, "Content-Type": "application/json" },
      credentials: "omit",
      redirect: "error",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      body: JSON.stringify({
        model: deepseekModel,
        messages,
        max_tokens: maxTokens,
        thinking: { type: "disabled" },
        stream: false,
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

  if (!response.ok || body?.error) {
    const message = body?.error?.message;
    const detail =
      typeof message === "string" ? " · " + message.replaceAll(apiKey, "••••").slice(0, 500) : "";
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
      <p class="field-hint">测试会向 DeepSeek 发起一次模型请求。保存后，Key 仅存在当前浏览器中，不会上传到服务器。</p>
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

  function refreshSavedStatus() {
    const stored = Boolean(readDeepSeekKey());
    remove.hidden = !stored;
    if (!stored || !entry.firstElementChild) resetDraft();
    report(stored ? "已有测试通过的 Key，可用于模型批阅。" : "尚未配置 API Key。", stored ? "ok" : "");
  }

  form.addEventListener("key-storage-change", refreshSavedStatus);
  refreshSavedStatus();

  form.onsubmit = async (event) => {
    event.preventDefault();
    if (test.disabled) return;
    const candidate = input?.value.trim() || "";
    verified = "";
    saveButton.disabled = true;
    if (!/^[\x21-\x7e]+$/.test(candidate)) {
      report("请输入完整的 DeepSeek API Key。", "retry");
      beginEntry();
      return;
    }

    const request = new AbortController();
    testRequest = request;
    input.disabled = test.disabled = true;
    report("正在调用 DeepSeek 测试连接…");
    try {
      await requestDeepSeek(candidate, [{ role: "user", content: "请只回复 OK。" }], 32, request.signal);
      if (testRequest !== request) return;
      verified = candidate;
      saveButton.disabled = input.value.trim() !== verified;
      report("测试成功，可以保存。", "ok");
    } catch (error) {
      if (testRequest === request) report(error.message, "retry");
    } finally {
      if (testRequest === request) {
        testRequest = null;
        input.disabled = test.disabled = false;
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
    remove.hidden = false;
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
    remove.hidden = true;
    report("已移除保存的 API Key。");
    enter.focus();
  };
}

window.addEventListener("storage", (event) => {
  if (event.key === deepseekCacheKey || event.key === null) {
    document.getElementById("deepseek-form")?.dispatchEvent(new Event("key-storage-change"));
  }
});
