#!/usr/bin/env python3
"""验证 OpenAI-compatible gateway endpoint 拼接规则。"""
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pipeline.config import _build_gateway_url  # noqa: E402


CASES = [
    (
        "minimax",
        "https://api.minimaxi.com/v1",
        "",
        "",
        "https://api.minimaxi.com/v1/chat/completions",
    ),
    (
        "kimi-cn",
        "https://api.moonshot.cn/v1",
        "",
        "",
        "https://api.moonshot.cn/v1/chat/completions",
    ),
    (
        "qwen-cn",
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "",
        "",
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
    ),
    (
        "qwen-intl",
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "",
        "",
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
    ),
    (
        "glm",
        "https://open.bigmodel.cn/api/paas/v4",
        "",
        "",
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
    ),
    (
        "doubao",
        "https://ark.cn-beijing.volces.com/api/v3",
        "",
        "",
        "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
    ),
    (
        "full-endpoint",
        "https://ignored.example.com",
        "https://gateway.example.com/custom/chat/completions",
        "",
        "https://gateway.example.com/custom/chat/completions",
    ),
    (
        "base-already-endpoint",
        "https://gateway.example.com/v1/chat/completions",
        "",
        "",
        "https://gateway.example.com/v1/chat/completions",
    ),
    (
        "custom-path",
        "https://gateway.example.com",
        "",
        "/api/v1/chat/completions",
        "https://gateway.example.com/api/v1/chat/completions",
    ),
]


def main():
    failed = []
    for name, base, explicit_url, explicit_path, expected in CASES:
        actual = _build_gateway_url(base, explicit_url, explicit_path)
        status = "通过" if actual == expected else "失败"
        print(f"{name}: {status} -> {actual}")
        if actual != expected:
            failed.append((name, expected, actual))
    if failed:
        print("\n失败用例：", file=sys.stderr)
        for name, expected, actual in failed:
            print(f"- {name}: expected={expected} actual={actual}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
