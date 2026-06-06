"""现场翻拍照片预处理：EXIF 摆正 -> 可选透视校正 -> 对比增强 -> 缩放。

设计原则: 稳健优先。透视校正只在能稳定检测到合理四边形时才做，
否则只做温和增强，避免误裁/误形变破坏原始内容。
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageOps
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

from . import config


def _pil_load_oriented(path: str) -> np.ndarray:
    """用 PIL 读图并按 EXIF orientation 摆正，返回 BGR ndarray。"""
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)  # 自动旋转
    img = img.convert("RGB")
    arr = np.array(img)[:, :, ::-1].copy()  # RGB->BGR
    return arr


def _order_corners(pts: np.ndarray) -> np.ndarray:
    """将 4 个角点排序为 [左上, 右上, 右下, 左下]。"""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    d = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(d)]
    rect[3] = pts[np.argmax(d)]
    return rect


def _find_doc_quad(bgr: np.ndarray):
    """检测最大的近似四边形(幻灯片/纸张边框)。返回 4x2 角点或 None。"""
    h, w = bgr.shape[:2]
    scale = 800.0 / max(h, w)
    small = cv2.resize(bgr, (int(w * scale), int(h * scale)))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 60, 180)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
    cnts, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    img_area = small.shape[0] * small.shape[1]
    best = None
    best_area = 0
    for c in sorted(cnts, key=cv2.contourArea, reverse=True)[:8]:
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            area = cv2.contourArea(approx)
            # 四边形需覆盖画面 35%~99%，避免误检小框/整图
            if 0.35 * img_area < area < 0.99 * img_area and area > best_area:
                best = approx.reshape(4, 2).astype("float32") / scale
                best_area = area
    return best


def _warp(bgr: np.ndarray, quad: np.ndarray) -> np.ndarray:
    rect = _order_corners(quad)
    (tl, tr, br, bl) = rect
    wA = np.linalg.norm(br - bl)
    wB = np.linalg.norm(tr - tl)
    hA = np.linalg.norm(tr - br)
    hB = np.linalg.norm(tl - bl)
    maxW = int(max(wA, wB))
    maxH = int(max(hA, hB))
    if maxW < 200 or maxH < 150:
        return bgr
    dst = np.array([[0, 0], [maxW - 1, 0], [maxW - 1, maxH - 1], [0, maxH - 1]], dtype="float32")
    M = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(bgr, M, (maxW, maxH))


def _enhance(bgr: np.ndarray) -> np.ndarray:
    """温和对比/亮度增强: LAB 空间对 L 通道做 CLAHE。"""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def _resize(bgr: np.ndarray) -> np.ndarray:
    if config.MAX_EDGE <= 0:
        return bgr
    h, w = bgr.shape[:2]
    m = max(h, w)
    if m <= config.MAX_EDGE:
        return bgr
    s = config.MAX_EDGE / m
    return cv2.resize(bgr, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)


def process_one(src_path: str, out_path: str) -> str:
    """处理单张图片并保存为 JPEG，返回输出路径。"""
    bgr = _pil_load_oriented(src_path)
    if config.ENABLE_DESKEW:
        quad = _find_doc_quad(bgr)
        if quad is not None:
            warped = _warp(bgr, quad)
            # 透视后面积过小说明检测异常，回退原图
            if warped.shape[0] * warped.shape[1] > 0.2 * bgr.shape[0] * bgr.shape[1]:
                bgr = warped
    bgr = _enhance(bgr)
    bgr = _resize(bgr)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    cv2.imwrite(out_path, bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return out_path
