"use strict";
const paths = {
  brand: '<path d="m3 8 9-5 9 5-9 5zM3 12l9 5 9-5M3 16l9 5 9-5"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="m11 12 8-8 2 2-2 2 1 1-3 3-1-1-3 3"/>',
  bookmark: '<path d="M6 4h12v17l-6-4-6 4z"/>',
  book: '<path d="M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1zM12 6v14"/>',
  map: '<path d="m3 5 6-2 6 3 6-2v15l-6 2-6-3-6 2zM9 3v15m6-12v15"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.6"/><path d="m16 16 5 5"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.5M3 12h.5M3 18h.5"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  flask: '<path d="M8 3h8m-6 0v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3M7 15h10"/>',
  layers: '<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="m16 8-2.5 5.5L8 16l2.5-5.5z"/>',
  code: '<path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-13-2 16"/>',
  pen: '<path d="m4 16 12-12 4 4L8 20l-5 1zM14 6l4 4"/>',
  dot: '<circle cx="12" cy="12" r="3" fill="currentColor" stroke="none"/>',
  file: '<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h6"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
};
function icon(name) {
  return (
    '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    (paths[name] || "") +
    "</svg>"
  );
}
function esc(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
}
const $ = (s) => document.querySelector(s);
const lessons = window.courses;
const group = (n) => lessons.filter((l) => Number(l.id.split(".")[0]) === n);
const stageOf = (l) => Number(l.id.split(".")[0]);
const byId = (id) => lessons.find((l) => l.id === id);
const key = "xuejing.fieldguide.v1";
const state = { done: [], saved: [], last: "", view: "cards" };
function readStoredProgress() {
  try {
    const stored = JSON.parse(localStorage.getItem(key) || "null");
    if (stored && typeof stored === "object" && !Array.isArray(stored)) return stored;
  } catch {}
  return {};
}
const stored = readStoredProgress();
for (const k of ["done", "saved"]) {
  if (Array.isArray(stored[k])) state[k] = [...new Set(stored[k].filter(byId))];
}
if (byId(stored.last)) state.last = stored.last;
if (stored.view === "list") state.view = "list";
function save() {
  try {
    // Retain fields stored by previous versions, including existing learner data.
    localStorage.setItem(key, JSON.stringify({ ...readStoredProgress(), ...state }));
    return true;
  } catch {
    return false;
  }
}
const stageString = (n) => String(n).padStart(2, "0");
const lessonUrl = (id) => "#lesson/" + id;
function navLink(url, cls, content, current) {
  return (
    '<a href="' +
    url +
    '" class="' +
    cls +
    (current ? " active" : "") +
    '"' +
    (current ? ' aria-current="page"' : "") +
    ">" +
    content +
    "</a>"
  );
}
function progress(n) {
  return Math.round((100 * n) / lessons.length);
}
function closeMenu() {
  document.body.classList.remove("menu-open");
  $("#shade").hidden = true;
  $("#menu-toggle")?.setAttribute("aria-expanded", "false");
}
function shell(area, n, crumb) {
  const count = state.done.length;
  $("#sidebar").innerHTML =
    '<a class="identity" href="#home"><span class="logomark">' +
    icon("brand") +
    "</span><span><strong>学径</strong><small>AI FIELD GUIDE</small></span></a>" +
    '<nav><div class="nav-caption">学习空间</div>' +
    navLink("#home", "nav-item", icon("grid") + "学习总览", area === "home") +
    navLink(
      "#saved",
      "nav-item",
      icon("bookmark") +
        "我的收藏" +
        (state.saved.length ? "<small>" + state.saved.length + "</small>" : ""),
      area === "saved",
    ) +
    navLink("#api-keys", "nav-item", icon("key") + "API Keys", area === "api-keys") +
    '<div class="nav-caption stage-caption">课程阶段</div>' +
    stages
      .map((s, i) =>
        navLink(
          "#stage/" + i,
          "stage-nav",
          '<span class="stage-no">' + stageString(i) + "</span>" + s[0],
          i === n,
        ),
      )
      .join("") +
    "</nav>" +
    '<div class="side-foot"><div class="progress-head">' +
    icon("compass") +
    " 学习进度 <b>" +
    progress(count) +
    '%</b></div><div class="track"><i style="width:' +
    progress(count) +
    '%"></i></div><small>已完成 ' +
    count +
    " / " +
    lessons.length +
    " 课</small></div>";
  $("#top").innerHTML =
    '<div class="breadcrumbs"><button id="menu-toggle" aria-label="打开导航" aria-expanded="false">' +
    icon("menu") +
    "</button>" +
    icon("book") +
    '<a href="#home">学习空间</a><span>/</span><strong>' +
    esc(crumb) +
    '</strong></div><button id="open-search">' +
    icon("search") +
    "<span>搜索课程</span><kbd>/</kbd></button>";
  $("#menu-toggle").onclick = () => {
    document.body.classList.add("menu-open");
    $("#shade").hidden = false;
    $("#menu-toggle").setAttribute("aria-expanded", "true");
  };
  $("#open-search").onclick = openSearch;
}
function stageCard(s, i) {
  const courseList = group(i),
    complete = courseList.filter((l) => state.done.includes(l.id)).length;
  return (
    '<a class="stage-card ' +
    s[2] +
    '" href="#stage/' +
    i +
    '"><div class="card-art"><canvas data-art="' +
    i +
    '" aria-hidden="true"></canvas><span class="art-tag">STAGE ' +
    stageString(i) +
    '</span></div><div class="card-text"><h3>' +
    s[0] +
    "</h3><p>" +
    s[1] +
    '</p><div class="card-meta"><span>' +
    icon("book") +
    courseList.length +
    " 节课</span>" +
    (complete ? "<small>已完成 " + complete + "</small>" : "") +
    "<b>" +
    icon("arrow") +
    "</b></div></div></a>"
  );
}
function home() {
  shell("home", -1, "学习总览");
  const last = byId(state.last);
  const resume =
    last && !state.done.includes(last.id)
      ? last
      : lessons.find((l) => !state.done.includes(l.id)) || lessons[0];
  $("#main").innerHTML =
    '<section class="hero"><div class="hero-art"><canvas data-art="map" aria-hidden="true"></canvas></div><div class="hero-content"><div class="hero-kicker"><i></i> 交互式学习手册</div><h1>从前端到 AI 应用开发</h1><p>从第一条模型消息，到一个完整的 Agent 应用。</p><div class="hero-meta"><span>' +
    icon("layers") +
    "8 个阶段</span><i></i><span>" +
    icon("book") +
    lessons.length +
    ' 节课程</span></div><a class="primary hero-btn" href="' +
    lessonUrl(resume.id) +
    '">' +
    (last ? "继续学习" : "开始学习") +
    icon("arrow") +
    "</a></div></section>" +
    '<section class="map-section"><div class="section-head"><div><div class="eyebrow"><i></i> LEARNING PATH</div><h2>课程地图</h2></div><div class="view-switch" aria-label="显示方式"><button data-view="cards" aria-label="卡片视图">' +
    icon("grid") +
    '</button><button data-view="list" aria-label="列表视图">' +
    icon("list") +
    '</button></div></div><div id="stage-cards"></div></section>';
  function showCards() {
    $("#stage-cards").className = "cards " + (state.view === "list" ? "as-list" : "");
    $("#stage-cards").innerHTML = stages.map(stageCard).join("");
    document.querySelectorAll("[data-view]").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.view === state.view));
      b.onclick = () => {
        state.view = b.dataset.view;
        save();
        showCards();
      };
    });
    observeArt();
  }
  showCards();
}
function lessonRow(l) {
  const done = state.done.includes(l.id);
  return (
    '<a class="lesson-row" href="' +
    lessonUrl(l.id) +
    '"><span class="row-id">' +
    l.id +
    "</span><div><h3>" +
    esc(l.title) +
    "</h3><p>" +
    esc(fieldnotes[l.id][0]) +
    '</p></div><span class="row-status">' +
    (done ? icon("check") + " 已完成" : "") +
    "</span>" +
    icon("right") +
    "</a>"
  );
}
function stage(n) {
  shell("stage", n, stages[n][0]);
  const list = group(n),
    done = list.filter((l) => state.done.includes(l.id)).length;
  $("#main").innerHTML =
    '<a href="#home" class="back">← 课程地图</a><section class="stage-intro"><div><div class="eyebrow"><i></i> STAGE ' +
    stageString(n) +
    "</div><h1>" +
    stages[n][0] +
    "</h1><p>" +
    stages[n][1] +
    '</p><span class="meta">' +
    icon("book") +
    list.length +
    " 节课　 ·　 已完成 " +
    done +
    ' 节</span></div><div class="stage-plate"><canvas data-art="' +
    n +
    '" aria-hidden="true"></canvas></div></section><div class="section-head"><h2>本阶段课程</h2></div><div class="rows">' +
    list.map(lessonRow).join("") +
    "</div>";
}
function saved() {
  shell("saved", -1, "我的收藏");
  const items = lessons.filter((l) => state.saved.includes(l.id));
  $("#main").innerHTML =
    '<div class="page-title"><div class="eyebrow"><i></i> BOOKMARKS</div><h1>我的收藏</h1><p>已收藏 ' +
    items.length +
    " 节课程</p></div>" +
    (items.length
      ? '<div class="rows">' + items.map(lessonRow).join("") + "</div>"
      : '<div class="empty">' +
        icon("bookmark") +
        '<h2>还没有收藏的课程</h2><p>在课页点击「收藏」，下次可从这里直接复习。</p><a class="primary" href="#home">浏览课程地图 ' +
        icon("arrow") +
        "</a></div>");
}
function readingSection(title, body, { open = false, extraClass = "" } = {}) {
  return `<details class="reading${extraClass ? " " + extraClass : ""}"${open ? " open" : ""}>
    <summary>${esc(title)}${icon("chevron")}</summary>${body}</details>`;
}
const readingBody = (html) => (html ? "<article>" + html + "</article>" : "");
const sectionMarkup = (section) =>
  section.html
    ? readingSection(section.heading, readingBody(section.html))
    : '<h3 class="reading-group">' + esc(section.heading) + "</h3>";

function lectureMarkup(sections) {
  const chapters = [];
  for (const section of sections) {
    if (section.level === 3 && chapters.length) chapters.at(-1).children.push(section);
    else chapters.push({ ...section, children: [] });
  }
  return chapters
    .map(({ heading, html, children }, i) => {
      const subsections = children.length
        ? '<div class="reading-children">' + children.map(sectionMarkup).join("") + "</div>"
        : "";
      return readingSection(heading, readingBody(html) + subsections, {
        open: i === 0 || heading === "本课目标",
      });
    })
    .join("");
}

function quiz(l) {
  const data = fieldnotes[l.id],
    options = [3, 5, 7],
    offset = (lessons.indexOf(l) + 1) % 3;
  const ordered = options.slice(offset).concat(options.slice(0, offset));
  return (
    '<section class="panel quiz"><div class="mini-label">' +
    icon("pen") +
    " 课前测试</div><h3>" +
    esc(data[2]) +
    '</h3><div class="choices">' +
    ordered
      .map(
        (v, i) =>
          '<button class="choice" data-answer="' +
          v +
          '"><b>' +
          String.fromCharCode(65 + i) +
          "</b>" +
          esc(data[v]) +
          "</button>",
      )
      .join("") +
    '</div><div id="feedback" aria-live="polite"></div></section>'
  );
}
function lesson(l, tab) {
  const n = stageOf(l),
    f = fieldnotes[l.id];
  state.last = l.id;
  save();
  shell("lesson", n, "第 " + l.id + " 课");
  const saved = state.saved.includes(l.id),
    completed = state.done.includes(l.id);
  const idx = lessons.indexOf(l),
    next = lessons[idx + 1],
    prev = lessons[idx - 1];
  const tabs = [
    ["learn", "课前准备"],
    ["read", "完整讲义"],
    ["code", "示例与练习"],
  ];
  $("#main").innerHTML =
    '<a class="back" href="#stage/' +
    n +
    '">← ' +
    stages[n][0] +
    '</a><div class="lesson-title"><div><div class="eyebrow"><i></i> LESSON ' +
    l.id +
    "</div><h1>" +
    esc(l.title) +
    "</h1><p>" +
    esc(f[0]) +
    '</p></div><button id="bookmark" class="outline" aria-pressed="' +
    saved +
    '">' +
    icon("bookmark") +
    (saved ? "已收藏" : "收藏") +
    '</button></div><nav class="tabs" aria-label="课内导航">' +
    tabs
      .map(([v, t]) => navLink(lessonUrl(l.id) + (v === "learn" ? "" : "/" + v), "tab", t, v === tab))
      .join("") +
    '</nav><div id="lesson-body"></div>' +
    '<div class="lesson-end"><button class="outline" id="finish" aria-pressed="' +
    completed +
    '">' +
    icon("check") +
    (completed ? "已标记学完" : "标记为学完") +
    "</button><div>" +
    (prev ? '<a class="back" href="' + lessonUrl(prev.id) + '">上一课</a>' : "") +
    (next
      ? '<a class="primary" href="' + lessonUrl(next.id) + '">下一课 ' + icon("arrow") + "</a>"
      : '<a class="primary" href="#home">回到课程地图 ' + icon("arrow") + "</a>") +
    "</div></div>";
  function toggle(field) {
    const list = state[field];
    state[field] = list.includes(l.id) ? list.filter((x) => x !== l.id) : list.concat(l.id);
    save();
    shell("lesson", n, "第 " + l.id + " 课");
    const active = state[field].includes(l.id);
    const button = $(field === "saved" ? "#bookmark" : "#finish");
    button.setAttribute("aria-pressed", String(active));
    button.innerHTML =
      field === "saved"
        ? icon("bookmark") + (active ? "已收藏" : "收藏")
        : icon("check") + (active ? "已标记学完" : "标记为学完");
  }
  $("#bookmark").onclick = () => toggle("saved");
  $("#finish").onclick = () => toggle("done");

  const practiceStart = l.sections.findIndex(
    ({ level, heading }) => level === 2 && /^(?:三、测验|七、练习)/.test(heading),
  );
  const practiceEnd = l.sections.findIndex(({ level }, i) => i > practiceStart && level === 2);
  const practiceSections =
    practiceStart < 0 ? [] : l.sections.slice(practiceStart, practiceEnd < 0 ? undefined : practiceEnd);

  if (tab === "read") {
    const reading = practiceSections.length
      ? l.sections.filter((section) => !practiceSections.includes(section))
      : l.sections;
    $("#lesson-body").innerHTML =
      '<section class="panel"><div class="mini-label">' +
      icon("book") +
      " 分节阅读</div><h2>" +
      esc(l.fullTitle) +
      "</h2>" +
      lectureMarkup(reading) +
      (practiceSections.length
        ? '<div class="lecture-practice"><a class="primary" href="' +
          lessonUrl(l.id) +
          '/code/practice">前往示例与练习 ' +
          icon("arrow") +
          "</a></div>"
        : "") +
      "</section>";
  } else if (tab === "code") {
    const files = Object.keys(window.sources).filter(
      (path) => path.startsWith(l.folder + "/") && !path.startsWith(l.folder + "/answers/"),
    );
    $("#lesson-body").innerHTML =
      '<section class="panel"><div class="mini-label">' +
      icon("code") +
      ' 课程文件</div><h2>示例与练习源码</h2><p>点击文件查看源码。原课程的运行命令与验收标准见完整讲义。</p><div class="file-list">' +
      files
        .map(
          (k) =>
            '<a href="#source/' +
            encodeURIComponent(k) +
            '">' +
            icon("file") +
            esc(k.slice(l.folder.length + 1)) +
            "</a>",
        )
        .join("") +
      "</div></section>" +
      (practiceSections.length
        ? '<section class="panel" id="course-practice" tabindex="-1"><h2>原课练习与验收</h2>' +
          practiceSections.map(sectionMarkup).join("") +
          "</section>"
        : "");
    if (practiceSections.length) mountPractice(l);
  } else {
    const goals = l.sections.find((s) => s.heading === "本课目标");
    $("#lesson-body").innerHTML =
      '<section class="panel bridge"><div class="mini-label">' +
      icon("layers") +
      " 从前端经验出发</div><p>" +
      esc(f[1]) +
      '</p></section><section id="lab" class="panel lab"></section>' +
      quiz(l) +
      (goals ? readingSection("本课学习目标", readingBody(goals.html), { open: true, extraClass: "goals" }) : "") +
      '<div class="prep-next"><a class="primary" href="' +
      lessonUrl(l.id) +
      '/read">学习完整课程 ' +
      icon("arrow") +
      "</a></div>";
    mountLab(l.id);
    document.querySelectorAll(".choice").forEach(
      (b) =>
        (b.onclick = () => {
          const v = +b.dataset.answer;
          document.querySelectorAll(".choice").forEach((el) => {
            el.classList.remove("correct", "wrong");
            el.setAttribute("aria-pressed", String(el === b));
          });
          b.classList.add(v === 3 ? "correct" : "wrong");
          $("#feedback").innerHTML =
            '<div class="feedback ' +
            (v === 3 ? "ok" : "retry") +
            '"><b>' +
            (v === 3 ? "答对了" : "再试一次") +
            "</b>　" +
            esc(f[v + 1]) +
            "</div>";
        }),
    );
  }
}
function openSearch() {
  $("#query").value = "";
  search("");
  $("#finder").showModal();
  $("#query").focus();
}
function search(term) {
  const words = term.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const results = lessons.filter((l) => {
    const text = [
      l.id,
      l.fullTitle,
      stages[stageOf(l)][0],
      ...fieldnotes[l.id].slice(0, 3),
      ...l.sections.map((s) => s.heading),
    ]
      .join(" ")
      .toLocaleLowerCase();
    return words.every((w) => text.includes(w));
  });
  $("#results").innerHTML =
    '<div class="search-label">' +
    (words.length ? "找到 " + results.length + " 节课程" : "全部课程 · " + lessons.length) +
    "</div>" +
    results.map(lessonRow).join("") +
    (!results.length ? '<p class="no-result">没有匹配的课程，试试课号或另一个关键词。</p>' : "");
}
let lastPage = "#home";
let sourceOpenedFromPage = false;
function route() {
  const raw = location.hash.slice(1).split("/");
  if (raw[0] === "source") {
    let path;
    try {
      path = decodeURIComponent(raw.slice(1).join("/"));
    } catch {
      path = "";
    }
    if (Object.hasOwn(window.sources, path)) {
      if (!$("#main").children.length) {
        sourceOpenedFromPage = false;
        const l = lessons.find((x) => path.startsWith(x.folder + "/"));
        lesson(l, "code");
        lastPage = lessonUrl(l.id) + "/code";
      }
      $("#source-name").textContent = path;
      $("#source-code").textContent = window.sources[path];
      if (!$("#source-dialog").open) $("#source-dialog").showModal();
      return;
    }
  }
  if ($("#source-dialog").open) {
    $("#source-dialog").close();
    if (location.hash === lastPage) return;
  }
  if ($("#finder").open) $("#finder").close();
  closeMenu();
  const [page, id, tab, anchor] = raw;
  if (page === "lesson" && byId(id)) lesson(byId(id), ["read", "code"].includes(tab) ? tab : "learn");
  else if (page === "stage" && /^[0-7]$/.test(id)) stage(+id);
  else if (page === "saved") saved();
  else if (page === "api-keys") apiKeys(id, tab);
  else home();
  lastPage = location.hash || "#home";
  document.title = ($("#main h1")?.textContent || "学习总览") + " · 学径";
  observeArt();
  const exercise =
    page === "lesson" && tab === "code" && isPracticeAnchor(anchor) && document.getElementById(anchor);
  if (exercise) {
    exercise.closest("details").open = true;
    exercise.scrollIntoView({ block: "center" });
    exercise.querySelector("button").focus({ preventScroll: true });
  } else if (page === "lesson" && tab === "code" && anchor === "practice" && $("#course-practice")) {
    $("#course-practice").scrollIntoView();
    $("#course-practice").focus({ preventScroll: true });
  } else window.scrollTo(0, 0);
}
function closeSource() {
  if (!location.hash.startsWith("#source/")) return;
  if (sourceOpenedFromPage) history.back();
  else location.replace(lastPage);
}
$("#source-dialog").addEventListener("cancel", (e) => {
  e.preventDefault();
  closeSource();
});
$("#close-source").onclick = closeSource;
$("#close-search").onclick = () => $("#finder").close();
$("#results").onclick = (e) => {
  if (e.target.closest("a")) $("#finder").close();
};
$("#query").oninput = (e) => search(e.target.value);
$("#query").onkeydown = (e) => {
  if (e.key === "Enter") $("#results a")?.click();
};
$("#find-icon").innerHTML = icon("search");
$("#shade").onclick = closeMenu;
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeMenu();
  if (
    ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !e.ctrlKey && !e.metaKey)) &&
    !e.isComposing &&
    !e.target.closest("input,textarea,select") &&
    !document.querySelector("dialog[open]")
  ) {
    e.preventDefault();
    openSearch();
  }
});
document.addEventListener("click", (e) => {
  if (e.target.closest('a[href^="#source/"]')) sourceOpenedFromPage = true;
  if (e.target.closest("#sidebar a")) closeMenu();
  if (e.target.closest("a.skip")) {
    e.preventDefault();
    $("#main").focus();
    return;
  }
  const dlg = e.target;
  if (dlg.tagName === "DIALOG") {
    const b = dlg.getBoundingClientRect();
    if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) {
      if (dlg.id === "finder") dlg.close();
      else closeSource();
    }
  }
});
window.addEventListener("hashchange", route);
route();
