#!/usr/bin/env python3
"""学习驾驶舱：把"读源码"变成"猜 → 跑 → 改 → 测"的闭环。

用法（在仓库根目录）：
  python3 study.py                 # 今天学什么 + 20 分钟任务清单
  python3 study.py list            # 全部课程与进度
  python3 study.py run 4.2         # 运行该课示例（会列出示例让你选）
  python3 study.py check 4.2       # 跑该课练习，自动判断是否通过
  python3 study.py done 4.2        # 标记完成
  python3 study.py note 4.2 "..."  # 记一条笔记
  python3 study.py stats           # 进度统计
  python3 study.py dashboard       # 生成 .study/dashboard.html 并打开

设计原则：
- 不替代你的思考，只负责"下一步做什么"和"做完有没有通过"。
- 进度存在 .study/ 下（已 gitignore），可以随时删掉重来。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LESSONS_DIR = ROOT / "lessons"
STATE_DIR = Path(os.environ.get("STUDY_DIR", ROOT / ".study"))
STATE_FILE = STATE_DIR / "progress.json"
NOTES_FILE = STATE_DIR / "notes.md"
DASHBOARD = STATE_DIR / "dashboard.html"

STAGE_NAMES = {
    0: "环境与 Python",
    1: "LLM 认知与提示工程",
    2: "API 应用开发",
    3: "RAG 检索增强",
    4: "Agent 核心",
    5: "工作流编排",
    6: "工程化与评估",
    7: "综合实战",
}

USE_COLOR = sys.stdout.isatty()


def paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def dim(text: str) -> str:
    return paint(text, "2")


def bold(text: str) -> str:
    return paint(text, "1")


def green(text: str) -> str:
    return paint(text, "32")


def yellow(text: str) -> str:
    return paint(text, "33")


def cyan(text: str) -> str:
    return paint(text, "36")


@dataclass
class Lesson:
    number: tuple[int, int]
    slug: str
    title: str
    path: Path

    @property
    def key(self) -> str:
        major, minor = self.number
        return f"{major}.{minor}" if minor else str(major)

    @property
    def stage(self) -> int:
        return self.number[0]

    @property
    def exercise(self) -> Path:
        return self.path / "exercise" / "practice.py"

    @property
    def examples(self) -> list[Path]:
        folder = self.path / "examples"
        return sorted(folder.glob("*.py")) if folder.exists() else []


def discover() -> list[Lesson]:
    lessons: list[Lesson] = []
    for folder in LESSONS_DIR.iterdir():
        if not folder.is_dir() or not (folder / "README.md").exists():
            continue
        match = re.match(r"^(\d+)(?:\.(\d+))?", folder.name)
        if not match:
            continue
        major = int(match.group(1))
        minor = int(match.group(2) or 0)
        first_line = (folder / "README.md").read_text(errors="ignore").splitlines()
        title = next((line.lstrip("# ").strip() for line in first_line if line.startswith("#")),
                     folder.name)
        title = re.sub(r"^第\s*[\d.]+\s*课[：:]\s*", "", title)
        if minor == 0:
            title = "综合实战（毕业项目）"
        lessons.append(Lesson((major, minor), folder.name, title, folder))
    return sorted(lessons, key=lambda lesson: lesson.number)


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {"done": {}, "passed": {}}
    try:
        return json.loads(STATE_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return {"done": {}, "passed": {}}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def find_lesson(lessons: list[Lesson], query: str) -> Lesson:
    query = query.strip()
    exact = [lesson for lesson in lessons if lesson.key == query]
    if exact:
        return exact[0]
    prefix = [lesson for lesson in lessons if lesson.key.startswith(query)]
    if len(prefix) == 1:
        return prefix[0]
    fuzzy = [lesson for lesson in lessons if query in lesson.slug]
    if len(fuzzy) == 1:
        return fuzzy[0]
    options = ", ".join(lesson.key for lesson in lessons)
    raise SystemExit(f"找不到课程 {query!r}。可用：{options}")


def goals_of(lesson: Lesson, limit: int = 4) -> list[str]:
    lines = (lesson.path / "README.md").read_text(errors="ignore").splitlines()
    collected: list[str] = []
    inside = False
    for line in lines:
        if line.startswith("## "):
            inside = "本课目标" in line
            continue
        if inside and re.match(r"^\s*(\d+\.|-)\s+", line):
            item = re.sub(r"^\s*(\d+\.|-)\s+", "", line).strip()
            if item:
                collected.append(item)
        if inside and collected and line.strip() == "---":
            break
    return collected[:limit]


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def is_paid(path: Path) -> bool:
    return "DEEPSEEK_API_KEY" in path.read_text(errors="ignore")


def next_lesson(lessons: list[Lesson], state: dict) -> Lesson | None:
    for lesson in lessons:
        if lesson.key not in state["done"]:
            return lesson
    return None


def status_mark(lesson: Lesson, state: dict) -> str:
    if lesson.key in state["done"]:
        return green("✅")
    if state["passed"].get(lesson.key):
        return yellow("🟨")
    return "⬜"


def progress_line(lessons: list[Lesson], state: dict) -> str:
    done = sum(1 for lesson in lessons if lesson.key in state["done"])
    ratio = done / len(lessons) if lessons else 0
    width = 24
    filled = int(ratio * width)
    bar = "█" * filled + "░" * (width - filled)
    return f"{bar}  {done}/{len(lessons)} 课  ({ratio:.0%})"


def cmd_today(lessons: list[Lesson], state: dict) -> None:
    lesson = next_lesson(lessons, state)
    if lesson is None:
        print(green("全部课程已完成。"))
        print("下一步：回到阶段 7，把评估报告和演示录屏补齐。")
        return

    print()
    print(cyan("━" * 56))
    print(f" 🎯 今天学：{bold(lesson.key + '  ' + lesson.title)}")
    print(f" {progress_line(lessons, state)}")
    print(cyan("━" * 56))

    goals = goals_of(lesson)
    if goals:
        print("\n 本节目标")
        for goal in goals:
            print(f"   · {goal}")

    paid = any(is_paid(path) for path in lesson.examples)
    print("\n 20 分钟闭环（不要先读完整篇 README）")
    print(f"   1) 猜（3 分钟）：{('先猜模型会调用哪个工具、会不会编答案' if paid else '先猜这段代码的输出是什么')}，写在纸上")
    print("   2) 跑（4 分钟）：看真实输出，和你猜的差在哪")
    print(f"   3) 改（8 分钟）：{'改一个参数（max_steps / temperature / 阈值）再跑一次' if paid else '改一个常量或输入，再跑一次'}")
    print("   4) 测（5 分钟）：做练习，通过即算掌握")

    print("\n 命令")
    print(f"   python3 study.py run {lesson.key}")
    if lesson.exercise.exists():
        print(f"   python3 study.py check {lesson.key}")
    else:
        print(f"   （本课没有独立练习：把示例改一个行为，再跑一次）")
    print(f"   python3 study.py note {lesson.key} \"我猜的是…实际是…因为…\"")
    print()

    if state["passed"].get(lesson.key):
        print(yellow(" 练习已经通过但还没标记完成："))

    print(dim(f" 卡住 >15 分钟就跳过，先做下一课；回头再看往往就懂了。"))


def cmd_list(lessons: list[Lesson], state: dict) -> None:
    print()
    print(f" {progress_line(lessons, state)}\n")
    current_stage = None
    for lesson in lessons:
        if lesson.stage != current_stage:
            current_stage = lesson.stage
            print(bold(f"\n 阶段 {current_stage} · {STAGE_NAMES.get(current_stage, '')}"))
        mark = status_mark(lesson, state)
        paid = " 💰" if any(is_paid(path) for path in lesson.examples) else ""
        print(f"  {mark}  {lesson.key:<4} {lesson.title}{dim(paid)}")
    print("\n ✅ 完成   🟨 练习已过   ⬜ 未开始   💰 会调用真实模型（花钱）")


def cmd_run(lesson: Lesson, pick: str | None) -> None:
    examples = lesson.examples
    if not examples:
        raise SystemExit("这一课没有可运行的示例（可能是纯概念课）。")

    if pick:
        if pick.isdigit() and 1 <= int(pick) <= len(examples):
            chosen = examples[int(pick) - 1]
        else:
            matched = [path for path in examples if pick in path.name]
            if not matched:
                raise SystemExit(f"没有匹配 {pick!r} 的示例。")
            chosen = matched[0]
    elif sys.stdin.isatty() and len(examples) > 1:
        print(f"\n {lesson.key} 的示例：")
        for index, path in enumerate(examples, 1):
            cost = " 💰 调用真实模型" if is_paid(path) else ""
            print(f"   {index}) {path.name}{cost}")
        raw = input("\n 选一个（回车=1）：").strip() or "1"
        chosen = examples[int(raw) - 1] if raw.isdigit() else examples[0]
    else:
        chosen = examples[0]

    env = dict(os.environ)
    env.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    print(dim(f"\n$ python3 {chosen.relative_to(ROOT)}\n"))
    result = subprocess.call([sys.executable, str(chosen)], cwd=ROOT, env=env)
    print()
    if result == 0:
        print(green("跑通了。现在改一个参数再跑一次 —— 这是最有效的学习动作。"))
        print(dim(f"改完运行：python3 study.py run {lesson.key}"))
    else:
        print(yellow(f"退出码 {result}。先看最后一行报错，再对照 README 的示例说明。"))


def cmd_check(lesson: Lesson, state: dict) -> None:
    if not lesson.exercise.exists():
        raise SystemExit("这一课没有练习文件。")
    print(dim(f"\n$ python3 {lesson.exercise.relative_to(ROOT)}\n"))
    result = subprocess.run([sys.executable, str(lesson.exercise)], cwd=ROOT,
                            capture_output=True, text=True, timeout=180)
    output = (result.stdout or "") + (result.stderr or "")
    passed = result.returncode == 0 and "验收通过" in result.stdout
    if passed:
        state["passed"][lesson.key] = True
        save_state(state)
        print(green("✅ 练习通过。"))
        print(f" 标记完成：python3 study.py done {lesson.key}")
    else:
        tail = "\n".join(output.strip().splitlines()[-12:])
        print(yellow("❌ 还没通过。最后 12 行：\n"))
        print(tail)
        print(dim("\n提示：TODO 的函数签名和验收断言就是规格；先让断言一条条变绿。"))


def cmd_done(lesson: Lesson, state: dict) -> None:
    state["done"][lesson.key] = date.today().isoformat()
    save_state(state)
    print(green(f"✅ 已标记完成：{lesson.key} {lesson.title}"))
    following = next_lesson(discover(), state)
    if following:
        print(f"下一课：{following.key} {following.title}")
        print(dim(f"python3 study.py run {following.key}"))


def cmd_note(lesson: Lesson, text: str) -> None:
    if not text.strip():
        raise SystemExit("笔记不能为空。")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with NOTES_FILE.open("a", encoding="utf-8") as handle:
        handle.write(f"\n## {date.today().isoformat()} · {lesson.key} {lesson.title}\n\n{text.strip()}\n")
    print(green(f"已记录到 {display_path(NOTES_FILE)}"))


def cmd_stats(lessons: list[Lesson], state: dict) -> None:
    print(f"\n {progress_line(lessons, state)}\n")
    for stage in sorted(STAGE_NAMES):
        group = [lesson for lesson in lessons if lesson.stage == stage]
        if not group:
            continue
        done = sum(1 for lesson in group if lesson.key in state["done"])
        width = 16
        filled = int(done / len(group) * width)
        bar = "█" * filled + "░" * (width - filled)
        print(f" 阶段 {stage} {STAGE_NAMES[stage]:<12} {bar} {done}/{len(group)}")
    passed_only = [key for key in state["passed"] if key not in state["done"]]
    if passed_only:
        print(f"\n 练习通过但未标记完成：{', '.join(sorted(passed_only))}")
    if NOTES_FILE.exists():
        print(f" 笔记：{display_path(NOTES_FILE)}")


def cmd_dashboard(lessons: list[Lesson], state: dict, open_browser: bool) -> None:
    done = sum(1 for lesson in lessons if lesson.key in state["done"])
    ratio = done / len(lessons) if lessons else 0
    rows = []
    current_stage = None
    cards: list[str] = []
    for lesson in lessons:
        if lesson.stage != current_stage:
            if cards:
                rows.append(f"<section><h2>阶段 {current_stage} · {html.escape(STAGE_NAMES.get(current_stage, ''))}</h2><div class='grid'>{''.join(cards)}</div></section>")
            cards = []
            current_stage = lesson.stage

        if lesson.key in state["done"]:
            mark, label = "done", "已完成"
        elif state["passed"].get(lesson.key):
            mark, label = "passed", "练习已过"
        else:
            mark, label = "todo", "未开始"

        examples = lesson.examples
        commands = []
        if examples:
            commands.append(f"python3 study.py run {lesson.key}")
        if lesson.exercise.exists():
            commands.append(f"python3 study.py check {lesson.key}")
        command_text = " && ".join(commands)
        cards.append(f"""
        <article class="card {mark}">
          <div class="card-top"><span class="dot"></span><span class="key">{html.escape(lesson.key)}</span>
            <span class="tag">{label}</span></div>
          <h3>{html.escape(lesson.title)}</h3>
          <p class="path">{html.escape(str(lesson.path.relative_to(ROOT)))}</p>
          <button onclick="navigator.clipboard.writeText('{html.escape(command_text)}')">复制命令</button>
        </article>""")
    if cards:
        rows.append(f"<section><h2>阶段 {current_stage} · {html.escape(STAGE_NAMES.get(current_stage, ''))}</h2><div class='grid'>{''.join(cards)}</div></section>")

    upcoming = next_lesson(lessons, state)
    today_card = (f"<div class='today'><strong>今天：{html.escape(upcoming.key + '  ' + upcoming.title)}</strong>"
                  f"<code>python3 study.py run {upcoming.key}</code></div>") if upcoming else "<div class='today'>全部完成 🎉</div>"

    document = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>学习驾驶舱</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, "PingFang SC", sans-serif;
         background: #0f1115; color: #e6e6e6; padding: 40px 32px 80px; }}
  h1 {{ font-size: 24px; margin: 0 0 8px; }}
  .sub {{ color: #8b93a1; margin-bottom: 24px; }}
  .bar {{ height: 10px; background: #20242d; border-radius: 999px; overflow: hidden; max-width: 520px; }}
  .bar > i {{ display: block; height: 100%; background: linear-gradient(90deg,#4f8cff,#7ee0b8);
             width: {ratio:.1%}; }}
  .today {{ margin: 24px 0 32px; padding: 16px 20px; border: 1px solid #2a3140; border-radius: 12px;
            background: #151922; }}
  .today code {{ display: inline-block; margin-left: 16px; color: #7ee0b8; }}
  section {{ margin-bottom: 36px; }}
  h2 {{ font-size: 15px; color: #9aa4b2; font-weight: 600; letter-spacing: .04em; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill,minmax(240px,1fr)); gap: 12px; }}
  .card {{ border: 1px solid #252b36; background: #141821; border-radius: 12px; padding: 14px 16px; }}
  .card.done {{ border-color: #2e6b4f; }}
  .card.passed {{ border-color: #6b5a2e; }}
  .card-top {{ display: flex; align-items: center; gap: 8px; font-size: 12px; color: #8b93a1; }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; background: #4a5261; }}
  .done .dot {{ background: #4bbf87; }} .passed .dot {{ background: #d9a441; }}
  .key {{ font-weight: 700; color: #e6e6e6; }}
  .tag {{ margin-left: auto; }}
  h3 {{ font-size: 15px; margin: 10px 0 6px; line-height: 1.4; }}
  .path {{ font-size: 11px; color: #5f6877; margin: 0 0 10px; }}
  button {{ font-size: 12px; background: #1e2531; color: #cfd6e2; border: 1px solid #2c3543;
            border-radius: 8px; padding: 6px 10px; cursor: pointer; }}
  button:hover {{ background: #27303f; }}
</style></head>
<body>
  <h1>学习驾驶舱</h1>
  <div class="sub">已完成 {done}/{len(lessons)} 课 · 当前阶段重点：真实模型循环与评估</div>
  <div class="bar"><i></i></div>
  {today_card}
  {''.join(rows)}
  <p class="sub">卡住超过 15 分钟就跳过；先跑起来，再读源码。</p>
</body></html>"""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    DASHBOARD.write_text(document, encoding="utf-8")
    print(green(f"已生成 {display_path(DASHBOARD)}"))
    if open_browser:
        webbrowser.open(DASHBOARD.as_uri())


def main() -> None:
    parser = argparse.ArgumentParser(description="学习驾驶舱")
    parser.add_argument("command", nargs="?", default="today",
                        choices=["today", "list", "run", "check", "done", "note", "stats", "dashboard"])
    parser.add_argument("lesson", nargs="?", help="课程号，例如 4.2")
    parser.add_argument("text", nargs="*", help="笔记内容")
    parser.add_argument("--pick", help="示例序号或文件名片段")
    parser.add_argument("--open", action="store_true", help="dashboard 生成后打开浏览器")
    args = parser.parse_args()

    lessons = discover()
    state = load_state()

    if args.command == "today":
        cmd_today(lessons, state)
    elif args.command == "list":
        cmd_list(lessons, state)
    elif args.command == "stats":
        cmd_stats(lessons, state)
    elif args.command == "dashboard":
        cmd_dashboard(lessons, state, args.open)
    else:
        if not args.lesson:
            raise SystemExit(f"用法：python3 study.py {args.command} <课程号>")
        lesson = find_lesson(lessons, args.lesson)
        if args.command == "run":
            cmd_run(lesson, args.pick)
        elif args.command == "check":
            cmd_check(lesson, state)
        elif args.command == "done":
            cmd_done(lesson, state)
        elif args.command == "note":
            cmd_note(lesson, " ".join(args.text))


if __name__ == "__main__":
    main()
