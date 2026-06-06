#!/usr/bin/env python3
"""校验生成的幻灯片 JSON 和 manifest 产物。"""
import argparse
import glob
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUTS_DIR = os.path.join(ROOT, "outputs")


class ChineseHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix or "用法: ")


def _is_deck_json(path):
    return path.endswith(".json") and not path.endswith(".deck_manifest.json")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validate_json(path):
    data = _load(path)
    errors = []
    warnings = []
    top_errors = data.get("errors")
    if isinstance(top_errors, list) and top_errors:
        for item in top_errors:
            page = item.get("page", "?") if isinstance(item, dict) else "?"
            reason = item.get("reason", item) if isinstance(item, dict) else item
            errors.append(f"第 {page} 页：OCR 错误：{reason}")
    slides = data.get("slides")
    if not isinstance(slides, list):
        errors.append("slides 必须是列表")
        slides = []
    page_count = data.get("page_count")
    if page_count != len(slides):
        errors.append(f"page_count 与 len(slides) 不一致：{page_count!r} != {len(slides)}")
    for i, slide in enumerate(slides, start=1):
        if not str(slide.get("transcription", "")).strip():
            warnings.append(f"第 {i} 页：transcription 为空")
        if "识别失败" in str(slide.get("transcription", "")):
            errors.append(f"第 {i} 页：存在 OCR 失败标记")
        for key in ("page", "title", "slide_type", "summary", "keywords", "tags"):
            if key not in slide:
                errors.append(f"第 {i} 页：缺少 {key}")
    md_path = os.path.splitext(path)[0] + ".md"
    if not os.path.exists(md_path):
        warnings.append(f"缺少同名 Markdown：{os.path.basename(md_path)}")
    manifest_path = os.path.splitext(path)[0] + ".deck_manifest.json"
    if os.path.exists(manifest_path):
        manifest = _load(manifest_path)
        if manifest.get("page_count") != len(slides):
            errors.append("manifest page_count 与 slides 数量不一致")
        failed_pages = manifest.get("failed_pages")
        if isinstance(failed_pages, list) and failed_pages:
            for item in failed_pages:
                page = item.get("page", "?") if isinstance(item, dict) else "?"
                reason = item.get("reason", item) if isinstance(item, dict) else item
                errors.append(f"manifest 第 {page} 页失败：{reason}")
    else:
        warnings.append(f"缺少 manifest：{os.path.basename(manifest_path)}")
    return errors, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="校验 PPT OCR 产物",
        add_help=False,
        formatter_class=ChineseHelpFormatter,
    )
    parser._positionals.title = "位置参数"
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--output-dir", help="要校验的输出目录；不传时使用 Skill 根目录 outputs/")
    parser.add_argument("paths", nargs="*", help="要校验的 JSON 产物")
    args = parser.parse_args(argv)
    output_dir = args.output_dir or OUTPUTS_DIR
    paths = args.paths or sorted(glob.glob(os.path.join(output_dir, "*.json")))
    paths = [p for p in paths if _is_deck_json(p)]
    if not paths:
        print("未找到幻灯片 JSON 产物。", file=sys.stderr)
        return 1
    total_errors = 0
    for path in paths:
        errors, warnings = validate_json(path)
        total_errors += len(errors)
        print(f"{path}: {len(errors)} 错误, {len(warnings)} 警告")
        for item in errors:
            print(f"  错误: {item}")
        for item in warnings:
            print(f"  警告: {item}")
    return 1 if total_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
