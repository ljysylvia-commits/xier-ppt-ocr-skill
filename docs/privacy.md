# 隐私检查清单

本 Skill 会处理会议或课程现场翻拍的幻灯片照片。这些图片可能包含战略、客户、财务、产品或个人信息。

运行 API 模式前：

- 确认视觉模型服务商已被允许处理这批材料。
- 不要把机密照片上传到公开或不可信服务。
- API Key 应保存在环境变量或本地密钥管理工具中。
- 不要提交 `.env`、`.skill_config.json`、`uploads/`、`outputs/`、`tmp/`、`ppt-ocr-output/` 或 `ppt-ocr-output/_tmp/`。

发布或分享本 Skill 前：

- 移除真实照片。
- 移除由真实照片生成的 OCR 产物。
- 移除本地缓存和 Python bytecode。
- 如果使用 `--input-dir`，同时移除原照片文件夹下的 `ppt-ocr-output/`。
- 只使用合成样例或已明确批准的样例材料。
