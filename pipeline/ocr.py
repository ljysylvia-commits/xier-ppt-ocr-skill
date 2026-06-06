"""AI 视觉 OCR + 结构化抽取。

每页输出一个 JSON 结构(忠实文字识别 + 摘要/关键词/标签)，
带本地缓存以支持断点续跑，使用线程池并发调用。
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import config, gateway

def build_prompt(watermark_keywords=None):
    """动态生成 OCR Prompt。

    Args:
        watermark_keywords: 本次运行时用户确认的水印关键字列表（每次预扫描后确认）。
    """
    watermark_keywords = watermark_keywords or []
    parts = [
        '你是会议幻灯片 OCR 与结构化助手。下面是一张现场翻拍的会议 PPT 照片。',
        '请仔细识别并输出一个 JSON 对象(不要输出任何额外文字、不要用代码块包裹)，字段如下:',
        '{',
        '  "title": "该页的标题或主题(无明显标题则用一句话概括)",',
        '  "slide_type": "标题页|目录|正文|图表|表格|照片|其它 之一",',
        '  "transcription": "忠实的文字识别结果，用 Markdown 表示。保留标题层级、项目符号、编号、表格。",',
        '  "summary": "...",',
        '  "keywords": ["关键词", "..."],',
        '  "tags": ["主题标签", "..."]',
        '}',
        '要求:',
        '- 全部用中文输出(英文术语可保留原文)。',
        '- transcription 必须忠实于图片内容，无法辨认的字用 [?] 标记。',
    ]
    # 去水印指令：基于本次运行的预扫描+用户确认结果
    if watermark_keywords:
        kw = '、'.join(f'"{w}"' for w in watermark_keywords)
        parts.append(f'- 请从 transcription 中排除以下已确认的水印/署名文字：{kw}。')
        parts.append('  注意：数据来源标注、引用出处等内容性引注应保留，不要排除。')
    else:
        parts.append('- 请保留所有可见文字，不做任何过滤。')
    # 摘要：固定为通用摘要
    parts.append('- summary 用 1-3 句话概括该页要点，提取 3-5 个关键词。')
    parts.append('- 只输出 JSON。')
    return '\n'.join(parts)


def _cache_path(group: str, idx: int) -> str:
    return os.path.join(config.OCR_CACHE_DIR, group, f"{idx:04d}.json")


def _parse_json(text: str) -> dict:
    """从模型输出中稳健地提取 JSON 对象。"""
    t = text.strip()
    # 去掉 ```json ``` 代码块
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.MULTILINE).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    # 退而求其次: 截取首个 { 到末个 }
    s, e = t.find("{"), t.rfind("}")
    if s != -1 and e != -1 and e > s:
        try:
            return json.loads(t[s:e + 1])
        except Exception:
            pass
    # 彻底失败: 把全文当作 transcription
    return {"title": "", "slide_type": "其它", "transcription": text.strip(),
            "summary": "", "keywords": [], "tags": [], "_parse_failed": True}


def ocr_page(group: str, idx: int, img_path: str, src_name: str,
             watermark_keywords=None) -> dict:
    """识别单页，命中缓存则直接返回。

    Args:
        watermark_keywords: 本次运行时确认的水印关键字列表。
    """
    cp = _cache_path(group, idx)
    if os.path.exists(cp):
        try:
            with open(cp, encoding="utf-8") as f:
                cached = json.load(f)
            if cached.get("transcription") is not None and not cached.get("_parse_failed"):
                if "index" not in cached:
                    cached["index"] = idx
                if "source_file" not in cached:
                    cached["source_file"] = src_name
                cached.setdefault("page_id", f"{group}-{idx + 1:04d}")
                cached.setdefault("processed_image_path", os.path.relpath(img_path, config.ROOT))
                return cached
        except Exception:
            pass
    raw = gateway.vision_chat(img_path, build_prompt(watermark_keywords))
    rec = _parse_json(raw)
    rec["index"] = idx
    rec["source_file"] = src_name
    rec["page_id"] = f"{group}-{idx + 1:04d}"
    rec["processed_image_path"] = os.path.relpath(img_path, config.ROOT)
    rec.setdefault("title", "")
    rec.setdefault("slide_type", "其它")
    rec.setdefault("summary", "")
    rec.setdefault("keywords", [])
    rec.setdefault("tags", [])
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    with open(cp, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
    return rec


def ocr_group(group: str, items, progress=None, watermark_keywords=None):
    """并发识别一组页面。items: [(idx, processed_path, src_name), ...]
    返回按 idx 排序的结果列表。

    Args:
        watermark_keywords: 本次运行时确认的水印关键字列表，透传给 ocr_page。
    """
    results = {}
    with ThreadPoolExecutor(max_workers=config.OCR_CONCURRENCY) as ex:
        futs = {ex.submit(ocr_page, group, idx, p, name, watermark_keywords): idx
                for idx, p, name in items}
        done = 0
        for fut in as_completed(futs):
            idx = futs[fut]
            try:
                results[idx] = fut.result()
            except Exception as e:
                results[idx] = {"index": idx, "title": "", "slide_type": "其它",
                                "transcription": f"[识别失败: {e}]", "summary": "",
                                "keywords": [], "tags": [], "_error": str(e),
                                "page_id": f"{group}-{idx + 1:04d}",
                                "source_file": items[idx][2] if idx < len(items) else ""}
            done += 1
            if progress:
                progress(done, len(futs))
    return [results[i] for i in sorted(results)]
