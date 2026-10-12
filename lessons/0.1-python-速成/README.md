# 第 0.1 课：Python 速成（AI 开发所需子集）

> 前置：有 JS/TS 编程经验
> 本课形式：解释 → 示例 → 测验

## 本课目标

学完本课你应该能：

1. 读懂 Python 代码（缩进、数据结构、函数、类、异常）。
2. 用 Python 读写 JSON、处理字符串与列表 —— AI 开发 80% 的日常。
3. 知道 `pip`、`venv` 怎么用，能装第三方包（后续课程大量依赖）。

---

## 一、解释：Python 与 JS/TS 的核心差异

### 1.1 语法骨架对照

| 概念 | JavaScript / TypeScript | Python |
| --- | --- | --- |
| 代码块 | 花括号 `{}` | 冒号 + 缩进（4 空格） |
| 变量声明 | `let x = 1; const y = 2;` | `x = 1`（无 const，全可变） |
| 命名风格 | camelCase | snake_case（社区惯例） |
| 类型 | 可加 TS 注解 | 动态类型，可选注解 |
| 函数 | `function f(a) {}` / `const f = (a) => {}` | `def f(a):` |
| 匿名函数 | 箭头函数 | `lambda a: 表达式` |
| 字符串模板 | `` `${name}` `` | `f"{name}"`（f-string） |
| 真/假 | `true/false` | `True/False`（大写） |
| 空值 | `null` / `undefined` | `None` |
| 逻辑 | `&&` `\|\|` `!` | `and` `or` `not` |
| 注释 | `//` `/* */` | `#` |

### 1.2 数据结构对照

| 场景 | JavaScript | Python |
| --- | --- | --- |
| 有序可变序列 | `Array` | `list`：`[1, 2, 3]` |
| 键值对 | `Object` / `Map` | `dict`：`{"role": "user"}` |
| 不可变序列 | 无直接对应 | `tuple`：`(1, 2)` |
| 去重集合 | `Set` | `set`：`{1, 2, 3}` |

常用操作对照（假设 `msgs` 是消息列表）：

```js
// JS
const roles = msgs.map(m => m.role);           // 映射
const users = msgs.filter(m => m.role === "user"); // 过滤
const total = msgs.reduce((s, m) => s + (m.content || "").length, 0); // 归约
const byRole = {};                              // 分组统计
for (const m of msgs) byRole[m.role] = (byRole[m.role] || 0) + 1;
```

```python
# Python
roles = [m["role"] for m in msgs]                        # 列表推导（map）
users = [m for m in msgs if m["role"] == "user"]         # 列表推导（filter）
total = sum(len(m.get("content", "")) for m in msgs)     # sum + 生成器
by_role = {}                                             # 分组统计
for m in msgs:
    by_role[m["role"]] = by_role.get(m["role"], 0) + 1
```

要点：

- **列表推导** `[表达式 for x in 列表 if 条件]` 是 Python 最常用的惯用法，等价于 `map` + `filter`。
- **`dict.get(key, 默认值)`** 等价于 `obj[key] ?? 默认值`，但注意 `dict[key]` 访问不存在的 key 会抛 `KeyError`（类似 JS 直接访问会得到 `undefined`，但 Python 更严格）。
- **`m["role"]` vs `m.role`**：Python 的 dict 用方括号取值；类实例属性才用点号。

### 1.3 字符串、切片与内置函数

```python
text = "  Hello, AI Agent  "
text.strip().lower()                     # "hello, ai agent"
text.split(",")                          # ["  Hello", " AI Agent  "]
", ".join(["a", "b"])                    # "a, b"
text[::-1]                               # 反转字符串（切片）
name = "Li"
print(f"Hello {name}")                   # f-string

len(text)                                # 长度
max(roles, key=len)                      # 按长度取最大（等价 JS 的 reduce 比较）
sorted(roles)                            # 排序
any(x > 10 for x in [1, 20])             # True，等价 .some()
all(x > 0 for x in [1, 20])              # True，等价 .every()
```

切片 `s[start:end:step]` 是 Python 特色：`s[-1]` 取最后一个，`s[1:3]` 取下标 1~2，`s[::-1]` 反转。

### 1.4 函数与类型注解

```python
def count_chars(text: str, with_space: bool = False) -> int:
    """统计字符数。类型注解只是提示，不强制。"""
    return len(text) if with_space else len(text.replace(" ", ""))
```

注解 `text: str` / `-> int` 类似 TS 的类型标注，但**运行时不做检查**，只是给人、给 IDE、给后续工具用的。默认参数 `with_space=False` 等价 JS 的 `function f(text, with_space = false)`。

### 1.5 类（后续写工具时会用到）

```python
class ChatMessage:
    def __init__(self, role: str, content: str):
        self.role = role
        self.content = content

    def summary(self) -> str:
        return f"[{self.role}] {self.content[:20]}"

msg = ChatMessage("user", "你好，介绍一下你自己")
print(msg.summary())   # [user] 你好，介绍一下你自己
```

`__init__` 就是构造函数（注意两边各两个下划线），`self` 等价 JS 的 `this`，但必须显式写在参数里。

### 1.6 异常处理

```python
try:
    data = json.loads(raw)
except json.JSONDecodeError as err:
    print(f"JSON 解析失败: {err}")
else:
    print("解析成功")      # 无异常时执行
finally:
    print("总会执行")      # 清理资源
```

对应 JS 的 `try/catch/finally`；`raise ValueError("...")` 对应 `throw new Error("...")`。

### 1.7 模块与包管理

```bash
# 创建虚拟环境（等价 npm 项目里 node_modules 的隔离）
python3 -m venv .venv

# 激活（macOS / Linux）
source .venv/bin/activate

# 安装依赖（等价 npm install）
pip install openai

# 记录依赖（等价 package.json）
pip freeze > requirements.txt
```

```python
# 导入
import json                                   # 等价 const json = require("json")
from pathlib import Path                      # 等价解构导入
from typing import Optional                   # 类型
```

约定：`if __name__ == "__main__":` 表示"只有直接运行本文件时才执行"，被 import 时不执行 —— 类似区分"命令行入口"与"被引用模块"。

---

## 二、示例：json_stats.py（对照讲解）

示例文件：[examples/json_stats.py](examples/json_stats.py)，配套数据 [examples/messages.json](examples/messages.json)。

运行：

```bash
cd lessons/0.1-python-速成/examples
python3 json_stats.py
```

代码逐段讲解：

```python
import json
import sys
from pathlib import Path
```

标准库导入：`json` 处理 JSON，`Path` 提供跨平台文件读写。

```python
def load_messages(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("JSON 顶层必须是数组")
    return data
```

`read_text()` 一次读入整个文件，`json.loads` 解析；`isinstance` 等价 JS 的 `Array.isArray`；`raise ValueError` 抛错。

```python
roles = [m.get("role", "unknown") for m in messages]
```

列表推导 + `dict.get` 默认值 —— 等价 `messages.map(m => m.role ?? "unknown")`。

```python
role_count = {}
for role in roles:
    role_count[role] = role_count.get(role, 0) + 1
```

分组统计，这是 AI 开发里非常常见的模式（统计角色、统计工具名、统计标签）。

```python
has_tool_calls = any("tool_calls" in m for m in messages)
print(f"包含工具调用: {'是' if has_tool_calls else '否'}")
```

生成器 + `any` + 三元表达式 + f-string，一行完成判断与输出。

```python
longest = max(messages, key=lambda m: len(m.get("content", "") or ""))
```

`max(iterable, key=函数)` 是"按某属性取最大"的惯用法，等价 JS 的 `reduce` 比较。

---

## 三、测验

### 选择题（说出答案并解释原因）

1. `fruits = ["apple", "banana", "cherry"]`，取最后一个元素：`fruits[-1]`、`fruits.last()`、`fruits[len]`、`fruits.pop()` 哪个正确？为什么不建议用 `pop()`？
2. `d = {"role": "user"}`，安全读取可能不存在的 key：`d.role`、`d["role"]`、`d.get("content", "")` 哪个最好？`d["content"]` 会发生什么？
3. 以下哪个是合法的 f-string：`f"你好 {name}"`、`f"你好 ${name}"`、`f'你好 ${name}'`、`"你好 {name}"`？
4. 下列哪个不是 Python 内置数据结构：`list`、`dict`、`Map`、`tuple`？
5. 为什么 AI 项目通常用 `venv` 而不是直接把包装到全局？说出至少两个原因。

### 编程题

**题 1（改写）**：把下面 JS 改写成等价 Python（用列表推导）：

```js
const messages = [
  { role: "user", content: "你好" },
  { role: "assistant", content: "你好，有什么可以帮你？" },
  { role: "user", content: "帮我总结这段文字" },
];
const longMessages = messages.filter(m => (m.content || "").length > 5);
console.log(longMessages.map(m => m.role).join(", "));
```

```python
messages = [
  { "role": "user", "content": "你好" },
  { "role": "assistant", "content": "你好，有什么可以帮你？" },
  { "role": "user", "content": "帮我总结这段文字" },
]
longMessages = [m for m in messages if len(m.get("content", "")) > 5]
print(", ".join(m.get("content", "") for m in longMessages))
```

**题 2（小工具）**：写一个函数 `count_words(text: str) -> dict`，统计每个单词出现次数（忽略大小写、忽略标点），然后读入 `examples/messages.json`，统计所有 `content` 里出现最多的 3 个词并打印。

验收标准：

- 两个脚本都能直接 `python3 xxx.py` 运行。
- 使用 f-string 输出结果。
- 函数带类型注解。
- 用到 `dict.get` 或 `collections.Counter`。

完成后把代码贴给我，我批改并讲评。

```python
import json
import sys
from pathlib import Path

def load_messages(path: str) -> list[dict]:
    """读取 JSON 文件，返回消息列表。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("JSON 顶层必须是数组")
    return data

def count_words(text: str) -> dict:
    words = text.split(" ")
    count_word = {}
    for word in words
        count_word[word] = count_word.get(word, 0) + 1
    return count_word

def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "examples/messages.json"
    messages = load_messages(path)

    count_word_all = {}
    for message in messages
        count_word = count_words(message.get("content", ""))
        for word in count_word
            count_word_all[word] = count_word_all.get(word, 0) + count_word[word]
    print(sorted(count_word_all.items(), key=lambda x: x[1], reverse=True)[:3])

if __name__ == "__main__":
    main()
```
