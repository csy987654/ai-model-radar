# AI Model Radar

一个可复用的 DeepSeek Harness skill：对比 **DeepSeek / Claude / OpenAI / Kimi / Gemini** 的最新版本，用 2 页横版 Word 展示能力矩阵、能力画像和价格，并同步生成 GitHub Pages。

- 在线报告：<https://csy987654.github.io/ai-model-radar/>
- GitHub 仓库：<https://github.com/csy987654/ai-model-radar>

当前仓库的 `2026-12-29` 报告是真实公开数据（官方发布页 + LLM Stats，抓取于 2026-12-29），不是昨天的虚构演示数据。演示数据集仍保留在 `examples/sample_data.json`，仅供完整模式测试。

## 当前默认报告

- 5 家厂商，每个厂商只取一个最新公开版本，不展示旧版本；
- 2 页横版，正文很少，主要是图；
- 第 1 页：模型卡片 + 能力/测试矩阵；
- 第 2 页：能力雷达 + 输入/输出价格图 + 3 条短结论；
- 价格单位：USD / 百万 tokens（输入 / 输出）；
- 默认模型：DeepSeek V4.1 Flash、Claude Opus 5.6、GPT-6.3 Astra、Kimi K3.2 Flash、Gemini Helium；
- 默认指标：综合 / 推理 / 编码 / Agent 四项 LLM Stats 能力指数，以及 Terminal-Bench 4.1、Terminal-Bench-Science 0.1 两项公开测试。

“最新版本”按各厂商截至报告日期的最新公开发布选取；如果某厂商同时有“旗舰”和更新的 Flash/快档，当前默认取最新发布版本。要比较最强旗舰，可在数据文件里替换模型后再生成。

## 快速开始

需要 DeepSeek Harness（DSH）自带的 Python（含 `python-docx` 和 `Pillow`）及 Git。进入仓库：

```powershell
cd D:\harness\ai-model-radar
$py = "C:\Users\Administrator\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\python\python.exe"
& $py ".dsh\skills\ai-model-radar\scripts\radar.py" validate --date 2026-12-29
& $py ".dsh\skills\ai-model-radar\scripts\radar.py" run --date 2026-12-29
```

在 DSH 里也可以直接说：**“用 ai-model-radar 生成 2026-12-29 的最新模型能力对比”**。

默认 `run` 会：

1. 校验 `data/<date>.json`；
2. 生成 3 张图：`dashboard-heatmap.png`、`dashboard-radar.png`、`dashboard-price.png`；
3. 生成 `reports/<date>/最新模型能力对比-<date>.docx`；
4. 复制 Word 到桌面，并更新 `最新模型能力对比-最新.docx`；
5. 更新 `docs/` 首页与日期页（GitHub Pages 源）。

发布前配置 GitHub 凭据，再运行：

```powershell
& $py ".dsh\skills\ai-model-radar\scripts\radar.py" run --date 2026-12-29 --publish
```

凭据支持 `GITHUB_TOKEN` / `GH_TOKEN` / Git Credential Manager。不要写进文件。

## 配置

见 `config.json`：

```json
{
  "report_style": "dashboard",
  "focus_vendors": ["DeepSeek", "Anthropic", "OpenAI", "Moonshot AI", "Google"],
  "platforms": ["YouTube", "Bilibili", "Reddit", "Hacker News", "X", "知乎", "小红书", "抖音"],
  "desktop": { "enabled": true, "dir": "", "latest_alias": "最新模型能力对比-最新.docx" },
  "github": {
    "owner": "",
    "repo": "ai-model-radar",
    "branch": "main",
    "visibility": "public",
    "auto_create": true,
    "pages": true,
    "token_env": "GITHUB_TOKEN"
  }
}
```

- `report_style`: `dashboard`（默认，2 页横版）或 `full`（带 Agent / 社区口碑的长报告）。
- `focus_vendors`: 默认对比的五家厂商。
- `platforms` 只在 `full` 模式使用。
- `github.owner` 留空时，发布脚本使用 token 对应的 GitHub 用户。
- token 支持环境变量 `GITHUB_TOKEN` / `GH_TOKEN`，或 Git Credential Manager。

## 产物

```text
data/<date>.json                              当日事实源
charts/<date>/
  dashboard-heatmap.png                       能力矩阵
  dashboard-radar.png                         能力画像
  dashboard-price.png                         价格图
reports/<date>/
  最新模型能力对比-<date>.docx                 2 页 Word
  manifest.json
docs/
  index.html                                  最新首页
  <date>/index.html                           日期页
  assets/charts/<date>/...                    网页图表
  reports/<date>/...                          网页下载的 Word
  data/<date>.json                            网页下载的数据
```

## 数据口径

- 综合 / 推理 / 编码 / Agent 为 LLM Stats 的第三方能力指数；Terminal-Bench 为公开 agent 测试。它们不是同一套 harness 下的原始分数，因此图表按列展示，不做跨列换算。
- 价格采用标准 API 标价；缓存、批处理、阶梯价、优惠价未混入。DeepSeek 另有空闲时段半价。
- 缺失值不补 0；自报、独立评测和不同 harness 要在说明中区分。
- 完整规则见 `.dsh/skills/ai-model-radar/references/editorial.md`。

## Skill 结构

```text
.dsh/skills/ai-model-radar/
  SKILL.md
  references/
    sources.md
    data-schema.md
    editorial.md
    operations.md
  scripts/
    radar.py
    validate_data.py
    dashboard_charts.py
    dashboard_report.py
    dashboard_site.py
    charts.py                     完整模式 / 兼容旧数据
    word_report.py                完整模式
    site_builder.py               完整模式
    publish_github.py
```

## 完整日报模式

旧的长报告仍可用：把 `config.json` 的 `report_style` 改为 `full`，在 `data/<date>.json` 补充 `agent_updates`、`agent_matrix`、`community.items`、`version_comparisons`，再运行 `run`。完整模式会生成：

```text
reports/<date>/AI模型与Agent日报-<date>.docx
```

内容、字段、来源、情绪与发布规则见 `.dsh/skills/ai-model-radar/references/`。

## 已知限制 / 待办

- 当前是手动生成，没有开启每日自动调度。
- GitHub 首次发布已完成（仓库与 Pages 均已在线）；后续推送使用 Git Credential Manager 中保存的 GitHub 凭据。
- 如果换机器或凭据失效，重新配置 `GITHUB_TOKEN` / `GH_TOKEN` 或运行 `git credential-manager github login`。
- 价格与能力分数来自公开页面，抓取时间和第三方数据更新会有延迟；报告会保留来源与抓取日期。
- Word 视觉检查使用 LibreOffice 渲染；网页只做了结构检查，未做浏览器截图检查。
