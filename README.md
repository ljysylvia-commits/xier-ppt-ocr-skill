# PPT 照片 OCR Skill

项目署名：2026 Xier AI x Operation Skill Project Contributors

这个 Skill 用来处理会议、课程、活动现场拍到的 PPT 或投影照片，把一组照片整理成 Agent 能继续阅读、总结、检索和分析的文档。

你只需要准备一个照片文件夹。这个 Skill 不处理原生 `.ppt` / `.pptx` 文件，也不会重建可编辑演示稿。

## 适合什么情况

- 你参加了课程或会议，手机里有一批 PPT 照片。
- 你希望把照片整理成 Markdown，方便后续交给 Agent 总结、提炼方法论或写报告。
- 你希望保留每页照片的识别结果、页级摘要、关键词、失败页记录和来源图片。
- 你有多场课程或会议，希望按文件夹分组批量处理。

不适合：

- 直接解析 `.ppt` / `.pptx`。
- 追求百分之百还原版式。
- 替代人工校对高风险、强合规或涉密材料。

## 最终会得到什么

推荐用法是指定一个照片文件夹：

```bash
./run.sh --input-dir "/path/to/photos"
```

产物会默认写回这个照片文件夹内：

```text
/path/to/photos/
  IMG_0001.jpg
  IMG_0002.jpg
  ppt-ocr-output/
    <group>.pdf
    <group>.md
    <group>.json
    <group>.deck_manifest.json
```

| 文件 | 用途 |
|---|---|
| `<group>.pdf` | 把原始照片合成一份归档 PDF，方便人工回看。 |
| `<group>.md` | Agent 和人都容易读的 Markdown，适合继续总结、改写、做知识库。 |
| `<group>.json` | 结构化页面数据，适合给 Agent 做检索、抽取、二次加工。 |
| `<group>.deck_manifest.json` | 本次处理的索引和运行摘要，下游 Agent 建议先读它。 |

如果照片直接放在输入文件夹根目录，`<group>` 默认使用该文件夹名。

如果输入文件夹里有多个含图片的子文件夹，每个子文件夹会作为一个独立分组。

## 使用前准备

你需要准备三样东西：

- 一个装着 PPT 照片的文件夹。
- 一个能访问该文件夹的工具，例如 WorkBuddy、Codex 或本机终端。
- 一种视觉识别方式：API 模式或 Agent 模式。

推荐优先使用 API 模式。API 模式更适合开源复用、批量处理和无上下文测试。

Agent 模式适合没有 API Key，但你正在使用的 Agent 本身可以查看图片并写入文件的情况。

## 如果你使用 WorkBuddy

WorkBuddy 用户可以把照片文件夹作为任务工作目录，让 WorkBuddy 调用本 Skill 处理这个文件夹。

推荐流程：

1. 在 WorkBuddy 新建任务，选择你的照片文件夹作为工作目录。
2. 在 WorkBuddy 的“技能”里上传或启用本 Skill。
3. 如果你要走 API 模式，在 WorkBuddy 的密钥/环境变量配置里填写三项，或在 Skill 根目录的 `.env` 中填写三行：

   ```text
   AI_GATEWAY_BASE_URL=https://api.minimaxi.com/v1
   AI_GATEWAY_API_KEY=你的-api-key
   PIPE_VISION_MODEL=MiniMax-M3
   ```

4. 把下面这段话发给 WorkBuddy：

   ```text
   请使用 PPT 照片 OCR Skill 处理这个照片文件夹：/path/to/photos。
   请完全按照 SKILL.md 执行；如果需要我选择 OCR 模式或确认水印关键词，请停下来问我。
   完成后请把 PDF、Markdown、JSON 和 deck_manifest.json 输出到该照片文件夹下的 ppt-ocr-output/，
   并告诉我是否有失败页。
   ```

把 `/path/to/photos` 替换成你的真实照片文件夹路径。

跑完后，在 WorkBuddy 右侧结果区查看“产物”或“全部文件”，重点看 `ppt-ocr-output/<group>.md` 和 `ppt-ocr-output/<group>.deck_manifest.json`。

## 如果你使用 Codex

Codex 用户也可以直接让 Agent 按 `SKILL.md` 执行，不需要自己记完整命令。

推荐流程：

1. 在 Codex 里打开本项目，或打开包含 `skills/ppt-ocr-skill/` 的 workspace。
2. 准备一个照片文件夹，例如 `/path/to/photos`。
3. 如果你要走 API 模式，在 Skill 根目录的 `.env` 里填写三行：

   ```text
   AI_GATEWAY_BASE_URL=https://api.minimaxi.com/v1
   AI_GATEWAY_API_KEY=你的-api-key
   PIPE_VISION_MODEL=MiniMax-M3
   ```

4. 把下面这段话发给 Codex：

   ```text
   请使用当前 workspace 中的 PPT OCR Skill，完全按照 skills/ppt-ocr-skill/SKILL.md 执行，
   处理这个照片文件夹：/path/to/photos。
   如果需要我选择 OCR 模式或确认水印关键词，请停下来问我。
   完成后请告诉我 ppt-ocr-output/<group>.md 和 ppt-ocr-output/<group>.deck_manifest.json 的位置，并说明是否有失败页。
   ```

如果你是从 GitHub 单独下载本项目，`SKILL.md` 就在项目根目录。此时把提示词里的 `skills/ppt-ocr-skill/SKILL.md` 改成 `SKILL.md`。

## 第一次使用：推荐 API 模式

下面是最短路径。你可以照顺序复制命令。

### 1. 进入 Skill 文件夹

如果你是从 GitHub 下载的项目，先进入下载后的项目目录：

```bash
cd xier-ppt-ocr-skill
```

如果你是在 Codex workspace 里使用本 Skill，进入 Skill 根目录：

```bash
cd skills/ppt-ocr-skill
```

后面的命令都在这个目录里执行。

### 2. 安装依赖

这一步通常只需要做一次：

```bash
pip install -r requirements.txt
```

### 3. 准备照片文件夹

直接把照片放在一个文件夹里：

```text
course-demo/
  IMG_0001.HEIC
  IMG_0002.HEIC
  IMG_0003.jpg
```

如果有多场课程或会议，可以用子文件夹分组：

```text
slides/
  course-demo/
    IMG_0001.jpg
    IMG_0002.jpg
  meeting-demo/
    IMG_1000.jpg
    IMG_1001.jpg
```

支持格式：

```text
.jpg, .jpeg, .png, .heic, .heif, .webp, .bmp, .tif, .tiff
```

照片建议：

- 尽量一张照片只拍一页 PPT。
- 保持文字清晰，减少反光、遮挡和大角度倾斜。
- 同一场活动放在同一个文件夹，不同活动分开放。

### 4. 填写 API 配置

在 Skill 根目录创建一个本地 `.env` 文件，只填写三行：

```text
AI_GATEWAY_BASE_URL=https://api.minimaxi.com/v1
AI_GATEWAY_API_KEY=你的-api-key
PIPE_VISION_MODEL=MiniMax-M3
```

把 `AI_GATEWAY_API_KEY` 换成你自己的 API Key。

`.env` 只保存在你本机，不要提交到 GitHub，也不要发给别人。

常见服务商填写示例：

| 服务商 | `AI_GATEWAY_BASE_URL` 示例 | `PIPE_VISION_MODEL` 示例 |
|---|---|---|
| MiniMax | `https://api.minimaxi.com/v1` | `MiniMax-M3` |
| Kimi | `https://api.moonshot.cn/v1` | 支持视觉输入的 Kimi 模型 |
| Qwen / DashScope | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-vl-plus` |
| Qwen 国际版 | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` | `qwen-vl-plus` |
| GLM / 智谱 | `https://open.bigmodel.cn/api/paas/v4` | 支持视觉输入的 GLM 模型 |
| Doubao / 火山方舟 | `https://ark.cn-beijing.volces.com/api/v3` | 模型 ID 或 endpoint ID |
| 中转 API | 通常是 `https://your-relay.example.com/v1` | 中转平台上的视觉模型名 |

填写原则：

- `AI_GATEWAY_BASE_URL` 填服务商给你的 OpenAI-compatible base URL。
- `AI_GATEWAY_API_KEY` 填你的 API Key。
- `PIPE_VISION_MODEL` 必须是能看图片的视觉模型。纯文本模型不能完成 OCR。
- 如果服务商文档或控制台给出的地址和上表不同，以服务商文档或控制台为准。

### 5. 运行检查

先检查本地环境和照片文件夹：

```bash
python3 scripts/env_probe.py --input-dir "/path/to/photos"
```

再检查 API 配置：

```bash
python3 scripts/api_probe.py
```

如果这里报错，先看 README 后面的“常见问题”。

### 6. 开始处理照片

先把 Skill 固定为 API 模式：

```bash
python3 scripts/configure.py --ocr-mode api
```

处理指定照片文件夹：

```bash
./run.sh --input-dir "/path/to/photos"
```

如果照片里有固定页脚、活动署名、讲师署名或页码，你不想让它们进入最终正文，可以传入水印关键词：

```bash
./run.sh --input-dir "/path/to/photos" --watermarks "活动署名,讲师姓名,页码"
```

把 `/path/to/photos` 替换成你的真实照片文件夹路径。如果不确定哪些是水印，可以先不填。跑完后根据 Markdown 结果再决定是否重跑。

## 没有 API Key：使用 Agent 模式

Agent 模式适合这种情况：

- 你没有视觉模型 API Key。
- 你正在使用的 Agent 可以查看本地图片。
- 你希望 Agent 完全按照 `SKILL.md` 的链路完成识别和组装。

先切换到 Agent 模式：

```bash
python3 scripts/configure.py --ocr-mode agent
```

生成预处理图片和归档 PDF：

```bash
./run.sh --input-dir "/path/to/photos" --no-ocr
```

然后把下面这段话交给你的 Agent：

```text
请完全按照 SKILL.md 的 Agent 模式处理 /path/to/photos。
先读取 /path/to/photos/ppt-ocr-output/_tmp/processed/<group>/ 中的图片，
逐页识别并写入 /path/to/photos/ppt-ocr-output/_tmp/ocr_cache/<group>/，
再运行 assemble_cache.py 组装最终的 Markdown、JSON 和 deck_manifest.json。
```

组装命令示例：

```bash
python3 scripts/assemble_cache.py --input-dir "/path/to/photos" --group <group>
```

把 `/path/to/photos` 和 `<group>` 替换成你的真实路径和分组名。

上面是默认路径。如果你在命令中自定义了 `--output-dir` 或 `--work-dir`，请以实际命令输出的“输出目录”和“中间产物目录”为准。

## 跑完以后看哪里

处理完成后，打开：

```text
/path/to/photos/ppt-ocr-output/
  <group>.pdf
  <group>.md
  <group>.json
  <group>.deck_manifest.json
```

建议阅读顺序：

1. 先看 `<group>.deck_manifest.json`，确认处理了多少页、有没有失败页。
2. 再看 `<group>.md`，这是最适合人和 Agent 继续阅读的正文。
3. 如果要做程序化抽取、检索或二次加工，再使用 `<group>.json`。
4. 如果要人工核对原图，打开 `<group>.pdf`。

## 兼容旧用法

不传 `--input-dir` 时，Skill 仍然沿用旧目录：

```text
uploads/   # 输入照片
outputs/   # 输出产物
tmp/       # 中间产物
```

旧用法示例：

```bash
./run.sh --group course-demo
```

这条路径主要用于已有测试和历史工作区。新用户更推荐使用 `--input-dir`。

## 常见问题

| 现象 | 可能原因 | 处理方式 |
|---|---|---|
| 指定文件夹里没有发现图片 | 照片放错位置，或路径写错 | 确认照片在 `/path/to/photos/` 下，再检查 `--input-dir`。 |
| `ModuleNotFoundError` | 依赖没有安装 | 重新执行 `pip install -r requirements.txt`。 |
| `missing_config` 或 API 配置不完整 | `.env` 或环境变量缺少三行主配置 | 检查 `AI_GATEWAY_BASE_URL`、`AI_GATEWAY_API_KEY`、`PIPE_VISION_MODEL`。 |
| API 能连上但 OCR 失败 | 模型不支持图片输入，或模型名填错 | 换成支持视觉输入的模型，并确认服务商控制台里的模型名。 |
| `insufficient_quota`、余额不足或权限不足 | API 账号没有余额或没有模型权限 | 到服务商控制台检查余额、限额和模型权限。 |
| `certificate` 相关错误 | 内网、代理或自定义网关证书不被当前 Python 信任 | 优先使用可信 HTTPS 地址；如必须使用内网网关，按网关要求配置 CA bundle。 |
| Markdown 里还有水印 | 首次运行没有传入水印关键词 | 用 `--watermarks "关键词1,关键词2"` 重跑。 |
| 有些页面识别失败 | 照片模糊、反光、遮挡，或 API 临时失败 | 查看 `deck_manifest.json` 里的失败页，必要时替换照片后重跑。 |
| WorkBuddy 找不到 `SKILL.md` | 没有启用完整 Skill，或只上传了照片 | 在 WorkBuddy 的“技能”里上传/启用本 Skill，或打开包含 `SKILL.md`、`run.sh`、`scripts/` 的项目。 |

## 结果校验

校验某个 JSON 产物：

```bash
python3 scripts/validate_outputs.py "/path/to/photos/ppt-ocr-output/<group>.json"
```

校验某个输出目录下的全部 JSON 产物：

```bash
python3 scripts/validate_outputs.py --output-dir "/path/to/photos/ppt-ocr-output"
```

校验通过不代表 OCR 内容百分之百正确，只代表产物结构满足下游 Agent 继续读取的要求。重要材料仍建议人工复核。

## 隐私提醒

API 模式会把照片发送给你配置的视觉模型服务商。不要用不可信服务处理敏感会议、客户资料、内部经营数据或未授权传播的课程材料。

对外分享或开源前，请确认没有包含这些本地内容：

```text
.env
.skill_config.json
uploads/
outputs/
tmp/
ppt-ocr-output/
```

更完整的隐私检查清单见 `docs/privacy.md`。

## 许可证

本 Skill 采用 MIT License，详见 `LICENSE`。
