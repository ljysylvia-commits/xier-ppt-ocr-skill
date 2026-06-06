#!/usr/bin/env python3
"""环境探针：检测运行环境状态，输出 JSON 报告。"""
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def probe():
    result = {}
    from pipeline import config

    # 1. API Key
    result["local_env_exists"] = os.path.exists(os.path.join(ROOT, ".env"))
    result["api_key_available"] = bool(config.GATEWAY_KEY)
    result["gateway_base_set"] = bool(config.GATEWAY_BASE)
    result["gateway_url_set"] = bool(config.GATEWAY_URL)
    result["vision_model_set"] = bool(config.VISION_MODEL)
    result["ca_bundle_set"] = bool(config.CA_BUNDLE)
    result["ca_bundle_source"] = config.CA_BUNDLE_SOURCE
    result["ca_bundle_exists"] = (
        os.path.exists(config.CA_BUNDLE) if config.CA_BUNDLE else False
    )

    # 2. HEIF 支持
    try:
        import pillow_heif
        result["heif_support"] = True
    except ImportError:
        result["heif_support"] = False

    # 3. 依赖完整性
    missing = []
    for pkg in ["cv2", "PIL", "img2pdf", "numpy", "pillow_heif"]:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    result["deps_installed"] = len(missing) == 0
    result["missing_deps"] = missing

    # 4. uploads 扫描：优先复用 pipeline 的真实分组逻辑，避免探针和执行入口不一致。
    uploads = config.UPLOADS_DIR
    result["uploads_exists"] = os.path.isdir(uploads)
    try:
        from pipeline import organize
        groups = organize.discover_groups()
    except Exception:
        groups = _discover_groups_fallback(uploads, config.IMAGE_EXTS)
    result["uploads_groups"] = [name for name, _ in groups]
    result["uploads_count"] = {name: len(paths) for name, paths in groups}
    result["root_images_count"] = 0
    if os.path.isdir(uploads):
        result["root_images_count"] = len([
            f for f in os.listdir(uploads)
            if os.path.isfile(os.path.join(uploads, f))
            and os.path.splitext(f)[1].lower() in config.IMAGE_EXTS
        ])

    # 5. 配置固化文件
    cfg_path = os.path.join(ROOT, ".skill_config.json")
    result["config_exists"] = os.path.exists(cfg_path)
    result["config_complete"] = False
    result["ocr_mode"] = None
    if result["config_exists"]:
        try:
            with open(cfg_path, encoding="utf-8") as f:
                cfg = json.load(f)
            result["ocr_mode"] = cfg.get("ocr_mode")
            result["config_complete"] = (
                cfg.get("ocr_mode") in {"api", "agent"} and bool(cfg.get("configured_at"))
            )
        except Exception as e:
            result["config_error"] = str(e)

    return result


def _discover_groups_fallback(uploads, exts):
    """图片依赖不可导入时使用的轻量降级分组逻辑。"""
    if not os.path.isdir(uploads):
        return []
    subdir_groups = []
    root_images = []
    for entry in sorted(os.listdir(uploads)):
        full = os.path.join(uploads, entry)
        if os.path.isdir(full):
            imgs = [
                os.path.join(full, f)
                for f in os.listdir(full)
                if os.path.splitext(f)[1].lower() in exts
            ]
            if imgs:
                subdir_groups.append((entry, imgs))
        elif os.path.splitext(entry)[1].lower() in exts:
            root_images.append(full)
    groups = []
    if subdir_groups:
        groups.extend(subdir_groups)
        if root_images:
            groups.append(("_root", root_images))
    elif root_images:
        groups.append(("all", root_images))
    return groups


if __name__ == "__main__":
    print(json.dumps(probe(), ensure_ascii=False, indent=2))
