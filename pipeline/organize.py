"""分组发现 + 排序。

分组规则(自动判断):
  - 若输入目录下存在含图片的子文件夹 -> 每个子文件夹为一个会议组;
  - 否则输入目录根目录下的图片整体作为一个组。

排序规则: 优先 EXIF 拍摄时间(DateTimeOriginal)，缺失则用文件 mtime，
          同时间则用文件名自然排序兜底。
"""
import os
import re
from PIL import Image, ExifTags

from . import config

# EXIF 标签号: DateTimeOriginal=36867, DateTimeDigitized=36868, DateTime=306
_DATE_TAGS = (36867, 36868, 306)


def _is_image(name: str) -> bool:
    return os.path.splitext(name)[1].lower() in config.IMAGE_EXTS


def _exif_timestamp(path: str):
    """返回 EXIF 拍摄时间的 epoch 秒，失败返回 None。"""
    try:
        img = Image.open(path)
        exif = img.getexif()
        if not exif:
            return None
        for tag in _DATE_TAGS:
            v = exif.get(tag)
            if v:
                # 格式 "YYYY:MM:DD HH:MM:SS"
                import time as _t
                try:
                    return _t.mktime(_t.strptime(str(v).strip(), "%Y:%m:%d %H:%M:%S"))
                except Exception:
                    continue
    except Exception:
        return None
    return None


def _natural_key(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def sort_images(paths):
    """按拍摄时间排序，缺失走 mtime，再以文件名自然序兜底。"""
    def key(p):
        ts = _exif_timestamp(p)
        if ts is None:
            try:
                ts = os.path.getmtime(p)
                has_exif = 0  # 标记非 EXIF，便于稳定排序
            except OSError:
                ts = 0.0
                has_exif = 0
        else:
            has_exif = 1
        return (ts, _natural_key(os.path.basename(p)))
    return sorted(paths, key=key)


def _ignored_dir_names():
    return {
        config.DEFAULT_EXTERNAL_OUTPUT_DIR_NAME,
        config.DEFAULT_EXTERNAL_TMP_DIR_NAME,
        os.path.basename(config.OUTPUTS_DIR),
        os.path.basename(config.TMP_DIR),
        "__pycache__",
    }


def _default_root_group_name(input_dir, root_group_name=None):
    if root_group_name:
        return _safe_name(root_group_name)
    if os.path.abspath(input_dir) == os.path.abspath(config.DEFAULT_UPLOADS_DIR):
        return "all"
    return _safe_name(os.path.basename(os.path.abspath(input_dir))) or "all"


def discover_groups(input_dir=None, root_group_name=None):
    """返回 [(group_name, [sorted_image_paths...]), ...]。"""
    uploads = os.path.abspath(input_dir or config.UPLOADS_DIR)
    groups = []
    if not os.path.isdir(uploads):
        return groups

    # 收集子文件夹中的图片
    subdir_groups = []
    root_images = []
    for entry in sorted(os.listdir(uploads)):
        full = os.path.join(uploads, entry)
        if os.path.isdir(full):
            if entry in _ignored_dir_names() or entry.startswith("."):
                continue
            imgs = [os.path.join(full, f) for f in os.listdir(full) if _is_image(f)]
            if imgs:
                subdir_groups.append((entry, imgs))
        elif _is_image(entry):
            root_images.append(full)

    if subdir_groups:
        for name, imgs in subdir_groups:
            groups.append((_safe_name(name), sort_images(imgs)))
        # 根目录若同时也有散图，单独归入 root group
        if root_images:
            if os.path.abspath(uploads) == os.path.abspath(config.DEFAULT_UPLOADS_DIR):
                root_name = "_root"
            else:
                root_name = _default_root_group_name(uploads, root_group_name)
            groups.append((root_name, sort_images(root_images)))
    elif root_images:
        groups.append((_default_root_group_name(uploads, root_group_name), sort_images(root_images)))

    return groups


def _safe_name(name: str) -> str:
    """生成文件系统安全的组名。"""
    s = re.sub(r"[^\w\u4e00-\u9fff\-]+", "_", name).strip("_")
    return s or "group"
