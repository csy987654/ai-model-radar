# AI Model Radar

一个可复用的 DeepSeek Harness skill：每天收集国内外主流大模型与 Agent 的最新进展，生成版本对比图、基准对比图和社区评价图，导出 Word 到桌面，并把网页与报告发布到 GitHub Pages。

> **当前仓库里的 `2026-12-28` 报告是流程演示数据**，其中的公司、模型、Agent、价格、指标和社区条目均为虚构样例，`data/2026-12-28.json` 也带有 `"demo": true`。它用于验证图表、Word 和网站排版，不代表真实行业新闻。正式使用前请生成真实数据文件，或按 skill 流程重新采集。

## 它能做什么

- **模型 / Agent 情报**：追踪新模型版本、上下文、输入/输出价格、开源/闭源、关键能力变化与 Agent 产品更新。
- **版本与横向对比**：同一模型家族的前后变化、模型间基准对比、价格 × 上下文窗口气泡图。
- **社区口碑**：按平台收集 YouTube、Bilibili、Reddit、Hacker News、X、知乎、小红书、抖音的公开评价，输出情绪分布和样本量。
- **每日 Word**：带封面、摘要卡片、表格、嵌入图表、来源链接与局限说明的 `.docx`。
- **每日网页**：GitHub Pages 静态站点，含最新首页、日期归档、图表、原始 JSON 与 Word 下载。
- **GitHub 发布**：通过 GitHub API 自动创建公开仓库（可选），推送主分支，启用 `docs/` Pages。

## 快速开始

需要 DeepSeek Harness（DSH）自带的 Python（含 `python-docx` 和 `Pillow`）以及 Git。先进入仓库：

```powershell
cd D:\harness\ai-model-radar
```

让 DSH 加载 skill，然后直接说“用 ai-model-radar 生成今天的日报”；或手动验证脚本：

```powershell
$py = "C:\Users\Administrator\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\python\python.exe"
& $py ".dsh\skills\ai-model-radar\scripts\radar.py" validate --date 2026-12-28
& $py ".dsh\skills\ai-model-radar\scripts\radar.py" run --date 2026-12-28 --no-desktop
```

正式生成时去掉 `--no-desktop`；准备发布时在 `run` 后面加 `--publish`。

### 当前手工流程

1. 按 `references/sources.md` 检索并核对今天的事实。
2. 把数据写入 `data/<date>.json`（结构见 `examples/sample_data.json` 和 `references/data-schema.md`）。
3. 执行 `radar.py run --date <date>`，确认桌面 Word 和图表。
4. 配置 `GITHUB_TOKEN` 后执行 `radar.py publish`（或第 3 步直接加 `--publish`）。
5. 把 GitHub 仓库设为公开（新仓库由脚本按 `visibility` 创建），Pages 由脚本从 `docs/` 开启。

当前没有开启定时任务，符合“先手动跑通”的选择。后续定时方案见 `references/operations.md`。

## 产物

```text
data/<date>.json                    当日事实源
charts/<date>/*.png                 对比图（PNG）
reports/<date>/
  AI模型与Agent日报-<date>.docx      Word 报告
  manifest.json                     本次构建清单
docs/
  index.html                        最新报告首页
  <date>/index.html                 日期页
  assets/charts/<date>/...          网页用图表
  reports/<date>/...                网页下载的 Word
  data/<date>.json                  网页下载的原始数据
```

Word 会额外复制到桌面：

- `AI模型与Agent日报-<date>.docx`
- `AI模型与Agent日报-最新.docx`

如果桌面在 OneDrive 或需要换位置，修改 `config.json` 的 `desktop.dir`。

## 配置

`config.json` 主要字段：

```json
{
  "timezone": "Asia/Shanghai",
  "platforms": ["YouTube", "Bilibili", "Reddit", "Hacker News", "X", "知乎", "小红书", "抖音"],
  "desktop": { "enabled": true, "dir": "", "latest_alias": "AI模型与Agent日报-最新.docx" },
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

- `github.owner` 留空时，发布脚本使用 token 对应的 GitHub 用户；也可以手动填入用户名。
- `github.token_env` 默认读 `GITHUB_TOKEN`，并兼容 `GH_TOKEN` 和 Git Credential Manager。
- 不要把 token 写进 `config.json`、README、数据文件或聊天消息。
- 仓库已经设置了 `.gitignore`，自动忽略 `__pycache__`、`.env`、临时渲染目录和常见密钥文件。

## Skill 结构

```text
.dsh/skills/ai-model-radar/
  SKILL.md                         给 Agent 的工作流指令
  references/
    sources.md                     官方来源、评测榜、平台搜索方法
    data-schema.md                 JSON 字段与示例
    editorial.md                   情绪、基准、价格的可比性规则
    operations.md                  Token、Pages、定时与排错
  scripts/
    radar.py                       命令行入口
    validate_data.py               数据校验
    charts.py                      Pillow 图表
    word_report.py                 python-docx 报告
    site_builder.py                静态站点
    publish_github.py              GitHub 发布
```

## 数据与图表口径

- 基准图只比较同一基准、同一单位的数据；厂商自报与独立评测在数据里分开标注。
- 价格图使用 **输入价格 USD / 百万 tokens**；实际费用还受缓存、批处理、阶梯定价等影响，报告会提示。
- 版本对比的每个指标单独缩放，柱高不能跨指标比较。
- 社区图展示样本量，不把视频播放量或单条评论当成总体口碑。
- 数据缺失写 `null` 或省略，不用 0 代替“未披露”。
- 详细规则见 `references/editorial.md`。

## 发布说明

首次发布前建议先用经典 GitHub PAT（`repo` 权限）测试。发布脚本会：

1. 解析 GitHub 用户；
2. 新建 `owner/repo`（若不存在且 `auto_create` 为真）；
3. 提交并推送本地仓库；
4. 将 `docs/` 设置为 Pages 来源。

仓库是公开的，因此推送前应确认报告不含隐私或未授权内容。演示数据应保持 `"demo": true` 或替换成真实数据后再公开。

## 已知限制

- 社区平台（尤其 X、小红书、抖音）经常需要登录或限制访问；skill 要求只采集公开可读内容，并明确标注覆盖不足。
- 基准分数来自公开来源，无法在没有统一 harness 的情况下做严格复现；报告会标出 `setting` 和来源类型。
- 版本对比图的 `higher_is_better` 由数据填写决定，价格等反向指标要手动设对。
- 没有内置全自动调度；定时任务需在手动流程稳定后按 `references/operations.md` 配置。
- Word 视觉渲染依赖本机字体（Windows 上优先使用微软雅黑）；其他系统会尝试 Noto / PingFang 字体。

## 演示数据

`examples/sample_data.json` 和当前的 `data/2026-12-28.json` 是虚构样例，`docs/` 中对应页面均带“演示数据”标识。正式日报应使用真实检索结果，并删除或明确保留该标识；不要用样例中的数字做行业判断。
