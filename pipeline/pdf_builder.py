"""将一组图片(已按顺序)合成单个 PDF。使用 img2pdf 保真嵌入。"""
import os
import img2pdf
from PIL import Image

from . import config


def _normalize_for_pdf(path: str) -> str:
    """img2pdf 不接受带 alpha/CMYK 的图，必要时转成 RGB JPEG 到 tmp。"""
    try:
        img = Image.open(path)
        if img.mode in ("RGB", "L"):
            return path
        rgb = img.convert("RGB")
        fixed = os.path.join(config.TMP_DIR, "_pdf_fix", os.path.basename(path) + ".jpg")
        os.makedirs(os.path.dirname(fixed), exist_ok=True)
        rgb.save(fixed, "JPEG", quality=90)
        return fixed
    except Exception:
        return path


def build_pdf(image_paths, out_pdf: str) -> str:
    os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
    norm = [_normalize_for_pdf(p) for p in image_paths]
    with open(out_pdf, "wb") as f:
        f.write(img2pdf.convert(norm))
    return out_pdf
