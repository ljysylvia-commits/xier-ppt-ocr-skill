---
name: ppt-ocr-skill
description: >
  批量处理会议、课程、活动现场外拍的 PPT 或投影照片，将图片分组转成
  Agent 易读的 PDF、Markdown、JSON 和 deck manifest。使用场景包括：
  处理PPT照片、会议照片整理、翻拍照片OCR、处理指定照片文件夹或 uploads 里的照片、
  PPT照片识别、会议PPT处理、把课堂或会议PPT照片转成结构化文档。
  支持 API 模式和 Agent 模式，适合常见 JPG/PNG/HEIC/HEIF/WebP/TIFF 等照片输入；
  不用于解析原生 .ppt/.pptx 或重建可编辑演示稿。
---

# PPT 结构化抽取 Skill

> **Skill 根目录**：本 `SKILL.md` 所在的目录即为 Skill 根目录（下文简称 `$SKILL_ROOT`）。
> 所有相对路径均以此为基准。

---

## 语言规则

本 Skill 的用户提示、运行汇报、错误解释、OCR Prompt、Markdown 产物说明和评估记录默认使用中文。

代码、命令、路径、环境变量、依赖包、schema keys、API 名称、模型名、状态枚举、文件扩展名和必要技术标识保持原文，避免破坏执行链路或下游 Agent 解析。

---

## §0. 任务边界

本 Skill 处理用户指定照片文件夹中的外拍 PPT、投影或幻灯片照片，目标是生成可被 Agent 阅读、检索和继续整理的结构化资料。若用户未指定照片文件夹，则使用 `$SKILL_ROOT/uploads/` 作为兼容默认输入目录。

适用：
- 课程、会议、峰会、内部分享中的手机拍屏照片。
- 需要按活动或课程场次批量生成 `PDF + Markdown + JSON + deck_manifest.json`，并默认输出到输入文件夹内的 `ppt-ocr-output/`。
- 用户希望保留页级转写、摘要、关键词、来源图片和失败页报告。

不适用：
- 解析原生 `.ppt` / `.pptx` 文件。
- 重建可编辑演示稿或还原复杂版式。
- 替代人工校对高风险材料。
- 对课程内容做最终方法论沉淀或业务判断。

---

## §1. 执行入口：环境嗅探

当被触发时，按以下顺序执行：

### 1.1 读取固化配置

1. 检查 `$SKILL_ROOT/.skill_config.json` 是否存在。
2. **存在且字段完整**（包含 `ocr_mode` 和 `configured_at`）→ 跳过 §2.1（OCR 算力选择），直接进入 §2.2（水印预扫描+确认）。
   - 因为每批照片来自不同活动/会议，水印内容不同，必须每次运行都做预扫描。
3. **不存在 / 字段不完整** → 进入 §2 完整首次引导。

### 1.2 环境探针

运行 `scripts/env_probe.py`，获取 JSON 报告：

```
run_command: python3 scripts/env_probe.py
```

如果用户已经指定照片文件夹，使用：

```
run_command: python3 scripts/env_probe.py --input-dir "<用户指定照片文件夹路径>"
```

> **注意**：此命令必须在 `$SKILL_ROOT` 目录下执行（即 `Cwd` 设为 Skill 根目录）。

期望输出格式：
```json
{
  "api_key_available": true,
  "gateway_base_set": true,
  "gateway_url_set": true,
  "vision_model_set": true,
  "ca_bundle_source": "certifi",
  "ca_bundle_exists": true,
  "heif_support": true,
  "deps_installed": true,
  "missing_deps": [],
  "input_dir": "/path/to/photos",
  "output_dir": "/path/to/photos/ppt-ocr-output",
  "work_dir": "/path/to/photos/ppt-ocr-output/_tmp",
  "input_exists": true,
  "input_groups": ["会议A", "会议B"],
  "input_count": {"会议A": 30, "会议B": 15},
  "config_exists": false
}
```

将此报告记为 `env_report`，后续步骤引用。

**异常处理**：如果 `env_probe.py` 执行失败（如 Python 不可用），在回复中告知用户环境探测失败，并列出需要手动确认的信息（API Key 是否配置、`input_dir` 是否有照片等）。

### 1.3 Agent 能力自检

检查当前宿主是否具备以下等价能力，并记录结果。工具名称可能因宿主不同而不同，不要假设某个具体工具必然存在。

| 能力 | 变量名 | 含义 |
|------|--------|------|
| 富文本/多选提问能力 | `has_rich_interaction` | 是否能用结构化选项向用户确认 |
| 子 Agent 或并发任务能力 | `has_subagent` | 是否能把图片识别任务分配给多个 Agent |
| 图片查看能力 | `has_vision` | 是否能直接查看本地图片文件 |

这三个变量将决定后续流程的分支走向。

### 1.4 输入/输出目录解析

如果用户明确提供了照片文件夹路径，将其记为 `input_dir`。

- `input_dir` 存在 → 后续命令统一传入 `--input-dir "<input_dir>"`。
- `input_dir` 不存在 → 使用兼容旧模式 `$SKILL_ROOT/uploads/`。
- 如果用户没有指定 `output_dir`，且存在 `input_dir` → `output_dir = <input_dir>/ppt-ocr-output/`。
- 如果用户没有指定 `output_dir`，且不存在 `input_dir` → `output_dir = $SKILL_ROOT/outputs/`。
- 中间产物目录：外部输入模式为 `<output_dir>/_tmp/`，兼容旧模式为 `$SKILL_ROOT/tmp/`。

将本次运行路径固化为以下变量，后续命令和路径说明统一引用它们：

```text
input_dir = 用户指定照片文件夹，或 $SKILL_ROOT/uploads
output_dir = 用户指定输出目录，或 <input_dir>/ppt-ocr-output，或 $SKILL_ROOT/outputs
work_dir = 用户指定中间产物目录，或 <output_dir>/_tmp，或 $SKILL_ROOT/tmp
```

生成命令参数时使用：

```text
input_arg = 如果用户指定 input_dir，则为 --input-dir "<input_dir>"；否则为空
output_arg = 如果用户显式指定 output_dir，则为 --output-dir "<output_dir>"；否则为空
work_arg = 如果用户显式指定 work_dir，则为 --work-dir "<work_dir>"；否则为空
path_args = input_arg + output_arg + work_arg
```

**关键规则**：后续凡是查找 processed images、OCR cache、最终 JSON 或 manifest，都以 `work_dir` 和 `output_dir` 为准，不再硬写 `<input_dir>/ppt-ocr-output/_tmp/`。

---

## §2. 引导流程

### 2.1 OCR 算力选择（仅首次引导，配置固化后跳过）

**前置条件**：`env_report.config_exists == false` 或 `.skill_config.json` 不完整时才执行。

向用户询问（使用 §6 交互规范）：

> 检测到需要进行 PPT 视觉解析。请问您希望如何提供 OCR 算力？
>
> **选项 A（API 模式）**：配置云端 API Key，通过 HTTP 调用视觉大模型完成 OCR。
> - 推荐在 Skill 根目录的本地 `.env` 中只填写三行主配置：
>   ```text
>   AI_GATEWAY_BASE_URL=https://api.minimaxi.com/v1
>   AI_GATEWAY_API_KEY=你的-api-key
>   PIPE_VISION_MODEL=MiniMax-M3
>   ```
> - 如果用户不想写 `.env`，也可以临时设置同名环境变量
> - `AI_GATEWAY_BASE_URL` 填服务商给出的 OpenAI-compatible base URL，例如：
>   - MiniMax: `https://api.minimaxi.com/v1`
>   - Kimi: `https://api.moonshot.cn/v1`
>   - Qwen: `https://dashscope.aliyuncs.com/compatible-mode/v1`
>   - GLM: `https://open.bigmodel.cn/api/paas/v4`
>   - Doubao: `https://ark.cn-beijing.volces.com/api/v3`
> - 前提是 `PIPE_VISION_MODEL` 对应模型支持 OpenAI Chat Completions 和 `image_url` 图片输入
> - 如果 `env_report.api_key_available == true`，提示"检测到 API Key 已配置"
>
> **选项 B（Agent 模式）**：使用当前 Agent 的视觉能力直接识别图片。
> - 仅当 `has_vision == true` 时展示此选项
> - 如果 `has_vision == false`，不展示选项 B，并提示用户当前环境仅支持 API 模式
> - 如果 `has_subagent == true`，在选项 B 中附加提示："检测到并行能力，可启用多 Agent 加速"

将用户的选择记为 `ocr_mode`（值为 `"api"` 或 `"agent"`），通过 §3 的配置脚本写入固化配置。

### 2.2 去水印：预扫描 + 用户确认（每次运行都做）

> **为什么每次都做**：不同批次的 PPT 照片来自不同活动/会议，水印内容不同。
> 固化水印清单没有意义，必须针对当前这批照片实时确认。
> 水印清单是本次运行的临时参数，**不写入** `.skill_config.json`。

#### 前置判断

- **`has_vision == true`** → 执行下方「自动预扫描流程」
- **`has_vision == false`** → 执行「手动输入降级流程」

#### 手动输入降级流程（`has_vision == false`）

向用户提问：

> 当前环境不支持图片识别预扫描。请手动输入需要排除的水印/署名文字（逗号分隔），
> 或回复"无"跳过水印过滤。

将用户输入解析为 `watermark_keywords` 列表（如果用户回复"无"则为空列表），然后跳到下方步骤 5。

#### 自动预扫描流程（`has_vision == true`）

1. 从当前要处理的 `<input_dir>/<group>` 或直接图片输入目录中取**前 3 张不同的照片**进行预扫描。
2. 对每张图使用当前宿主的图片查看能力，要求识别并输出两个列表：
   - `main_content`：识别到的正文内容（简要摘要）
   - `candidate_watermarks`：疑似非正文文字，包括：
     - 活动品牌名称、机构署名、讲师姓名
     - 模板性重复文字（页眉/页脚固定位置）
     - 页码编号
   - **注意**：数据来源标注（如"数据来源：艾瑞咨询"）、引用出处等**内容性引注不算水印**，应归入正文保留。
3. 合并 3 张图的 `candidate_watermarks`，**去重**。
4. 向用户展示确认（使用 §6 交互规范）：

   > 我扫描了几张样本照片，发现以下文字疑似模板水印/活动署名，
   > 请确认哪些需要从最终产物中排除：
   > - ☐ 活动名称或主办方固定页脚
   > - ☐ 讲师姓名或机构署名
   > - ☐ 第X页 / 页码
   > - （您也可以手动补充其他需要排除的文字）

5. 用户确认后 → 水印清单记为 `watermark_keywords`（列表），作为本次运行的参数传递给 OCR Prompt。
6. 本次全部页面的 OCR Prompt 中明确列出这些确认过的关键字，确保一致过滤。

---

## §3. 配置固化

`.skill_config.json` **只存储**不会因批次变化的设置：

```json
{
  "ocr_mode": "api",
  "configured_at": "2026-06-03T21:30:00"
}
```

**写入时机**：§2.1 用户完成 OCR 算力选择后立即写入。

写入命令：

```bash
python3 scripts/configure.py --ocr-mode api
python3 scripts/configure.py --ocr-mode agent
```

查看或重置：

```bash
python3 scripts/configure.py --show
python3 scripts/configure.py --reset
```

**明确不存储的内容**：
- `watermark_keywords` — 水印清单是每次运行时实时确认的，作为运行时参数传递，不做持久化。
- `summary_mode` — 摘要固定为通用模式（1-3 句要点 + 3-5 个关键词），无需参数化。

**二次调用行为**：
- 有 `.skill_config.json` 且完整 → 跳过 §2.1（OCR 模式已固化），静默使用已存储的 `ocr_mode`。
- 仍然执行 §2.2（水印预扫描+确认，因为每批照片不同）。
- 用户说"重新配置"/"重新设置"/"重新设置流水线" → 删除 `.skill_config.json`，重走完整引导（见 §6）。

---

## §4. 执行流水线

### 4.1 安装依赖

如果 `env_report.deps_installed == false`：

```
run_command: pip install -r requirements.txt
（Cwd = $SKILL_ROOT）
```

如果 `env_report.heif_support == false`，提示用户可能需要安装系统级 HEIF 依赖。

### 4.2 根据 `ocr_mode` 路由

---

#### 路径 A — API 模式（`ocr_mode == "api"`）

1. **确保 API Key 已设置**：
   - 检查 `env_report.api_key_available` 和 `env_report.gateway_url_set`
   - 如果未设置，优先引导用户在 Skill 根目录创建本地 `.env`，只填写三行：`AI_GATEWAY_BASE_URL`、`AI_GATEWAY_API_KEY`、`PIPE_VISION_MODEL`，然后重新运行探针确认。
   - 如果用户不想写 `.env`，也可以临时设置同名环境变量。
   - 如果用户提供的是 OpenAI-compatible base URL，直接填入 `AI_GATEWAY_BASE_URL`；Skill 会自动拼接 `/chat/completions`。这适用于 MiniMax、Kimi、Qwen、GLM、Doubao 和多数 `/v1` 中转 API。
   - 如果用户提供的是完整 endpoint，写入 `AI_GATEWAY_CHAT_COMPLETIONS_URL`。
   - 如果 gateway 需要特殊 path，写入 `AI_GATEWAY_CHAT_COMPLETIONS_PATH`，例如 `/api/v1/chat/completions`。
   - 必须提醒用户：`PIPE_VISION_MODEL` 需要是支持 `image_url` 图片输入的视觉模型；文本模型不能完成 PPT 图片 OCR。
   - 默认使用 `certifi` 处理 HTTPS 证书校验；只有 `scripts/api_probe.py` 仍提示 `certificate` 错误时，才要求用户设置 `PIPE_CA_BUNDLE` 或 `SSL_CERT_FILE` 指向对应 CA bundle。

2. **执行 API 预检**：
   ```
   run_command: python3 scripts/api_probe.py
   （Cwd = $SKILL_ROOT）
   ```
   - 如果预检返回 `status: pass`，继续执行流水线。
   - 如果预检返回 `missing_config`、`certificate`、`insufficient_balance`、`auth_or_permission`、`endpoint`、`model` 或 `network_or_dns`，停止并按返回的中文 `message` 引导用户修复，不要伪造 API 模式通过。
   - 如果预检返回 `hint` 字段，优先把 `hint` 翻译成下一步动作告诉用户。

3. **执行流水线**：
   ```
   run_command: ./run.sh <path_args> --watermarks "<逗号分隔的 watermark_keywords>"
   （Cwd = $SKILL_ROOT）
   ```
   - 如果用户未指定 `input_dir` 且未指定其他路径参数，使用兼容旧模式：`./run.sh --watermarks "<逗号分隔>"`
   - 如果需要处理特定分组：`./run.sh <path_args> --group <group_name> --watermarks "<逗号分隔>"`
   - 如果 `watermark_keywords` 为空，不传 `--watermarks` 参数。
   - 如果指定了 `input_dir` 且未指定 `output_dir`，产物默认写入 `<input_dir>/ppt-ocr-output/`。
   - 如果用户显式指定了 `output_dir` 或 `work_dir`，必须通过 `path_args` 传入对应参数。
   - `run.sh` 内部会调用 `run.py`，`run.py` 将 `--watermarks` 参数解析后透传给 `ocr.py` 的 `build_prompt()` 函数。

4. **等待完成并校验**：
   ```
   run_command: python3 scripts/validate_outputs.py "<output_dir>/<group_name>.json"
   （Cwd = $SKILL_ROOT）
   ```
   - 兼容旧模式仍可使用：`python3 scripts/validate_outputs.py outputs/<group_name>.json`
   如果校验存在错误，必须把错误页和原因报告给用户；不能只因为 `run.sh` 结束就判定 API 模式通过。

---

#### 路径 B — Agent 模式（`ocr_mode == "agent"`）

Agent 模式分为三个阶段：预处理 → OCR → 组装。

##### B.1 预处理阶段（所有模式通用）

1. 执行预处理 + PDF 生成（跳过 HTTP OCR）：
   ```
   run_command: ./run.sh <path_args> --no-ocr
   （Cwd = $SKILL_ROOT）
   ```
   - 如果用户未指定 `input_dir`，使用兼容旧模式：`./run.sh --no-ocr`
   - 如果处理特定分组：`./run.sh <path_args> --no-ocr --group <group_name>`

2. 完成后，获取 `<work_dir>/processed/<group>/` 下的图片文件列表。
   ```
   run_command: ls "<work_dir>/processed/<group>/"
   （Cwd = $SKILL_ROOT）
   ```
   - 默认外部输入模式下，`work_dir = <input_dir>/ppt-ocr-output/_tmp/`
   - 兼容旧模式下，`work_dir = $SKILL_ROOT/tmp/`
   将文件列表记为 `image_files`，记录总数 `image_count`。

##### B.2 OCR 阶段（根据能力动态选择策略）

**策略判断规则**：
- `has_subagent == true` **且** `image_count > 5` → **并行模式**
- `has_subagent == false` **或** `image_count <= 5` → **串行模式**

###### 并行模式（`has_subagent == true` 且 `image_count > 5`）

1. 将 `image_files` 分批，每批 5-10 张。
2. 用当前宿主的子 Agent 或并发任务能力启动多个识别任务，每个任务接收：
   - 分配到的图片**绝对路径**列表
   - 本次确认的 `watermark_keywords`
   - §5 中的 OCR Prompt 模板
   - 输出目录：`<work_dir>/ocr_cache/<group>/`
3. 每个子 Agent 对其分配到的每张图执行：
   a. 用图片查看能力查看图片
   b. 按 §5 的 Prompt 模板识别并结构化为 JSON
   c. 用文件写入能力将 JSON 写入 `<work_dir>/ocr_cache/<group>/XXXX.json`
      - 文件名 `XXXX` 必须与 `index` 一致，从 `0000.json` 开始；第一页是 `0000.json`
4. 给子 Agent 的指令模板：
   ```
   你是 PPT 照片 OCR 子 Agent。请对以下图片逐张处理：
   图片列表：[图片路径列表]
   水印排除关键字：[watermark_keywords]

   对每张图片：
   1. 用图片查看能力查看图片
   2. 按以下 Prompt 识别并结构化（见 §5 完整模板）
   3. 将结果 JSON 写入 <work_dir>/ocr_cache/<group>/XXXX.json

   JSON 格式要求见 §5。index 从 0 开始，cache 文件名必须与 index 一致：第一页写 0000.json，第二页写 0001.json。完成后回报处理结果。
   ```
5. 等待所有子 Agent 完成后，主 Agent 继续进入 B.3。

###### 串行模式（`has_subagent == false` 或 `image_count <= 5`）

主 Agent 自己逐张处理：

1. 按文件名排序遍历 `image_files`，对每张图：
   a. 用图片查看能力查看图片
   b. 按 §5 的 Prompt 模板识别内容，生成结构化 JSON
   c. 用文件写入能力将 JSON 写入 `<work_dir>/ocr_cache/<group>/XXXX.json`

2. JSON 输出格式（每个文件一个 JSON 对象）：
   ```json
   {
     "index": 0,
     "source_file": "IMG_0001.jpg",
     "title": "该页的标题或主题",
     "slide_type": "正文",
     "transcription": "忠实的 Markdown 格式文字识别结果...",
     "summary": "1-3 句话概括该页要点",
     "keywords": ["关键词1", "关键词2"],
     "tags": ["主题标签1", "主题标签2"]
   }
   ```
   - `index`：从 0 开始的页面序号，按文件名排序确定
   - cache 文件名必须与 `index` 一致：`index = 0` 写入 `0000.json`，`index = 1` 写入 `0001.json`
   - `source_file`：原始图片文件名
   - `slide_type`：从以下枚举中选择：`标题页`、`目录`、`正文`、`图表`、`表格`、`照片`、`其它`

##### B.3 组装阶段（所有模式通用）

> **关键**：以下命令**必须在 Skill 根目录（`$SKILL_ROOT`，即 `ppt-ocr-skill/`）下执行**，
> 确保 `python3` 能正确 `import pipeline` 包。

对每个 group 执行组装：

```
run_command: python3 scripts/assemble_cache.py --group <group_name> --watermarks "<逗号分隔>"
（Cwd = $SKILL_ROOT）
```
- 如果使用用户指定照片文件夹，执行：
  ```
  run_command: python3 scripts/assemble_cache.py <path_args> --group <group_name> --watermarks "<逗号分隔>"
  （Cwd = $SKILL_ROOT）
  ```
  如果 `path_args` 对应的 `input_dir` 只有一个分组，也可以省略 `--group`，由脚本自动推断。

组装完成后，向用户汇报产物路径：
- PDF 文件：`<output_dir>/<group>.pdf`
- Markdown 文件：`<output_dir>/<group>.md`
- JSON 文件：`<output_dir>/<group>.json`
- Deck manifest 文件：`<output_dir>/<group>.deck_manifest.json`

组装后必须运行校验：

```
run_command: python3 scripts/validate_outputs.py "<output_dir>/<group_name>.json"
（Cwd = $SKILL_ROOT）
```

如果校验存在错误，报告失败页和原因，不要把 Agent 模式标记为完成。

---

## §5. OCR Prompt 模板

在 Agent 模式下对每张图片进行识别时，使用以下 Prompt。根据本次运行的 `watermark_keywords` 动态生成：

---

**完整 Prompt 模板**：

```
你是会议幻灯片 OCR 与结构化助手。下面是一张现场翻拍的会议 PPT 照片。
请仔细识别并输出一个 JSON 对象（不要输出任何额外文字、不要用代码块包裹）：
{
  "title": "该页的标题或主题（无明显标题则用一句话概括）",
  "slide_type": "标题页|目录|正文|图表|表格|照片|其它 之一",
  "transcription": "忠实的文字识别结果，用 Markdown 表示。保留标题层级、项目符号、编号、表格。",
  "summary": "...",
  "keywords": ["关键词", "..."],
  "tags": ["主题标签", "..."]
}
要求：
- 全部用中文输出（英文术语可保留原文）。
- transcription 必须忠实于图片内容，无法辨认的字用 [?] 标记。

[条件分支 — 水印指令]

  → 如果 watermark_keywords 不为空（本次预扫描+用户确认了水印清单）：
    - 请从 transcription 中排除以下已确认的水印/署名文字：「逐个列出 watermark_keywords，逗号分隔」。
      注意：数据来源标注（如"数据来源：XXX"）、引用出处等内容性引注应保留，不要排除。

  → 如果 watermark_keywords 为空（用户确认时没有勾选任何项或回复"无"）：
    - 请保留所有可见文字，不做任何过滤。

[摘要指令 — 固定为通用模式]
- summary 用 1-3 句话概括该页要点，提取 3-5 个关键词。

- 只输出 JSON。
```

---

**使用方式**：
- **Agent 模式**：Agent 在识别每张图时，将上述模板中的 `[条件分支]` 根据实际 `watermark_keywords` 替换为具体文字后，作为识别指令使用。
- **API 模式**：`run.sh --watermarks` 参数会传递给 `run.py`，最终由 `ocr.py` 的 `build_prompt(watermark_keywords)` 函数动态生成等效的 Prompt 字符串。

---

## §6. 交互规范

### 6.1 用户提问降级

当需要向用户提问时，按以下优先级选择交互方式：

1. **如果你具备富文本/多选提问能力**（`has_rich_interaction == true`）→ 使用它呈现结构化选项。
2. **否则** → 在你的文字回复中清晰列出选项（如 A/B/C），等待用户以文字回复选择。

**铁律**：绝不因为缺少某个交互工具而报错或卡死。无论在什么环境下，都必须能完成引导流程。

### 6.2 重新配置触发词

当用户表达以下意图时，执行重新配置：

**触发词**：`"重新配置"`、`"重新设置"`、`"重新设置流水线"`、`"重置配置"`、`"reconfigure"` 等。

**执行动作**：
1. 删除 `$SKILL_ROOT/.skill_config.json`
2. 从 §1 开始重新执行完整流程（包括 §2.1 OCR 算力选择 + §2.2 水印预扫描）

正常情况下不需要用户手动删文件，Agent 代劳即可。

### 6.3 无照片时的行为

如果 `env_report.input_groups` 为空（兼容旧报告时可读取 `env_report.uploads_groups`；含义均为当前 `input_dir` 下没有照片分组）：
- 如果用户已指定 `input_dir`，提示用户把照片放入该文件夹，或把不同活动/会议放入该文件夹下的子文件夹。
- 如果用户未指定 `input_dir`，提示用户提供照片文件夹路径；兼容旧模式也可将照片放入 `$SKILL_ROOT/uploads/<活动名称>/` 目录。
- 说明照片可以直接放在输入目录根部，也可以按活动/会议分组到子文件夹中。
- 支持的格式：`.jpg`、`.jpeg`、`.png`、`.heic`、`.heif`、`.webp`、`.bmp`、`.tif`、`.tiff`
- 等待用户放好照片后，重新运行探针确认

### 6.4 多分组处理

如果 `env_report.input_groups` 包含多个分组（兼容旧报告时可读取 `env_report.uploads_groups`）：
- 询问用户是处理全部分组还是指定某个分组
- 如果用户指定分组，后续流程中 `<group>` 替换为用户指定的名称
- 如果处理全部，逐个分组执行 §2.2 + §4（每个分组独立做水印预扫描，因为不同会议水印不同）
