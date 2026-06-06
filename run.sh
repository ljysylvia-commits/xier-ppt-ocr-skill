#!/usr/bin/env bash
# 会议 PPT 翻拍照片批量处理流水线 - 入口脚本
#
# 用法:
#   ./run.sh --input-dir /path/to/photos    处理指定照片文件夹
#   ./run.sh --group 会议A                   只处理某个分组
#   ./run.sh --no-ocr                       只做预处理 + PDF
#
# 不传 --input-dir 时兼容旧用法，处理 Skill 根目录 uploads/ 下的图片。
set -euo pipefail
cd "$(dirname "$0")"
exec python3 -m pipeline.run "$@"
