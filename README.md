# PPT 照片 OCR Skill

把会议或课程现场用手机翻拍的 PPT 照片，批量处理成 Agent 易读的 PDF、Markdown、JSON 和 deck manifest。

本 Skill 面向外拍幻灯片照片，不用于解析原生 `.ppt` 或 `.pptx` 文件。

## 产物

`uploads/` 下每个分组会生成：

- `outputs/<group>.pdf`：图片归档 PDF
- `outputs/<group>.md`：带目录和分页内容的可读 Markdown
- `outputs/<group>.json`：结构化幻灯片数据
- `outputs/<group>.deck_manifest.json`：供下游 Agent 先读的运行摘要

## 输入目录

每个会议或课程场次使用一个文件夹：

```text
uploads/
  marketing-ai-0530/
    IMG_0001.HEIC
    IMG_0002.HEIC
  product-meeting/
    IMG_1000.jpg
```

如果图片直接放在 `uploads/` 根目录，会作为 `all` 分组处理。

支持格式：`.jpg`、`.jpeg`、`.png`、`.heic`、`.heif`、`.webp`、`.bmp`、`.tif`、`.tiff`。

## 配置

安装依赖：

```bash
pip install -r requirements.txt
```

运行环境探针：

```bash
python3 scripts/env_probe.py
```

配置 OCR 模式：

```bash
python3 scripts/configure.py --ocr-mode api
```

或：

```bash
python3 scripts/configure.py --ocr-mode agent
```

查看或重置配置：

```bash
python3 scripts/configure.py --show
python3 scripts/configure.py --reset
```

## API 模式

API 模式是开源包的稳定主路径。多数 OpenAI-compatible 视觉模型服务只需要在 Skill 根目录创建本地 `.env` 文件，并填写三行主配置：

```text
AI_GATEWAY_BASE_URL=https://api.minimaxi.com/v1
AI_GATEWAY_API_KEY=你的-api-key
PIPE_VISION_MODEL=MiniMax-M3
```

`.env` 只用于本机配置，不要提交。

如果你的服务商给的是 OpenAI-compatible base URL，直接填入 `AI_GATEWAY_BASE_URL` 即可，Skill 会自动请求 `<base>/chat/completions`。

常见示例：

| Provider | `AI_GATEWAY_BASE_URL` 示例 | `PIPE_VISION_MODEL` 示例 |
|---|---|---|
| MiniMax | `https://api.minimaxi.com/v1` | `MiniMax-M3` |
| Kimi | `https://api.moonshot.cn/v1` | `kimi-k2.5` |
| Qwen / DashScope | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-vl-plus` |
| Qwen 国际版 | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` | `qwen-vl-plus` |
| GLM / 智谱 | `https://open.bigmodel.cn/api/paas/v4` | 支持视觉输入的 GLM 模型 |
| Doubao / 火山方舟 | `https://ark.cn-beijing.volces.com/api/v3` | 模型 ID 或 endpoint ID |
| 中转 API | 通常为 `https://your-relay.example.com/v1` | 中转平台上的视觉模型名 |

前提是该模型支持 OpenAI Chat Completions 格式，并支持 `image_url` 图片输入。

预检 API 模式：

```bash
python3 scripts/api_probe.py
```

如果不想写 `.env`，也可以用环境变量临时配置：

```bash
export AI_GATEWAY_BASE_URL="https://api.minimaxi.com/v1"
export AI_GATEWAY_API_KEY="你的-api-key"
export PIPE_VISION_MODEL="MiniMax-M3"
```

如果你的 gateway 使用自定义路径，可以直接指定完整 endpoint：

```text
AI_GATEWAY_CHAT_COMPLETIONS_URL=https://your-gateway.example.com/v1/chat/completions
```

如果你的 gateway 需要特殊 path，也可以只改 path：

```text
AI_GATEWAY_CHAT_COMPLETIONS_PATH=/api/v1/chat/completions
```

默认情况下，Skill 会自动使用 `certifi` 提供的 CA bundle 处理 HTTPS 证书校验。只有在使用内网或代理网关且 `api_probe.py` 仍提示 `certificate` 错误时，才需要手动设置：

```bash
export PIPE_CA_BUNDLE="/absolute/path/to/ca-bundle.pem"
```

或在 `.env` 中写入：

```text
PIPE_CA_BUNDLE=/absolute/path/to/ca-bundle.pem
```

处理全部分组：

```bash
./run.sh
```

处理单个分组：

```bash
./run.sh --group marketing-ai-0530
```

传入已确认的水印关键字：

```bash
./run.sh --group marketing-ai-0530 --watermarks "活动署名,页码"
```

## Agent 模式

Agent 模式依赖宿主 Agent 是否具备图片查看和文件写入能力。没有 API Key 时，可以使用这条路径。

1. 配置 Agent 模式：

   ```bash
   python3 scripts/configure.py --ocr-mode agent
   ```

2. 生成预处理图片和 PDF：

   ```bash
   ./run.sh --no-ocr --group marketing-ai-0530
   ```

3. Agent 读取 `tmp/processed/<group>/*.jpg`，每页写入一个 JSON 文件到 `tmp/ocr_cache/<group>/0000.json`、`0001.json` 等路径。

4. 组装最终产物：

   ```bash
   python3 scripts/assemble_cache.py --group marketing-ai-0530 --watermarks "活动署名,页码"
   ```

## 校验产物

校验单个 JSON 产物：

```bash
python3 scripts/validate_outputs.py outputs/marketing-ai-0530.json
```

校验 `outputs/` 下全部 JSON 产物：

```bash
python3 scripts/validate_outputs.py
```

## 隐私

API 模式会把幻灯片照片发送到你配置的视觉模型服务商。不要通过不可信服务处理敏感会议材料。
开源包中不应包含 `uploads/`、`outputs/`、`tmp/`、`.skill_config.json`、`.env` 或任何真实课程/会议照片。

隐私检查清单见 `docs/privacy.md`。

## 许可证

本 Skill 采用 MIT License，详见 `LICENSE`。
