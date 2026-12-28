---
name: ai-model-radar
description: 生成 AI 模型与 Agent 日报：收集国内外大模型/Agent 最新进展，做版本与横向数据对比图，汇总 YouTube、Bilibili、Reddit、Hacker News、X、知乎、小红书、抖音的评价，导出 Word 到桌面并发布 GitHub。用于“每日 AI 日报 / 模型对比 / Agent 动态 / 社区口碑”任务。
whenToUse: 用户要求每日或定期的 AI 模型、Agent、基准、价格、上下文或社区评价汇总，并要求 Word、图表或 GitHub 发布时使用。
---

# AI Model Radar

这个 skill 把“研究 → 结构化数据 → 图表 / Word / 网站 → GitHub 发布”串成一条可重复的日报流程。研究由你使用网页搜索、网页读取和已授权的浏览器完成；渲染和发布由脚本确定性完成，避免手写图表或 HTML。

## 输入与路径

- **项目根**：包含 `config.json` 与 `.dsh/skills/ai-model-radar` 的目录。典型情况下就是本仓库根目录。
- **本 skill 目录**：`skill` 工具返回的 base directory。脚本在 `<base>/scripts/radar.py`。
- **Python**：先调用 `load_workspace_dependencies`，使用返回的 Python 解释器。它自带 `python-docx` 和 `Pillow`。不要把依赖安装到系统 Python。
- **关键文件**：
  - `config.json`：时区、平台、桌面、仓库、分支、GitHub owner/repo。
  - `data/<YYYY-MM-DD>.json`：当日唯一事实源。
  - `examples/sample_data.json`：数据结构的完整样例，所有字段都以它为准。
  - `reports/<date>/AI模型与Agent日报-<date>.docx`：Word 报告。
  - `docs/`：GitHub Pages 静态站点。

运行前先定位项目根。脚本会自动查找；找不到时用 `--config <repo>/config.json`，不要猜路径。

```powershell
# 以下 $SKILL 是 skill base directory，$REPO 是项目根
& $PY "$SKILL/scripts/radar.py" locate
& $PY "$SKILL/scripts/radar.py" validate --config "$REPO/config.json" --date 2026-12-28
```

## 每日流程

### 1. 确定日期和范围

- 使用 Asia/Shanghai 时区的自然日。默认日期为今天；用户指定日期时服从用户。
- 主窗口是最近 24–48 小时。平台样本不足时，可补充最近 7 天内的高相关公开内容，并在数据中保留真实发布日期。
- 不要依赖模型记忆中的旧价格、旧基准或旧版本号。所有“最新”信息都必须在本轮检索。
- 不要重复收集已经存在于 `data/<date>.json` 且仍准确的旧闻；同一天重跑时更新该文件。

### 2. 收集模型和 Agent 事实

阅读 `references/sources.md`，按“官方来源优先、独立评测交叉验证、社区只作观点”的层级检索。

必须收集：

- 新发布或新版本的模型：名称、厂商、地区、发布日期、访问方式、上下文、输入/输出价格、关键变化、可用来源。
- Agent 产品 / 框架 / 平台：产品名、厂商、类别、更新日期、能力变化、官方说明、来源。
- 可比的基准数据：只记录原始来源明确给出的分数，并填写 `unit`、`source_id`、`source_type`、`setting`。
- 有意义的版本对比：同一模型家族的上一版本与当前版本，至少 2 个指标；价格等反向指标要设置 `higher_is_better: false`。

缺失的字段写 `null` 或省略，不要推算。不要把“没有找到”写成“没有”。官方自报和独立评测必须在 `source_type` 或 `setting` 中区分。

### 3. 收集平台评价

按 `config.json` 中的平台清单执行，默认包括 YouTube、Bilibili、Reddit、Hacker News、X、知乎、小红书、抖音。

- 每个平台优先收集 3–8 条最近、与本期模型/Agent 直接相关的公开内容；样本少也要记录真实数量。
- 每条至少记录：平台、标题、作者、日期、URL、情绪、置信度、摘要、可选短引文、互动量。`quote` 只放短句（建议 25 个英文词或 80 个中文字以内），不要复制长段或完整 transcript。
- 情绪只能使用 `positive` / `mixed` / `neutral` / `negative`。判断标准见 `references/editorial.md`。
- 不要用登录绕过、验证码规避或抓取受限内容。登录墙、地区限制或无法访问时，记录公开可读的部分，并在 `warnings` 说明覆盖不足。
- 不把平台热度当作质量排名；不要把小样本（例如每平台 2 条）外推为“全网评价”。

### 4. 写入数据文件

复制 `examples/sample_data.json` 的结构，写到 `data/<date>.json`。它必须包含：

- `date`、`window`、`highlights`、`sources`
- `models`（可空）、`version_comparisons`（可空）、`agent_updates`（可空）
- `community.items`
- 可选的 `agent_matrix`、`methodology`、`warnings`、`demo`

所有引用都要指向 `sources[].id`。不要编造 source id。模型用 `release_date`，Agent 用 `released_at`，来源用 `published_at`。平台名要与 `config.json` 完全一致。字段含义见 `references/data-schema.md`。

### 5. 校验

```powershell
& $PY "$SKILL/scripts/radar.py" validate --config "$REPO/config.json" --date $DATE
```

有错误必须修复后再生成。警告可以保留，但要判断是否需要改数据或补检索；特别是平台覆盖不足、同一模型重复基准、来源日期晚于报告日期。

### 6. 生成图表、Word、桌面副本和网站

```powershell
& $PY "$SKILL/scripts/radar.py" run --config "$REPO/config.json" --date $DATE
```

该命令会：

1. 生成基准对比图、价格/上下文气泡图、版本对比图、情绪分布图、Agent 能力矩阵（有数据时）；
2. 生成 Word：`reports/<date>/AI模型与Agent日报-<date>.docx`；
3. 复制 Word 到桌面，并更新 `AI模型与Agent日报-最新.docx`；
4. 更新 `docs/` 首页和 `docs/<date>/` 日期页，以及图表、数据、Word 副本；
5. 写入 `reports/<date>/manifest.json`。

如果只是调整渲染，不要改 `docs/` 的 HTML/CSS 再发布；改数据或 skill 脚本后重跑生成。

### 7. 检查

```powershell
& $PY "$SKILL/scripts/radar.py" verify --config "$REPO/config.json" --date $DATE
```

检查报告和图表是否齐全、页面是否生成。若用户要求视觉检查，使用当前会话可用的文档渲染能力查看 Word 的封面、图表页和表格页；不要把未渲染说成已检查。

### 8. 发布 GitHub

先确认环境变量中有 GitHub 凭据，不要把 token 写进文件或聊天。然后运行：

```powershell
& $PY "$SKILL/scripts/radar.py" publish --config "$REPO/config.json"
```

发布逻辑：

- `github.auto_create: true` 时，如果仓库不存在，会用 token 对应的账号创建 `github.repo`，默认公开；
- 推送到 `github.branch`（默认 `main`），不强制推送；远端冲突会尝试 rebase，冲突时停止；
- `github.pages: true` 时启用 `docs/` 为 Pages 源；
- 推送前会扫描明显的 GitHub token 文本，发现后中止；
- 如果只有本地成果、没有发布成功，要如实报告，不要声称已上传。

`run --publish` 可以一步完成，但发布失败时本地产物仍然保留，退出码为 3。用户还没有配置 token 时，先交付本地 Word 和 `publish` 的下一步，不要反复索要凭据。

## 质量红线

- **可追溯**：每个模型、版本对比、Agent 和摘要高亮都要有来源；社区条目要有原始 URL。
- **不比较不同口径**：同一基准只有在版本、工具设置、评分方式一致时才能直接比较。厂报与独立测评要标明，不能混在一起做排名。
- **价格和上下文要标口径**：价格注明 USD / 百万 tokens、输入/输出、公开标价日期；上下文注明 advertised 或 effective；缓存/批处理/阶梯价不能忽略。
- **不编造**：未披露写“未披露”，不要补数字；没有数据时宁可不生成对应图表。
- **版权与隐私**：社区只引用短句并链接原文；不复制长文、视频字幕或个人信息。
- **样本意识**：每个平台显示样本量；小样本、登录墙、时间窗差异写进 `warnings`。
- **不夸大趋势**：版本提升和价格变化是描述，不是因果结论；不把基准分数宣传为“全面超越”。

## 可选资源

按需读取，不要一次全部加载：

| 何时 | 读取 |
| --- | --- |
| 找官方公告、评测榜、平台搜索入口或查询模板 | `references/sources.md` |
| 填 JSON、核对字段、判断数据类型 | `references/data-schema.md` |
| 给社区内容定情绪、判断基准和价格是否可比 | `references/editorial.md` |
| 配置 token、GitHub Pages、首次运行、后续自动化 | `references/operations.md` |

## 完成标准

- `validate` 无错误；
- `verify` 显示报告、图表、首页、日期页均存在；
- Word 已复制到桌面（用户要求时）并且路径可读；
- 给出图表数量、样本量、平台覆盖、Word 路径；
- 如果发布：给出仓库 URL、commit URL、Pages URL；如果没发布：说明确切阻塞原因和下一步；
- 如果报告基于演示或部分数据，明确标注，不把它当作完整当日事实。
