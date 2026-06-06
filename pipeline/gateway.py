"""AI Gateway 客户端：封装带重试的视觉对话调用。"""
import base64
import json
import ssl
import time
import urllib.request
import urllib.error

from . import config


def _img_to_data_uri(path: str) -> str:
    ext = path.lower().rsplit(".", 1)[-1]
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp",
            "bmp": "bmp", "tif": "tiff", "tiff": "tiff"}.get(ext, "jpeg")
    with open(path, "rb") as f:
        b = base64.b64encode(f.read()).decode()
    return f"data:image/{mime};base64,{b}"


def _ssl_context():
    if config.CA_BUNDLE:
        try:
            return ssl.create_default_context(cafile=config.CA_BUNDLE)
        except Exception as e:
            raise RuntimeError(
                f"CA bundle 无法使用：{config.CA_BUNDLE}。请检查 PIPE_CA_BUNDLE 路径，错误：{e}"
            )
    return ssl.create_default_context()


def _certificate_error_message(error):
    return (
        f"证书校验失败：{error}。当前 CA 来源为 {config.CA_BUNDLE_SOURCE}。"
        "如果使用内网或代理网关，请把对应 CA 证书保存为 pem 文件，"
        "并设置 PIPE_CA_BUNDLE 或 SSL_CERT_FILE 指向该文件。"
    )


def _http_error_message(code, body):
    if code in {401, 403}:
        return f"API Key 或模型权限错误：HTTP {code}: {body}"
    if code == 402 or "insufficient_balance" in body:
        return f"账号余额不足或套餐不可用：HTTP {code}: {body}"
    if code == 404:
        return f"API endpoint 不存在，请检查 AI_GATEWAY_BASE_URL 或 AI_GATEWAY_CHAT_COMPLETIONS_URL：HTTP {code}: {body}"
    if "model" in body.lower() and ("not" in body.lower() or "invalid" in body.lower()):
        return f"模型配置可能不正确，请检查 PIPE_VISION_MODEL：HTTP {code}: {body}"
    return f"HTTP {code}: {body}"


def vision_chat(image_path: str, prompt: str, model: str = None) -> str:
    """对单张图片做视觉问答，返回模型文本输出。带重试。"""
    if not config.GATEWAY_URL or not config.GATEWAY_KEY or not (model or config.VISION_MODEL):
        raise RuntimeError(
            "缺少 AI_GATEWAY_BASE_URL / AI_GATEWAY_CHAT_COMPLETIONS_URL、"
            "AI_GATEWAY_API_KEY 或 PIPE_VISION_MODEL。"
        )
    model = model or config.VISION_MODEL
    payload = {
        "model": model,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": _img_to_data_uri(image_path)}},
            ],
        }],
    }
    data = json.dumps(payload).encode()
    last_err = None
    context = _ssl_context()
    for attempt in range(1, config.OCR_MAX_RETRY + 1):
        try:
            req = urllib.request.Request(config.GATEWAY_URL, data=data, headers=config.HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=config.REQUEST_TIMEOUT, context=context) as r:
                j = json.load(r)
            return j["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            last_err = _http_error_message(e.code, body)
            if e.code in {400, 401, 402, 403, 404}:
                raise RuntimeError(last_err)
        except urllib.error.URLError as e:
            reason = getattr(e, "reason", e)
            if isinstance(reason, ssl.SSLCertVerificationError):
                raise RuntimeError(_certificate_error_message(reason))
            last_err = str(e)
        except ssl.SSLCertVerificationError as e:
            raise RuntimeError(_certificate_error_message(e))
        except Exception as e:  # noqa
            last_err = str(e)
        time.sleep(min(2 ** attempt, 10))
    raise RuntimeError(f"vision_chat 重试 {config.OCR_MAX_RETRY} 次后仍失败：{last_err}")
