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

DEFAULT_UPLOADS_DIR = os.path.join(ROOT, "uploads")
DEFAULT_OUTPUTS_DIR = os.path.join(ROOT, "outputs")
DEFAULT_TMP_DIR = os.path.join(ROOT, "tmp")
DEFAULT_EXTERNAL_OUTPUT_DIR_NAME = "ppt-ocr-output"
DEFAULT_EXTERNAL_TMP_DIR_NAME = "_tmp"

UPLOADS_DIR = DEFAULT_UPLOADS_DIR
OUTPUTS_DIR = DEFAULT_OUTPUTS_DIR
TMP_DIR = DEFAULT_TMP_DIR

# 中间产物目录
PROCESSED_DIR = os.path.join(TMP_DIR, "processed")   # 预处理后的图片
OCR_CACHE_DIR = os.path.join(TMP_DIR, "ocr_cache")   # 每页 OCR 结果缓存(JSON)
MANIFEST_PATH_BASE_DIR = ROOT

# 支持的图片扩展名
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}


def _expand_path(path):
    if not path:
        return ""
    return os.path.abspath(os.path.expanduser(path))


def configure_runtime_paths(input_dir=None, output_dir=None, work_dir=None):
    """按本次运行参数切换输入、输出和中间产物目录。

    不传 input/output/work 参数时保持旧合同：读取 Skill 根目录 uploads/，
    输出到 outputs/，中间产物写入 tmp/。
    """
    global UPLOADS_DIR, OUTPUTS_DIR, TMP_DIR, PROCESSED_DIR, OCR_CACHE_DIR, MANIFEST_PATH_BASE_DIR

    input_abs = _expand_path(input_dir) if input_dir else DEFAULT_UPLOADS_DIR
    output_abs = _expand_path(output_dir) if output_dir else (
        os.path.join(input_abs, DEFAULT_EXTERNAL_OUTPUT_DIR_NAME)
        if input_dir else DEFAULT_OUTPUTS_DIR
    )
    if work_dir:
        work_abs = _expand_path(work_dir)
    elif input_dir or output_dir:
        work_abs = os.path.join(output_abs, DEFAULT_EXTERNAL_TMP_DIR_NAME)
    else:
        work_abs = DEFAULT_TMP_DIR

    UPLOADS_DIR = input_abs
    OUTPUTS_DIR = output_abs
    TMP_DIR = work_abs
    PROCESSED_DIR = os.path.join(TMP_DIR, "processed")
    OCR_CACHE_DIR = os.path.join(TMP_DIR, "ocr_cache")
    MANIFEST_PATH_BASE_DIR = OUTPUTS_DIR if (input_dir or output_dir or work_dir) else ROOT
    return {
        "input_dir": UPLOADS_DIR,
        "output_dir": OUTPUTS_DIR,
        "work_dir": TMP_DIR,
        "processed_dir": PROCESSED_DIR,
        "ocr_cache_dir": OCR_CACHE_DIR,
        "manifest_path_base_dir": MANIFEST_PATH_BASE_DIR,
    }


def relpath(path, base):
    if not path:
        return ""
    try:
        return os.path.relpath(path, base)
    except ValueError:
        return str(path)


def relpath_from_output(path):
    return relpath(path, OUTPUTS_DIR)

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
