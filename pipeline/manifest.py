"""为下游 Agent 生成整组幻灯片的 manifest。"""
import json
import os
from datetime import datetime

from . import config


def _rel(path):
    if not path:
        return ""
    try:
        return os.path.relpath(path, config.ROOT)
    except ValueError:
        return str(path)


def _is_failed(record):
    text = str(record.get("transcription", ""))
    return bool(record.get("_error") or record.get("_parse_failed") or "识别失败" in text)


def build_manifest(
    group,
    records,
    pdf_name,
    markdown_name,
    json_name,
    run_mode,
    watermark_keywords=None,
    source_images=None,
    processed_images=None,
):
    source_images = source_images or []
    processed_images = processed_images or []
    failed_pages = [
        {
            "page": int(r.get("index", 0)) + 1,
            "page_id": r.get("page_id") or f"{group}-{int(r.get('index', 0)) + 1:04d}",
            "reason": r.get("_error") or ("parse_failed" if r.get("_parse_failed") else "ocr_failed"),
        }
        for r in records
        if _is_failed(r)
    ]
    return {
        "schema_version": "1.0",
        "group": group,
        "input_type": "ppt_photos",
        "run_mode": run_mode,
        "page_count": len(records),
        "outputs": {
            "pdf": _rel(os.path.join(config.OUTPUTS_DIR, pdf_name)) if pdf_name else "",
            "markdown": _rel(os.path.join(config.OUTPUTS_DIR, markdown_name)),
            "json": _rel(os.path.join(config.OUTPUTS_DIR, json_name)),
        },
        "source_images": [_rel(p) for p in source_images],
        "processed_images": [_rel(p) for p in processed_images],
        "watermark_keywords": watermark_keywords or [],
        "failed_pages": failed_pages,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "privacy_notice": (
            "API 模式可能会把图片发送到已配置的视觉模型服务商。"
        ),
    }


def write_manifest(out_dir, group, manifest_data):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{group}.deck_manifest.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, ensure_ascii=False, indent=2)
    return path
