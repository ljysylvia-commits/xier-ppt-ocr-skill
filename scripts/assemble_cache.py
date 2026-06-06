#!/usr/bin/env python3
"""把 Agent 模式的分页 JSON 缓存组装成最终 Markdown/JSON/manifest。"""
import argparse
import glob
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pipeline import config, manifest, markdown  # noqa: E402


class ChineseHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix or "用法: ")


def _load_records(group):
    cache_dir = os.path.join(config.OCR_CACHE_DIR, group)
    files = sorted(glob.glob(os.path.join(cache_dir, "*.json")))
    records = []
    for path in files:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        if "index" not in rec:
            rec["index"] = int(os.path.splitext(os.path.basename(path))[0])
        rec.setdefault("page_id", f"{group}-{rec['index'] + 1:04d}")
        records.append(rec)
    records.sort(key=lambda r: r["index"])
    return records


def assemble_group(group, watermark_keywords=None):
    records = _load_records(group)
    if not records:
        raise RuntimeError(f"未找到该分组的 OCR 缓存记录：{group}")
    pdf_name = f"{group}.pdf"
    md_path, js_path = markdown.write_outputs(config.OUTPUTS_DIR, group, records, pdf_name)
    manifest_data = manifest.build_manifest(
        group=group,
        records=records,
        pdf_name=pdf_name,
        markdown_name=os.path.basename(md_path),
        json_name=os.path.basename(js_path),
        run_mode="agent",
        watermark_keywords=watermark_keywords or [],
        processed_images=[
            os.path.join(config.PROCESSED_DIR, group, f"{r['index']:04d}.jpg")
            for r in records
        ],
    )
    manifest_path = manifest.write_manifest(config.OUTPUTS_DIR, group, manifest_data)
    return md_path, js_path, manifest_path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="组装 Agent 模式 OCR 缓存",
        add_help=False,
        formatter_class=ChineseHelpFormatter,
    )
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--group", required=True, help="要组装的分组名称")
    parser.add_argument("--watermarks", default="", help="逗号分隔的已确认水印关键字")
    args = parser.parse_args(argv)
    watermark_keywords = [w.strip() for w in args.watermarks.split(",") if w.strip()]
    paths = assemble_group(args.group, watermark_keywords)
    print(json.dumps({"outputs": list(paths)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
