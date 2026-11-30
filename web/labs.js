// Browser experiments use small local inputs so every result is reproducible offline.
function mountLab(id) {
  const host = document.querySelector("#lab");
  if (!host) return;
  const range = (label, min, max, value, step = 1) =>
    '<label class="range-label">' +
    label +
    ' <output></output><input type="range" min="' +
    min +
    '" max="' +
    max +
    '" value="' +
    value +
    '" step="' +
    step +
    '"></label>';
  function experiment(title, hint, controls, run) {
    host.innerHTML =
      '<div class="mini-label">' +
      icon("flask") +
      " 互动实验</div><h3>" +
      title +
      "</h3><p>" +
      hint +
      '</p><div class="controls">' +
      controls +
      '</div><div class="lab-result" aria-live="polite"></div>';
    const result = host.querySelector(".lab-result");
    function update() {
      host
        .querySelectorAll("input[type=range]")
        .forEach((el) => (el.previousElementSibling.textContent = el.value));
      run(result, host.querySelectorAll("input,select,textarea"));
    }
    host.addEventListener("input", update);
    update();
  }
  if (id === "0.1") {
    const key = Object.keys(window.sources).find((x) => x.endsWith("/examples/messages.json"));
    const messages = JSON.parse(window.sources[key]);
    experiment(
      "从消息列表中筛选角色",
      "切换角色，观察原课 messages.json 的五条消息经过列表推导式后还剩哪些。",
      "<label>筛选 role <select><option>user</option><option>assistant</option><option>system</option></select></label>",
      (out, [select]) => {
        const filtered = messages.filter((m) => m.role === select.value);
        out.innerHTML =
          '<code>[m for m in messages if m["role"] == "' +
          select.value +
          '"]</code><h4>匹配 ' +
          filtered.length +
          " / " +
          messages.length +
          " 条</h4>" +
          filtered.map((m) => "<p>" + esc(m.content) + "</p>").join("");
      },
    );
  } else if (["0.2", "2.2"].includes(id)) {
    const frames = [
      '{"delta":{"role":"assistant"}}',
      '{"delta":{"content":"你好"}}',
      '{"delta":{"content":"，"}}',
      '{"delta":{"content":"前端开发者！"}}',
      "[DONE]",
    ];
    experiment(
      "逐帧查看 SSE",
      "向右移动接收进度，对照原始事件与界面累积的正文。这里使用简化的 delta 对象。",
      range("已接收事件", 0, 5, 1),
      (out, [slider]) => {
        const seen = frames.slice(0, +slider.value);
        const body = seen
          .filter((f) => f !== "[DONE]")
          .map((f) => JSON.parse(f).delta.content || "")
          .join("");
        out.innerHTML =
          "<small>最近事件</small><pre>" +
          esc(seen.length ? "data: " + seen.at(-1) + "\n\n" : "等待事件") +
          "</pre><small>页面正文</small><p>" +
          esc(body || "尚无正文") +
          "</p><strong>" +
          (seen.includes("[DONE]") ? "已结束" : "等待后续事件") +
          "</strong>";
      },
    );
  } else if (id === "1.2") {
    experiment(
      "给同一组候选分数调温",
      "固定三个候选词的分数为 2、1、0。观察温度怎样改变 softmax 后的采样概率。",
      range("temperature", 0.2, 2, 1, 0.1),
      (out, [slider]) => {
        const weights = [2, 1, 0].map((x) => Math.exp(x / +slider.value)),
          sum = weights.reduce((a, b) => a + b);
        out.innerHTML = weights
          .map((x, i) => {
            const p = (100 * x) / sum;
            return (
              '<div class="bar-line"><span>' +
              ["晴天", "多云", "小雨"][i] +
              '</span><meter min="0" max="100" value="' +
              p +
              '"></meter><b>' +
              p.toFixed(1) +
              "%</b></div>"
            );
          })
          .join("");
      },
    );
  } else if (id === "1.1" || id === "2.4") {
    experiment(
      "按预算保留最近的完整轮次",
      "假设已扣除系统消息、本轮问题和输出预留。三轮历史从旧到新消耗 3、5、2 个教学用量单位。",
      range("历史可用预算", 0, 12, 7),
      (out, [slider]) => {
        let remaining = +slider.value,
          start = 3;
        const costs = [3, 5, 2];
        while (start > 0 && costs[start - 1] <= remaining) remaining -= costs[--start];
        out.innerHTML =
          costs
            .map(
              (v, i) =>
                '<span class="chip ' +
                (i >= start ? "keep" : "") +
                '">轮次 ' +
                (i + 1) +
                " · " +
                (i >= start ? "保留" : "裁剪") +
                "</span>",
            )
            .join("") +
          "<p>剩余 " +
          remaining +
          " 个单位。装不下的较早轮次整体移出模型输入。</p>";
      },
    );
  } else if (id === "3.2") {
    const sample = "退票可在发车前办理。改签后退票须重新计算手续费。费用按申请时间分档收取。";
    experiment(
      "在原文上移动切分窗口",
      "改变窗口大小与重叠量，比较块数、重复文字及一句规则是否被切断。",
      '<label>原文<textarea maxlength="400">' +
        sample +
        "</textarea></label>" +
        range("窗口字数", 6, 24, 12) +
        range("相邻重叠字数", 0, 5, 3),
      (out, [input, size, overlap]) => {
        const chars = Array.from(input.value),
          chunks = [];
        for (let i = 0; i < chars.length; i += size.value - overlap.value) {
          chunks.push(chars.slice(i, i + +size.value).join(""));
          if (i + +size.value >= chars.length) break;
        }
        out.innerHTML =
          "<strong>" +
          chunks.length +
          " 个文本块</strong>" +
          chunks.map((s, i) => "<p><small>#" + (i + 1) + "</small> " + esc(s) + "</p>").join("");
      },
    );
  } else if (id === "3.4") {
    experiment(
      "调节向检索结果放行的阈值",
      "对「怎样退票」的三个教学候选使用固定分数，观察进入上下文的内容。",
      range("最低相似度", 0, 1, 0.5, 0.01),
      (out, [slider]) => {
        const docs = [
          [0.81, "退票办理规则"],
          [0.62, "改签与退款说明"],
          [0.38, "车票购买须知"],
        ];
        out.innerHTML =
          docs
            .map(
              ([score, name]) =>
                '<p><span class="chip ' +
                (score >= slider.value ? "keep" : "") +
                '">' +
                (score >= slider.value ? "保留" : "过滤") +
                "</span> " +
                name +
                " · " +
                score +
                "</p>",
            )
            .join("") +
          (docs.every(([v]) => v < slider.value) ? "<b>候选为空，转入证据不足分支。</b>" : "");
      },
    );
  } else if (id === "3.7") {
    experiment(
      "移动正确片段的排名",
      "单个问题只有一个相关片段。调整它在前五名中的位置，看命中率与倒数排名如何响应。",
      range("相关片段名次", 1, 5, 3),
      (out, [slider]) => {
        const rank = +slider.value;
        out.innerHTML =
          "<p>Hit@1 = " +
          Number(rank === 1) +
          "　 Hit@3 = " +
          Number(rank <= 3) +
          "</p><strong>倒数排名 RR = 1 / " +
          rank +
          " ≈ " +
          (1 / rank).toFixed(2) +
          "</strong>";
      },
    );
  } else if (id === "4.4") {
    experiment(
      "为工具循环设置步数预算",
      "模拟任务依次需要查订单、查规则、核算金额。每次工具调用占用一步。",
      range("最多工具调用", 0, 5, 2),
      (out, [slider]) => {
        const budget = +slider.value;
        out.innerHTML =
          ["查订单", "查规则", "核算金额"]
            .map(
              (x, i) =>
                '<span class="chip ' +
                (i < budget ? "keep" : "") +
                '">' +
                x +
                " · " +
                (i < budget ? "完成" : "未执行") +
                "</span>",
            )
            .join("") +
          "<p>停止原因　<b>" +
          (budget >= 3 ? "任务完成" : "预算耗尽，仅返回已验证的部分结果") +
          "</b></p>";
      },
    );
  } else if (id === "5.3") {
    experiment(
      "对照审批与草稿版本",
      "草稿从 v1 更新到了 v2，切换审批决定来检查工单是否可以发布。",
      '<label>审批记录 <select><option value="1">已批准 v1</option><option value="2">已批准 v2</option><option value="0">尚未审批</option></select></label>',
      (out, [s]) => {
        out.innerHTML =
          "<small>当前草稿 v2</small><p><b>" +
          { 0: "等待审核", 1: "版本冲突 · 请重新审核 v2", 2: "版本匹配 · 本次可以发布" }[s.value] +
          "</b></p>";
      },
    );
  } else if (id === "2.5") {
    experiment(
      "估算请求的输入与输出费用",
      "用教学假设的单价计算，输入每百万 token 2 元，输出每百万 token 8 元。",
      range("输入 token", 0, 5000, 1000, 100) + range("输出 token", 0, 2000, 500, 50),
      (out, [a, b]) => {
        out.innerHTML =
          "<small>单次请求估算</small><p>" +
          a.value +
          " × 2 / 1,000,000 + " +
          b.value +
          " × 8 / 1,000,000</p><strong>¥ " +
          ((a.value * 2 + b.value * 8) / 1e6).toFixed(5) +
          "</strong>";
      },
    );
  } else if (id === "1.3" || id === "1.4") {
    const messages = id === "1.3";
    const hint = messages
      ? "改变本轮问题，核对历史中的三种角色和消息顺序。"
      : "输入一条工单，观察任务、标签示例、输出约束与待处理文本怎样组合成提示词。";
    experiment(
      messages ? "组装下一轮 messages" : "拼出一份分类提示词",
      hint,
      "<label>" +
        (messages ? "本轮问题" : "工单内容") +
        '<textarea maxlength="500">' +
        (messages ? "那工具由谁执行？" : "我想补开上月的发票。") +
        "</textarea></label>",
      (out, [input]) => {
        const text = messages
          ? JSON.stringify(
              [
                { role: "system", content: "用中文解释 AI 应用开发。" },
                { role: "user", content: "什么是 Agent？" },
                { role: "assistant", content: "Agent 可以根据观察选择下一步动作。" },
                { role: "user", content: input.value },
              ],
              null,
              2,
            )
          : "任务：把工单分类为 billing 或 support。\n示例：「发票丢失」→ billing；「页面空白」→ support。\n输出：包含 category 字段的 JSON 对象。\n工单内容：" +
            JSON.stringify(input.value);
        out.innerHTML =
          "<small>" +
          (messages ? "下一次请求体中的消息数组" : "生成的提示词预览") +
          "</small><pre>" +
          esc(text) +
          "</pre>";
      },
    );
  } else if (id === "1.5") {
    experiment(
      "试写一份订单 JSON",
      "修改数量、删除字段或打断引号。校验器分别检查 JSON 语法和订单字段。",
      '<label>订单内容<textarea maxlength="700">{"item":"笔记本","quantity":2}</textarea></label>',
      (out, [input]) => {
        let result;
        try {
          const v = JSON.parse(input.value);
          if (!v || typeof v !== "object" || Array.isArray(v)) result = "业务校验失败 · 顶层须为对象";
          else if (typeof v.item !== "string" || !v.item.trim())
            result = "业务校验失败 · item 须为非空文本";
          else if (!Number.isInteger(v.quantity) || v.quantity <= 0)
            result = "业务校验失败 · quantity 须为正整数";
          else result = "校验通过 · " + v.item + " × " + v.quantity;
        } catch {
          result = "语法错误 · 检查引号、逗号与括号";
        }
        out.textContent = result;
      },
    );
  } else if (id === "2.3") {
    experiment(
      "执行一个本地加法工具",
      "改变参数，对照模型提出的调用和程序生成的 tool 消息，两者使用同一个调用 ID。",
      range("参数 a", 0, 20, 3) + range("参数 b", 0, 20, 4),
      (out, [a, b]) => {
        out.innerHTML =
          '<small>assistant · tool_calls</small><pre>call_1 → add({ "a": ' +
          a.value +
          ', "b": ' +
          b.value +
          " })</pre><small>tool · 回填消息</small><pre>" +
          esc(
            JSON.stringify(
              { role: "tool", tool_call_id: "call_1", content: String(+a.value + +b.value) },
              null,
              2,
            ),
          ) +
          "</pre>";
      },
    );
  } else if (id === "3.1") {
    experiment(
      "转动二维向量",
      "固定查询向量 q = (1, 0)，移动文档向量的方向。两个向量长度都为 1。",
      range("两向量夹角（度）", 0, 180, 45),
      (out, [slider]) => {
        const t = (+slider.value * Math.PI) / 180,
          x = Math.cos(t),
          y = Math.sin(t);
        out.innerHTML =
          '<div class="vector-plot"><i></i><b style="transform:rotate(' +
          -slider.value +
          'deg)"></b></div><p>文档向量 d = (' +
          x.toFixed(2) +
          ", " +
          y.toFixed(2) +
          ")</p><strong>余弦相似度 = " +
          x.toFixed(3) +
          "</strong>";
      },
    );
  } else if (id === "3.5") {
    experiment(
      "对照本轮来源检查引用",
      "本次检索返回 D1 和 D2。输入以逗号分隔的引用 ID，检查一个声称已回答的结果。",
      '<label>citations <textarea maxlength="120">D1, D8</textarea></label>',
      (out, [input]) => {
        const ids = input.value
            .split(/[,，]/)
            .map((x) => x.trim())
            .filter(Boolean),
          unknown = ids.filter((x) => !["D1", "D2"].includes(x));
        out.textContent = !ids.length
          ? "校验失败 · 已回答的结果需要来源。"
          : unknown.length
            ? "引用未通过 · 本轮没有 " + unknown.join("、")
            : "ID 校验通过 · 还需核对资料内容是否支持结论。";
      },
    );
  } else if (id === "3.6") {
    experiment(
      "合并两路召回的名次",
      "关键词检索固定为 A、B、C。切换向量检索结果，观察 RRF 对两个名次的倒数求和（常数取 60）。",
      "<label>向量结果 <select><option>C,B,A</option><option>B,C,A</option><option>A,C,B</option></select></label>",
      (out, [select]) => {
        const list = select.value.split(",");
        const ranked = ["A", "B", "C"]
          .map((name, i) => ({
            name,
            a: i + 1,
            b: list.indexOf(name) + 1,
            score: 1 / (61 + i) + 1 / (61 + list.indexOf(name)),
          }))
          .sort((a, b) => b.score - a.score);
        out.innerHTML =
          ranked
            .map(
              ({ name, a, b, score }) =>
                "<p><b>" +
                name +
                "</b>　1/(60+" +
                a +
                ") + 1/(60+" +
                b +
                ") = " +
                score.toFixed(6) +
                "</p>",
            )
            .join("") + "<small>同分时保持原始关键词顺序。</small>";
      },
    );
  } else if (id === "4.5") {
    experiment(
      "按身份和时刻读取偏好",
      "沿用原课记录，u1 的 language 为 zh，在时刻 20 过期。",
      "<label>当前用户 <select><option>u1</option><option>u2</option></select></label>" +
        range("读取时刻", 0, 30, 10),
      (out, [user, t]) => {
        out.textContent =
          user.value !== "u1"
            ? "无可读记录 · 偏好属于 u1。"
            : +t.value >= 20
              ? "无可读记录 · 偏好已经过期。"
              : "读取成功 · language = zh";
      },
    );
  } else if (id === "5.2") {
    experiment(
      "让工单沿条件边流动",
      "沿用原课的本地规则，清理空白后，含「发票」的工单进入 billing，其余交给人工。",
      '<label>工单内容<textarea maxlength="300">  如何申请发票？  </textarea></label>',
      (out, [input]) => {
        const text = input.value.trim(),
          billing = text.includes("发票");
        out.innerHTML =
          "<small>normalize</small><p>" +
          esc(JSON.stringify(text)) +
          "</p><small>classify → reply</small><p><b>" +
          (billing ? "billing → 请在订单页申请发票。" : "manual → 已转人工。") +
          "</b></p>";
      },
    );
  } else if (id === "6.1") {
    experiment(
      "逐样本观察版本回归",
      "基线答对 A、B，答错 C。切换候选版，即使总分相同也要检查哪些样本发生变化。",
      "<label>候选通过集 <select><option>A,C</option><option>A,B,C</option><option>A</option></select></label>",
      (out, [s]) => {
        const pass = s.value.split(",");
        out.innerHTML =
          "<b>基线 2/3　→　候选 " +
          pass.length +
          "/3</b>" +
          ["A", "B", "C"]
            .map((k) => {
              const a = k !== "C",
                b = pass.includes(k);
              return (
                "<p>样本 " +
                k +
                "　" +
                (a ? "通过" : "失败") +
                " → " +
                (b ? "通过" : "失败") +
                "　" +
                (a === b ? "持平" : b ? "改善" : "回归") +
                "</p>"
              );
            })
            .join("");
      },
    );
  } else if (id === "6.2") {
    experiment(
      "拆解一条请求的耗时",
      "一条 trace 包含串行检索和生成两个子 span。拖动检索耗时，查看整条请求的耗时和瓶颈。",
      range("检索耗时（毫秒）", 50, 900, 150, 10),
      (out, [t]) => {
        const ms = +t.value,
          gen = 450;
        out.innerHTML =
          "<small>trace_id　req-01</small><p>检索 " +
          ms +
          " ms　→　生成 " +
          gen +
          ' ms</p><div class="waterfall"><i style="width:' +
          (ms / (ms + gen)) * 100 +
          '%"></i></div><p>总耗时 <b>' +
          (ms + gen) +
          " ms</b>　·　" +
          (ms === gen ? "两段相同" : ms > gen ? "检索耗时最长" : "生成耗时最长") +
          "</p>";
      },
    );
  } else if (id === "6.4") {
    experiment(
      "测量缓存命中后的费用",
      "一批 100 次请求，每次未命中花费 0.02 元。假设缓存读取免费且答案质量已单独验收。",
      range("命中请求数", 0, 100, 30),
      (out, [hits]) => {
        const misses = 100 - Number(hits.value);
        out.innerHTML =
          "<p>调用模型 " +
          misses +
          " 次　·　复用缓存 " +
          hits.value +
          " 次</p><strong>¥ " +
          (misses * 0.02).toFixed(2) +
          " / 批次</strong><p>相对全未命中的 2.00 元，节省 " +
          hits.value +
          "%。</p>";
      },
    );
  } else if (id === "7") {
    experiment(
      "运行团队知识库工单",
      "沿用毕业项目的两份样例文档。切换租户或改问「借阅」「停车费」「提交采购」，观察权限、引用与审核分支。",
      '<label>已认证租户 <select><option>team-a</option><option>team-b</option></select></label><label>工单问题<textarea maxlength="300">退款到哪里？</textarea></label>',
      (out, [tenant, input]) => {
        const docs = {
          "team-a": ["退款", "finance-v1", "退款原路返回。"],
          "team-b": ["借阅", "library-v2", "借阅时限为十四天。"],
        };
        const [term, source, answer] = docs[tenant.value];
        let status = "insufficient",
          reply = "知识库没有相关资料。",
          citation = "无";
        if (input.value.includes("提交")) {
          status = "needs_review";
          reply = "草稿 v1 待审核。";
        } else if (input.value.includes(term)) {
          status = "answered";
          reply = answer;
          citation = source;
        }
        out.innerHTML =
          "<small>工单状态</small><p><strong>" +
          status +
          "</strong></p><p>" +
          reply +
          "</p><small>引用　" +
          citation +
          "</small>";
      },
    );
  } else if (scenarios[id]) {
    const [title, hint, cases] = scenarios[id];
    experiment(
      title,
      hint,
      "<label>样例情境 <select>" +
        cases.map(([label], i) => '<option value="' + i + '">' + esc(label) + "</option>").join("") +
        "</select></label>",
      (out, [select]) => {
        const [, input, status, detail] = cases[Number(select.value)];
        out.innerHTML =
          "<small>输入与状态</small><pre>" +
          esc(input) +
          "</pre><small>观察结果</small><p><strong>" +
          esc(status) +
          "</strong></p><p>" +
          esc(detail) +
          "</p>";
      },
    );
  } else host.hidden = true;
}
