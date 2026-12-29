---
name: ai-model-radar
description: 生成最新 AI 模型能力对比：聚焦 DeepSeek、Claude、OpenAI、Kimi、Gemini 的最新版本，汇总不同能力/测试分数与 API 价格，输出少文字、强可视化的 2 页横版 Word、图表与 GitHub Pages；也支持可选的 Agent/社区日报。
whenToUse: 用户要求比较最新模型、看不同测试下的能力、补价格、做 AI 模型雷达/日报，或要求生成最新版本对比图时使用。
---

# AI Model Radar

默认产出是一份 **2 页横版“最新模型能力对比”**：5 家厂商各取最新公开版本，2–4 项能力指数 + 2 项公开测试，加价格；不写长文，不用旧版本。

旧的 10 页长报告（含 Agent、社区口碑、版本历史）只在用户明确要求，或 `config.json` 的 `report_style` 为 `full` 时生成。默认 `report_style` 是 `dashboard`。

## 路径与执行

- 项目根：包含 `config.json` 与本 skill 的目录。
- 脚本：`<skill-base>/scripts/radar.py`。
- Python：先调用 `load_workspace_dependencies`，用返回的解释器（自带 `python-docx`、`Pillow`）。
- 默认数据文件：`data/<YYYY-MM-DD>.json`。完整示例是 `data/2026-12-29.json`。
- 相关字段：见 `references/data-schema.md`。
- 命令在仓库根目录执行；找不到仓库时加 `--config <repo>/config.json`。

## 默认 dashboard 流程

### 1. 选最新版本

- 读取 `config.json` 的 `focus_vendors`，默认是 DeepSeek、Anthropic、OpenAI、Moonshot AI、Google。
- **每个厂商只取一个最新公开版本**，不要展示上一代。名称必须精确，例如 `DeepSeek V4.1 Flash`、`Claude Opus 5.6`、`GPT-6.3 Astra`、`Kimi K3.2 Flash`、`Gemini Helium`。
- 判断“最新”以检索日为准：先用厂商官方公告/模型卡，再用 LLM Stats 等第三方页面核对。新旧冲突时以官方发布日期为准。
- 如果厂商同时有“旗舰”和“最新 Flash/快档”，默认按 **最新发布版本** 取；在标题或说明里写清楚，不要静默换成旧旗舰。用户要求“最强旗舰”时再换用旗舰版本。
- 不要编造版本、日期或分数。

### 2. 收能力、测试、价格

每个模型至少记录：

- 发布日、上下文窗口；
- 输入 / 输出价格，USD / 百万 tokens，标准 API 标价；
- 4 个能力指数：综合、推理、编码、Agent；
- 2 个公开测试：默认 `Terminal-Bench 4.1`、`Terminal-Bench-Science 0.1`。

默认指数用 LLM Stats 的第三方聚合“Reasoning / Coding / Agents”和综合分；测试用两者都公开且可比的分数。如果某个模型没有某项数据，不补零、不猜测；换指标或标明缺失。不同 harness、自报和独立评测要在说明里区分。

价格同时写入模型 `specs`；`dashboard.metrics` 负责图上的六个数值。价格采用公开标准价，不混入闲时、缓存、批处理或促销价；DeepSeek 的空闲时段半价只放在脚注/说明里。

### 3. 写数据文件

复制 `data/2026-12-29.json` 的结构，写到 `data/<date>.json`。默认只包含：

- `scope: "models"`
- `dashboard`：`title`、`subtitle`、`model_order`、`price_basis`、`metrics`、`takeaways`
- `models`：5 个最新模型，含 `specs` 与来源
- `sources`：官方来源 + 第三方聚合
- `highlights`：3 条左右短结论
- `agent_updates: []`、`community.items: []`、`version_comparisons: []`
- `warnings`、`methodology`

`dashboard.metrics` 每项包含 `id`、`label`、`group`、`unit`、`source_id`、`values`；`values` 以模型 id 为键。不要在图上混用不同基准的原始数值；能力指数和公开测试分组展示。

### 4. 校验与生成

```powershell
& $PY "$SKILL/scripts/radar.py" validate --date $DATE
& $PY "$SKILL/scripts/radar.py" run --date $DATE
```

默认会生成：

- `charts/<date>/dashboard-heatmap.png`：能力与测试矩阵；
- `charts/<date>/dashboard-radar.png`：能力画像；
- `charts/<date>/dashboard-price.png`：输入/输出价格；
- `reports/<date>/最新模型能力对比-<date>.docx`：2 页横版 Word；
- 桌面 `最新模型能力对比-<date>.docx` 与 `最新模型能力对比-最新.docx`；
- `docs/` 的首页和日期页。

不要手动写 HTML/CSS 或改 `docs/`；改数据后重新生成。`verify` 检查报告、图表、首页、日期页和 Word。

### 5. 发布（需要时）

```powershell
& $PY "$SKILL/scripts/radar.py" run --date $DATE --publish
```

读取 `GITHUB_TOKEN` / `GH_TOKEN` 或 Git Credential Manager。不要把 token 写进文件或聊天。`auto_create` 会创建公开仓库，`pages` 会启用 `docs/`；推送前会扫描明显 token 文本。没凭据时先交付本地 Word，并说明阻塞。

## 质量红线

- 只比最新版本；不把上一代混进图表。
- 明确区分第三方能力指数与单项测试；不要跨 harness 直接排名。
- 价格写明 USD / 百万 tokens、输入/输出、标准价；不把闲时/缓存价混入标准价。
- 缺失值不补 0；来源必须能回溯。
- 少文字：结论控制在 3 条左右；不要写长模型介绍、客户案例或重复背景。
- 不为“更新”而堆版本；没有新版本时，明确说明仍按最新可用版本比较。
- 演示数据要标 `demo: true`，不能冒充真实日报。

## 可选：完整日报模式

用户明确要求 Agent 最新进展、社区口碑、旧版本/版本对比或长报告时：

1. 把 `config.json` 的 `report_style` 改为 `full`；
2. 按 `references/sources.md` 与 `references/editorial.md` 收集；
3. 增加 `agent_updates`、`agent_matrix`、`community.items`、`version_comparisons`；
4. 再执行 `validate`、`run`。完整模式的 Word 名称是 `AI模型与Agent日报-<date>.docx`。

更细的来源、字段、情绪规则、发布和排错见 `references/`。
