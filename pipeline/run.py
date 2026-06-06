"""主编排：发现分组 -> 预处理 -> 合成 PDF -> 视觉 OCR -> 输出 Markdown/JSON。

用法:
  python -m pipeline.run                  # 处理全部分组
  python -m pipeline.run --group 会议A     # 只处理指定组
  python -m pipeline.run --no-ocr         # 只做预处理+PDF，跳过 OCR
  python -m pipeline.run --no-pdf         # 跳过 PDF
  python -m pipeline.run --watermarks "水印1,水印2"  # 指定水印关键字过滤
  环境变量见 pipeline/config.py
"""
import argparse
import os
import shutil
import sys
import time

from . import config, organize, preprocess, pdf_builder, ocr, markdown, manifest


class ChineseHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix or "用法: ")


def _log(msg):
    print(msg, flush=True)


def process_group(group, image_paths, do_pdf=True, do_ocr=True,
                  watermark_keywords=None):
    _log(f"\n=== 分组「{group}」：{len(image_paths)} 张图片 ===")
    output_paths = []

    # 1) 预处理
    proc_dir = os.path.join(config.PROCESSED_DIR, group)
    os.makedirs(proc_dir, exist_ok=True)
    processed = []
    for i, src in enumerate(image_paths):
        out = os.path.join(proc_dir, f"{i:04d}.jpg")
        if not os.path.exists(out):
            try:
                preprocess.process_one(src, out)
            except Exception as e:
                _log(f"  [预处理失败] {os.path.basename(src)}: {e} -> 跳过校正")
                # 失败兜底：直接拷贝原图为 jpg
                try:
                    from PIL import Image, ImageOps
                    img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
                    img.save(out, "JPEG", quality=88)
                except Exception as e2:
                    _log(f"  [严重] 无法读取 {src}: {e2}")
                    continue
        processed.append((i, out, os.path.basename(src)))
    _log(f"  预处理完成：{len(processed)} 张 -> {proc_dir}")

    # 2) 合成 PDF
    pdf_name = f"{group}.pdf"
    if do_pdf:
        pdf_path = os.path.join(config.OUTPUTS_DIR, pdf_name)
        pdf_builder.build_pdf([p for _, p, _ in processed], pdf_path)
        output_paths.append(pdf_path)
        _log(f"  PDF 已生成：outputs/{pdf_name}")

    # 3) OCR + 结构化
    if do_ocr:
        def prog(done, total):
            sys.stdout.write(f"\r  OCR 识别中：{done}/{total}")
            sys.stdout.flush()
        t0 = time.time()
        records = ocr.ocr_group(group, processed, progress=prog,
                                watermark_keywords=watermark_keywords)
        sys.stdout.write("\n")
        md_path, js_path = markdown.write_outputs(config.OUTPUTS_DIR, group, records, pdf_name)
        manifest_data = manifest.build_manifest(
            group=group,
            records=records,
            pdf_name=pdf_name,
            markdown_name=os.path.basename(md_path),
            json_name=os.path.basename(js_path),
            run_mode=config.OCR_MODE,
            watermark_keywords=watermark_keywords or [],
            source_images=image_paths,
            processed_images=[p for _, p, _ in processed],
        )
        manifest_path = manifest.write_manifest(config.OUTPUTS_DIR, group, manifest_data)
        output_paths.extend([md_path, js_path, manifest_path])
        _log(
            f"  OCR 完成（{time.time()-t0:.0f}s）"
            f" -> outputs/{group}.md, outputs/{group}.json, outputs/{os.path.basename(manifest_path)}"
        )
    return output_paths


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="会议 PPT 翻拍照片批量处理流水线",
        add_help=False,
        formatter_class=ChineseHelpFormatter,
    )
    ap._optionals.title = "选项"
    ap.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    ap.add_argument("--group", help="只处理指定分组名")
    ap.add_argument("--no-pdf", action="store_true", help="跳过 PDF 合成")
    ap.add_argument("--no-ocr", action="store_true", help="跳过 OCR/Markdown")
    ap.add_argument("--watermarks", type=str, default="",
                    help="逗号分隔的水印关键字（由 SKILL 预扫描确认后传入）")
    ap.add_argument("--export-md", help="可选：把生成的 Markdown 复制到指定目录")
    args = ap.parse_args(argv)

    api_config_missing = (
        not config.GATEWAY_URL or not config.GATEWAY_KEY or not config.VISION_MODEL
    )
    if api_config_missing and not args.no_ocr:
        if config.OCR_MODE == "agent":
            _log("[Agent 模式] 将跳过 HTTP OCR，由 Agent 接管视觉识别。")
        else:
            _log("[提示] API 模式配置不完整，缺少 base URL、API Key 或视觉模型。")
            _log("       将只做预处理+PDF。请先运行 python3 scripts/api_probe.py。")
        args.no_ocr = True

    groups = organize.discover_groups()
    if not groups:
        _log(f"未在 {config.UPLOADS_DIR} 找到任何图片。请把照片放入 uploads/ 后重试。")
        _log("（多个会议可分别放入 uploads/<会议名>/ 子文件夹，将自动按会议分组。）")
        return 1

    if args.group:
        groups = [(g, p) for g, p in groups if g == args.group]
        if not groups:
            _log(f"未找到分组：{args.group}")
            return 1

    _log(f"共发现 {len(groups)} 个分组：" + "、".join(g for g, _ in groups))
    watermark_keywords = ([w.strip() for w in args.watermarks.split(",")
                           if w.strip()] if args.watermarks else [])
    for g, paths in groups:
        outputs = process_group(g, paths, do_pdf=not args.no_pdf, do_ocr=not args.no_ocr,
                                watermark_keywords=watermark_keywords)
        if args.export_md:
            os.makedirs(args.export_md, exist_ok=True)
            for path in outputs:
                if path.endswith(".md"):
                    shutil.copy2(path, os.path.join(args.export_md, os.path.basename(path)))
                    _log(f"  Markdown 已导出：{args.export_md}/{os.path.basename(path)}")
    _log("\n全部完成。产物在 outputs/ 目录。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
