"""第 6.5 课练习：部署前的配置与健康检查。

上线失败十次有八次不是模型问题，而是：
  1. 环境变量缺失/拼错（本地有 .env，容器里没有）
  2. 健康检查只返回 200，不检查依赖
  3. 把密钥打进了日志或镜像

完成三个 任务 后运行：
  python3 lessons/6.5-部署/answers/practice.py
"""

from __future__ import annotations

import math
from typing import Any

REQUIRED = ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL")
DEFAULTS = {"PORT": "8000", "LOG_LEVEL": "info", "REQUEST_TIMEOUT_S": "60"}


# ------------------------------------------------------------------ 任务 1
def load_config(env: dict[str, str]) -> dict[str, Any]:
    """校验并补全配置，返回配置字典。

    规则：
    - env 必须是字典；缺任何一个 REQUIRED → ValueError（信息里列出缺失项）。
    - 三个必填值去空白后不能为空 → ValueError。
    - DEEPSEEK_BASE_URL 必须以 http:// 或 https:// 开头 → ValueError。
    - PORT 必须是 1~65535 的整数；缺失用默认值。
    - REQUEST_TIMEOUT_S 必须是正数；缺失用默认值。
    - LOG_LEVEL 必须是 debug/info/warning/error 之一；缺失用默认值。
    - 返回值：三个必填原样（去空白）、PORT 为 int、REQUEST_TIMEOUT_S 为 float、
      LOG_LEVEL 为小写字符串；不包含其余键。
    """
    if not isinstance(env, dict):
        raise ValueError("env 必须是字典")
    missing = [key for key in REQUIRED if key not in env]
    if missing:
        raise ValueError("缺少配置：" + ", ".join(missing))
    for key in REQUIRED:
        if not isinstance(env[key], str) or not env[key].strip():
            raise ValueError(f"{key} 不能为空")
    config = {key: env[key].strip() for key in REQUIRED}
    if not config["DEEPSEEK_BASE_URL"].startswith(("https://", "http://")):
        raise ValueError("DEEPSEEK_BASE_URL 必须使用 HTTP 或 HTTPS")
    values = {key: env.get(key, default) for key, default in DEFAULTS.items()}
    if any(not isinstance(value, str) for value in values.values()):
        raise ValueError("环境变量值必须是字符串")
    port, timeout = int(values["PORT"]), float(values["REQUEST_TIMEOUT_S"])
    level = values["LOG_LEVEL"].strip().lower()
    if not 1 <= port <= 65535 or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("端口或请求超时无效")
    if level not in ("debug", "info", "warning", "error"):
        raise ValueError("不支持该日志等级")
    return {**config, "PORT": port, "REQUEST_TIMEOUT_S": timeout, "LOG_LEVEL": level}


# ------------------------------------------------------------------ 任务 2
def health_payload(checks: dict[str, bool]) -> dict[str, Any]:
    """生成健康检查响应。

    规则：
    - checks 必须是非空字典，值必须是布尔 → ValueError。
    - 全部 True：{"status": "ok", "failed": []}
    - 有 False：{"status": "degraded", "failed": [按字典顺序的失败项]}
    """
    if not isinstance(checks, dict) or not checks or any(type(status) is not bool for status in checks.values()):
        raise ValueError("至少需要一个布尔型检查结果")
    failed = [key for key, status in checks.items() if not status]
    return {"status": "degraded" if failed else "ok", "failed": failed}


# ------------------------------------------------------------------ 任务 3
def mask_config(config: dict[str, Any]) -> dict[str, Any]:
    """返回脱敏后的配置，用于启动日志。

    - 键名包含 KEY / TOKEN / SECRET / PASSWORD（不区分大小写）且值为非空字符串
      → 替换成 "***"。
    - 其他值原样保留（浅拷贝即可）。
    - 不修改输入。
    """
    secret_fields = ("KEY", "TOKEN", "SECRET", "PASSWORD")
    return {
        key: "***" if isinstance(value, str) and value and any(name in key.upper() for name in secret_fields) else value
        for key, value in config.items()
    }


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    base_env = {
        "DEEPSEEK_API_KEY": "sk-test-123456",
        "DEEPSEEK_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-chat",
    }
    config = load_config(base_env)
    assert config["PORT"] == 8000
    assert config["REQUEST_TIMEOUT_S"] == 60.0
    assert config["LOG_LEVEL"] == "info"
    assert config["DEEPSEEK_MODEL"] == "deepseek-chat"

    custom = load_config({**base_env, "PORT": "9000", "LOG_LEVEL": "DEBUG",
                          "REQUEST_TIMEOUT_S": "12.5", "IGNORED": "x"})
    assert custom["PORT"] == 9000 and custom["LOG_LEVEL"] == "debug"
    assert custom["REQUEST_TIMEOUT_S"] == 12.5
    assert "IGNORED" not in custom

    for bad_env in (
        {"DEEPSEEK_API_KEY": "k", "DEEPSEEK_BASE_URL": "https://x"},
        {**base_env, "DEEPSEEK_API_KEY": "   "},
        {**base_env, "DEEPSEEK_BASE_URL": "ftp://x"},
        {**base_env, "PORT": "0"},
        {**base_env, "PORT": "abc"},
        {**base_env, "REQUEST_TIMEOUT_S": "-1"},
        {**base_env, "LOG_LEVEL": "verbose"},
    ):
        try:
            load_config(bad_env)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_env}")

    # ---------- health
    assert health_payload({"db": True, "cache": True}) == {"status": "ok", "failed": []}
    assert health_payload({"db": True, "cache": False, "llm": False}) == \
        {"status": "degraded", "failed": ["cache", "llm"]}
    for bad_checks in ({}, {"db": "yes"}):
        try:
            health_payload(bad_checks)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_checks}")

    # ---------- mask_config
    raw = {"DEEPSEEK_API_KEY": "sk-test-123456", "DEEPSEEK_MODEL": "deepseek-chat",
           "auth_token": "abc", "Secret": "", "PORT": 8000}
    masked = mask_config(raw)
    assert masked["DEEPSEEK_API_KEY"] == "***"
    assert masked["auth_token"] == "***"
    assert masked["Secret"] == "", "空值不必打码"
    assert masked["DEEPSEEK_MODEL"] == "deepseek-chat" and masked["PORT"] == 8000
    assert raw["DEEPSEEK_API_KEY"] == "sk-test-123456", "不得修改输入"

    print("验收通过 ✅")
