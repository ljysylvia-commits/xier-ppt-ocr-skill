#!/usr/bin/env python3
"""API 模式预检：验证 .env、endpoint、证书、Key、模型和视觉输入是否可用。"""
import argparse
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pipeline import config, gateway  # noqa: E402


class ChineseHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix or "用法: ")


def _make_probe_image(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (960, 540), "white")
        draw = ImageDraw.Draw(img)
        try:
            font_title = ImageFont.truetype("/System/Library/Fonts/PingFang.ttc", 42)
            font_body = ImageFont.truetype("/System/Library/Fonts/PingFang.ttc", 26)
        except Exception:
            font_title = ImageFont.load_default()
            font_body = ImageFont.load_default()
        draw.rectangle((30, 30, 930, 510), outline=(20, 90, 160), width=4)
        draw.text((70, 70), "API 预检测试页", fill=(20, 40, 80), font=font_title)
        for i, line in enumerate([
            "目标：验证视觉模型 API 是否可用",
            "输入：合成幻灯片图片",
            "输出：中文 JSON 结果",
        ]):
            draw.text((90, 170 + i * 60), "- " + line, fill=(30, 30, 30), font=font_body)
        img.save(path, quality=90)
        return path
    except Exception:
        # 兜底写入 1x1 PNG，避免 Pillow 缺失时预检直接无法运行。
        import base64
        png_path = os.path.splitext(path)[0] + ".png"
        png = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
            "/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
        )
        with open(png_path, "wb") as f:
            f.write(base64.b64decode(png))
        return png_path


def _classify_error(text):
    lowered = text.lower()
    if "缺少 ai_gateway" in lowered or "pipe_vision_model" in lowered:
        return "missing_config"
    if "certificate" in lowered or "证书校验失败" in text or "ca bundle" in lowered:
        return "certificate"
    if "insufficient_balance" in lowered or "余额不足" in text or "http 402" in lowered:
        return "insufficient_balance"
    if "http 401" in lowered or "http 403" in lowered or "权限" in text:
        return "auth_or_permission"
    if "http 404" in lowered or "endpoint" in lowered:
        return "endpoint"
    if (
        "image_url" in lowered
        or "vision" in lowered
        or "multimodal" in lowered
        or "multi-modal" in lowered
        or "不支持图片" in text
        or "不支持视觉" in text
    ):
        return "model"
    if "model" in lowered and ("not" in lowered or "invalid" in lowered or "模型" in text):
        return "model"
    if "parameter" in lowered and ("invalid" in lowered or "参数" in text):
        return "model"
    if "nodename" in lowered or "name or service" in lowered or "dns" in lowered:
        return "network_or_dns"
    return "unknown"


def _hint_for_error(error_type, report):
    gateway_url = report.get("gateway_url", "")
    if error_type == "endpoint":
        if "/api/v1/chat/completions" in gateway_url:
            return (
                "当前 endpoint 包含 /api/v1/chat/completions。GLM、Doubao、Kimi、Qwen "
                "通常直接使用服务商 base URL 加 /chat/completions；请检查 "
                "AI_GATEWAY_BASE_URL 或 AI_GATEWAY_CHAT_COMPLETIONS_URL。"
            )
        return (
            "请确认 AI_GATEWAY_BASE_URL 是服务商给出的 OpenAI-compatible base URL，"
            "或直接填写 AI_GATEWAY_CHAT_COMPLETIONS_URL 完整 endpoint。"
        )
    if error_type == "model":
        return (
            "请确认 PIPE_VISION_MODEL 填写的是支持 image_url 图片输入的视觉模型。"
            "如果 provider 对 thinking、temperature 等参数有额外限制，本 Skill 默认不传这些参数；"
            "仍报错时优先更换视觉模型或使用服务商推荐的模型 ID。"
        )
    if error_type == "auth_or_permission":
        return "请检查 API Key 是否有效、当前账号是否开通该模型，以及模型是否有视觉权限。"
    if error_type == "insufficient_balance":
        return "请检查账号余额、套餐额度或调用限额。"
    if error_type == "certificate":
        return "公网 API 通常不需要手动证书配置；内网或代理网关才需要设置 PIPE_CA_BUNDLE。"
    if error_type == "network_or_dns":
        return "请检查网络、DNS、代理或 base URL 域名是否可访问。"
    if error_type == "missing_config":
        return "请在 Skill 根目录 .env 中填写 AI_GATEWAY_BASE_URL、AI_GATEWAY_API_KEY、PIPE_VISION_MODEL 三行主配置。"
    return "请查看 message 中的 provider 返回内容，并优先确认 endpoint、Key、模型 ID 是否正确。"


def _base_report():
    return {
        "local_env_exists": os.path.exists(os.path.join(ROOT, ".env")),
        "gateway_base_set": bool(config.GATEWAY_BASE),
        "gateway_url_set": bool(config.GATEWAY_URL),
        "gateway_url": config.GATEWAY_URL,
        "api_key_available": bool(config.GATEWAY_KEY),
        "vision_model_set": bool(config.VISION_MODEL),
        "vision_model": config.VISION_MODEL,
        "ca_bundle_source": config.CA_BUNDLE_SOURCE,
        "ca_bundle_set": bool(config.CA_BUNDLE),
        "ca_bundle_exists": os.path.exists(config.CA_BUNDLE) if config.CA_BUNDLE else False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="预检 API 模式是否可用",
        add_help=False,
        formatter_class=ChineseHelpFormatter,
    )
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--no-network", action="store_true", help="只检查配置，不发起 API 请求")
    args = parser.parse_args(argv)

    report = _base_report()
    if (
        not report["gateway_url_set"]
        or not report["api_key_available"]
        or not report["vision_model_set"]
    ):
        report.update({
            "status": "blocked",
            "error_type": "missing_config",
            "message": (
                "缺少 AI_GATEWAY_BASE_URL / AI_GATEWAY_CHAT_COMPLETIONS_URL、"
                "AI_GATEWAY_API_KEY 或 PIPE_VISION_MODEL。"
            ),
        })
        report["hint"] = _hint_for_error(report["error_type"], report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    if args.no_network:
        report.update({
            "status": "config_only",
            "message": "已跳过网络请求；仅完成本地配置检查。",
        })
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    image_path = os.path.join(config.TMP_DIR, "api_probe", "probe.jpg")
    image_path = _make_probe_image(image_path)
    prompt = (
        "请识别图片内容，只输出一个 JSON 对象，不要使用代码块。"
        "字段：title、transcription、summary、keywords。全部用中文。"
    )
    try:
        response = gateway.vision_chat(image_path, prompt)
        report.update({
            "status": "pass",
            "message": "API 预检通过。",
            "response_preview": response[:240],
        })
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except Exception as e:
        message = str(e)
        report.update({
            "status": "failed",
            "error_type": _classify_error(message),
            "message": message,
        })
        report["hint"] = _hint_for_error(report["error_type"], report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
