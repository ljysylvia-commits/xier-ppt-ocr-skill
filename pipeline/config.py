"""全局配置：路径、模型、并发等。可通过环境变量或本地 .env 覆盖。"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_CONFIG_PATH = os.path.join(ROOT, ".skill_config.json")
LOCAL_ENV_PATH = os.path.join(ROOT, ".env")


def _strip_env_value(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _load_local_env():
    """读取 Skill 根目录下的本地 .env；不会覆盖已存在的系统环境变量。"""
    if not os.path.exists(LOCAL_ENV_PATH):
        return
    try:
        with open(LOCAL_ENV_PATH, encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("export "):
                    line = line[len("export "):].strip()
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                if key:
                    os.environ.setdefault(key, _strip_env_value(value))
    except Exception:
        pass


_load_local_env()


def _load_skill_config():
    """读取 .skill_config.json 配置文件（首次引导后生成）。"""
    if os.path.exists(SKILL_CONFIG_PATH):
        try:
            with open(SKILL_CONFIG_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


_SKILL_CFG = _load_skill_config()

UPLOADS_DIR = os.path.join(ROOT, "uploads")
OUTPUTS_DIR = os.path.join(ROOT, "outputs")
TMP_DIR = os.path.join(ROOT, "tmp")

# 中间产物目录
PROCESSED_DIR = os.path.join(TMP_DIR, "processed")   # 预处理后的图片
OCR_CACHE_DIR = os.path.join(TMP_DIR, "ocr_cache")   # 每页 OCR 结果缓存(JSON)

# 支持的图片扩展名
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}

# ---- AI Gateway ----
GATEWAY_BASE = os.environ.get("AI_GATEWAY_BASE_URL", "").rstrip("/")
GATEWAY_KEY = os.environ.get("AI_GATEWAY_API_KEY", "")
GATEWAY_CHAT_COMPLETIONS_URL = os.environ.get("AI_GATEWAY_CHAT_COMPLETIONS_URL", "").strip()
GATEWAY_CHAT_COMPLETIONS_PATH = os.environ.get("AI_GATEWAY_CHAT_COMPLETIONS_PATH", "").strip()


def _build_gateway_url(base, explicit_url, explicit_path):
    if explicit_url:
        return explicit_url.rstrip("/")
    if not base:
        return ""
    base = base.rstrip("/")
    if explicit_path:
        return base + "/" + explicit_path.lstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


GATEWAY_URL = _build_gateway_url(
    GATEWAY_BASE,
    GATEWAY_CHAT_COMPLETIONS_URL,
    GATEWAY_CHAT_COMPLETIONS_PATH,
)


def _resolve_ca_bundle():
    explicit = (
        os.environ.get("PIPE_CA_BUNDLE")
        or os.environ.get("SSL_CERT_FILE")
        or os.environ.get("REQUESTS_CA_BUNDLE")
        or ""
    )
    if explicit:
        return explicit, "explicit"
    try:
        import certifi
        return certifi.where(), "certifi"
    except Exception:
        return "", "python-default"


CA_BUNDLE, CA_BUNDLE_SOURCE = _resolve_ca_bundle()
VISION_MODEL = os.environ.get("PIPE_VISION_MODEL", "").strip()
# Python 请求必须带 UA，否则被网关 WAF 拦截(403)。
HTTP_HEADERS = {
    "Authorization": "Bearer " + GATEWAY_KEY,
    "Content-Type": "application/json",
    "User-Agent": "ppt-ocr-skill/1.0",
}

# ---- 行为参数 ----
OCR_CONCURRENCY = int(os.environ.get("PIPE_OCR_CONCURRENCY", "5"))   # OCR 并发数
OCR_MAX_RETRY = int(os.environ.get("PIPE_OCR_MAX_RETRY", "3"))       # 单页重试次数
REQUEST_TIMEOUT = int(os.environ.get("PIPE_REQUEST_TIMEOUT", "120")) # 秒
# 预处理时图片最长边缩放上限(像素)；过大图片会拖慢且无必要。0=不缩放
MAX_EDGE = int(os.environ.get("PIPE_MAX_EDGE", "2200"))
# 是否启用透视/裁边校正(对屏幕投影类照片有效，纸质翻拍效果更好)
ENABLE_DESKEW = os.environ.get("PIPE_DESKEW", "1") == "1"

# ---- Skill 配置（来自 .skill_config.json）----
# watermark_keywords 不在此处，它是运行时参数（每次预扫描+用户确认）
# summary 固定为通用摘要模式，无需配置
OCR_MODE = _SKILL_CFG.get("ocr_mode", "api")
