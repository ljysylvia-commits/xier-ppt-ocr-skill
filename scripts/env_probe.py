#!/usr/bin/env python3
"""环境探针：检测运行环境状态，输出 JSON 报告。"""
import argparse
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class ChineseHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix or "用法: ")


def probe(input_dir=None):
    result = {}
    from pipeline import config
    config.configure_runtime_paths(input_dir=input_dir)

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

    # 4. 输入目录扫描：优先复用 pipeline 的真实分组逻辑，避免探针和执行入口不一致。
    uploads = config.UPLOADS_DIR
    input_exists = os.path.isdir(uploads)
    result["input_exists"] = input_exists
    result["uploads_exists"] = input_exists
    result["input_dir"] = uploads
    result["output_dir"] = config.OUTPUTS_DIR
    result["work_dir"] = config.TMP_DIR
    try:
        from pipeline import organize
        groups = organize.discover_groups()
    except Exception:
        groups = _discover_groups_fallback(
            uploads,
            config.IMAGE_EXTS,
            default_uploads_dir=config.DEFAULT_UPLOADS_DIR,
            ignored_dirs={
                config.DEFAULT_EXTERNAL_OUTPUT_DIR_NAME,
                config.DEFAULT_EXTERNAL_TMP_DIR_NAME,
                os.path.basename(config.OUTPUTS_DIR),
                os.path.basename(config.TMP_DIR),
            },
        )
    input_groups = [name for name, _ in groups]
    input_count = {name: len(paths) for name, paths in groups}
    result["input_groups"] = input_groups
    result["input_count"] = input_count
    # 兼容旧版 Skill 指令和测试，后续可移除。
    result["uploads_groups"] = input_groups
    result["uploads_count"] = input_count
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


def _discover_groups_fallback(uploads, exts, default_uploads_dir=None, ignored_dirs=None):
    """图片依赖不可导入时使用的轻量降级分组逻辑。"""
    if not os.path.isdir(uploads):
        return []
    ignored_dirs = ignored_dirs or set()
    subdir_groups = []
    root_images = []
    for entry in sorted(os.listdir(uploads)):
        full = os.path.join(uploads, entry)
        if os.path.isdir(full):
            if entry in ignored_dirs or entry.startswith("."):
                continue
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
            if default_uploads_dir and os.path.abspath(uploads) == os.path.abspath(default_uploads_dir):
                groups.append(("_root", root_images))
            else:
                groups.append((_safe_group_name(os.path.basename(os.path.abspath(uploads))), root_images))
    elif root_images:
        if default_uploads_dir and os.path.abspath(uploads) == os.path.abspath(default_uploads_dir):
            groups.append(("all", root_images))
        else:
            groups.append((_safe_group_name(os.path.basename(os.path.abspath(uploads))), root_images))
    return groups


def _safe_group_name(name):
    return "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in name).strip("_") or "group"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="检测 PPT 照片 OCR Skill 运行环境",
        add_help=False,
        formatter_class=ChineseHelpFormatter,
    )
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--input-dir", help="要检查的照片文件夹；不传时检查 Skill 根目录 uploads/")
    args = parser.parse_args()
    print(json.dumps(probe(input_dir=args.input_dir), ensure_ascii=False, indent=2))
