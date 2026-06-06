"""把每页 OCR 结构化结果组装成 (1) 人读 Markdown 和 (2) 机读 JSON。"""
import json
import os
from datetime import datetime


def _fmt_list(xs):
    xs = [str(x).strip() for x in (xs or []) if str(x).strip()]
    return "、".join(xs) if xs else "—"


def _is_failed(r):
    text = str(r.get("transcription", ""))
    return bool(r.get("_error") or r.get("_parse_failed") or "识别失败" in text)


def build_markdown(group: str, records, pdf_name: str) -> str:
    n = len(records)
    failed = [r for r in records if _is_failed(r)]
    lines = []
    lines.append(f"# 会议幻灯片整理：{group}")
    lines.append("")
    lines.append(f"- 幻灯片页数：**{n}**")
    lines.append(f"- 关联 PDF：`{pdf_name}`")
    lines.append(f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("")
    lines.append("## 文档概览")
    lines.append("")
    first_titles = [
        (r.get("title") or "").strip()
        for r in records[:8]
        if (r.get("title") or "").strip()
    ]
    if first_titles:
        lines.append("前几页主题：" + " / ".join(first_titles))
    else:
        lines.append("本文件按页保留 OCR 转写、摘要、关键词和来源图片。")
    lines.append("")
    lines.append("## 处理报告")
    lines.append("")
    lines.append(f"- 失败页数：{len(failed)}")
    if failed:
        failed_pages = [str(int(r.get("index", 0)) + 1) for r in failed]
        lines.append(f"- 失败页：{', '.join(failed_pages)}")
    lines.append("")
    # 目录
    lines.append("## 目录")
    for r in records:
        title = (r.get("title") or "(无标题)").strip()
        lines.append(f"- 第 {r['index']+1} 页　{title}")
    lines.append("")
    lines.append("---")
    lines.append("")
    for r in records:
        idx1 = r["index"] + 1
        title = (r.get("title") or "(无标题)").strip()
        lines.append(f"## 第 {idx1} 页　{title}")
        lines.append("")
        meta = (f"**类型**：{r.get('slide_type','其它')}　"
                f"**关键词**：{_fmt_list(r.get('keywords'))}　"
                f"**标签**：{_fmt_list(r.get('tags'))}")
        lines.append(meta)
        lines.append("")
        summary = (r.get("summary") or "").strip()
        if summary:
            lines.append(f"> 摘要：{summary}")
            lines.append("")
        lines.append("**原文识别：**")
        lines.append("")
        lines.append((r.get("transcription") or "").strip() or "_(无可识别文字)_")
        lines.append("")
        src = r.get("source_file", "")
        if src:
            lines.append(f"<sub>来源图片：{src}</sub>")
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)


def build_json(group: str, records, pdf_name: str) -> dict:
    failed = [r for r in records if _is_failed(r)]
    return {
        "schema_version": "1.0",
        "group": group,
        "pdf": pdf_name,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "page_count": len(records),
        "errors": [
            {
                "page": int(r.get("index", 0)) + 1,
                "page_id": r.get("page_id") or f"{group}-{int(r.get('index', 0)) + 1:04d}",
                "reason": r.get("_error") or ("parse_failed" if r.get("_parse_failed") else "ocr_failed"),
            }
            for r in failed
        ],
        "warnings": [],
        "slides": [
            {
                "page": r["index"] + 1,
                "page_id": r.get("page_id") or f"{group}-{r['index'] + 1:04d}",
                "title": r.get("title", ""),
                "slide_type": r.get("slide_type", "其它"),
                "summary": r.get("summary", ""),
                "keywords": r.get("keywords", []),
                "tags": r.get("tags", []),
                "transcription": r.get("transcription", ""),
                "source_file": r.get("source_file", ""),
                "source_image_path": r.get("source_image_path", r.get("source_file", "")),
                "processed_image_path": r.get("processed_image_path", ""),
            }
            for r in records
        ],
    }


def write_outputs(out_dir: str, group: str, records, pdf_name: str):
    os.makedirs(out_dir, exist_ok=True)
    md = build_markdown(group, records, pdf_name)
    md_path = os.path.join(out_dir, f"{group}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    js = build_json(group, records, pdf_name)
    js_path = os.path.join(out_dir, f"{group}.json")
    with open(js_path, "w", encoding="utf-8") as f:
        json.dump(js, f, ensure_ascii=False, indent=2)
    return md_path, js_path
