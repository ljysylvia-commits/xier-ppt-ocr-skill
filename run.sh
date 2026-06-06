#!/usr/bin/env bash
# 会议 PPT 翻拍照片批量处理流水线 - 入口脚本
#
# 用法:
#   ./run.sh                 处理 uploads/ 下全部图片
#   ./run.sh --group 会议A    只处理某个分组
#   ./run.sh --no-ocr        只做预处理 + PDF
#
# 把照片放入 uploads/ 即可:
#   - 多个会议: uploads/会议A/*.jpg, uploads/会议B/*.jpg  (自动按会议分组)
#   - 单个会议: 直接把图片放 uploads/ 根目录
set -euo pipefail
cd "$(dirname "$0")"
exec python3 -m pipeline.run "$@"
