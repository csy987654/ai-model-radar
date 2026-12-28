"""Build the self-contained GitHub Pages site for one daily report."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote

from common import (
    ACCESS_LABELS,
    AGENT_CATEGORY_LABELS,
    REGION_LABELS,
    SENTIMENT_LABELS,
    SOURCE_TYPE_LABELS,
    fmt_int,
    fmt_price,
    fmt_score,
    fmt_tokens,
    group_community,
    item_engagement,
    platform_order,
    short_text,
    source_lookup,
)

KIND_LABELS = {
    "model": "模型",
    "agent": "Agent",
    "benchmark": "评测",
    "community": "社区",
    "policy": "政策",
    "other": "观察",
}
SENTIMENT_CLASS = {
    "positive": "pos",
    "mixed": "mixed",
    "neutral": "neutral",
    "negative": "neg",
}


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def date_cn(value: Any) -> str:
    text = str(value or "")
    parts = text[:10].split("-")
    if len(parts) == 3 and all(part.isdigit() for part in parts):
        return f"{parts[0]}年{int(parts[1])}月{int(parts[2])}日"
    return text or "—"


def _source_links(ids: Iterable[str] | None) -> str:
    values = [str(item) for item in ids or [] if item]
    if not values:
        return ""
    links = []
    for value in values:
        links.append(
            f'<a class="ref" href="#s-{quote(value, safe="")}">[{esc(value)}]</a>'
        )
    return " ".join(links)


def _region_label(value: Any) -> str:
    return REGION_LABELS.get(str(value or ""), str(value or "—"))


def _access_label(value: Any) -> str:
    return ACCESS_LABELS.get(str(value or ""), str(value or "—"))


def _sentiment_badge(value: Any) -> str:
    key = str(value or "neutral")
    return (
        f'<span class="sentiment {SENTIMENT_CLASS.get(key, "neutral")}">'
        f'{esc(SENTIMENT_LABELS.get(key, key))}</span>'
    )


def _stats(data: dict[str, Any]) -> str:
    stats = data.get("_stats") or {}
    items = [
        ("模型", stats.get("models", 0), "本期收录"),
        ("Agent 动态", stats.get("agent_updates", 0), "产品 / 框架"),
        ("社区样本", stats.get("community_items", 0), "公开内容"),
        ("覆盖平台", stats.get("platforms", 0), "有样本的平台"),
    ]
    cards = []
    for label, value, note in items:
        cards.append(
            f'<div class="stat"><span class="stat-value">{esc(value)}</span>'
            f'<span class="stat-label">{esc(label)}</span><span class="stat-note">{esc(note)}</span></div>'
        )
    return '<div class="stats">' + "".join(cards) + "</div>"


def _highlights(data: dict[str, Any]) -> str:
    highlights = [item for item in data.get("highlights") or [] if isinstance(item, dict)]
    if not highlights:
        return '<p class="empty">本期没有可用的摘要高亮。</p>'
    cards = []
    for index, highlight in enumerate(highlights, 1):
        kind = str(highlight.get("kind") or "other")
        cards.append(
            '<article class="highlight">'
            f'<div class="highlight-index">{index:02d}</div>'
            "<div>"
            f'<div class="eyebrow small">{esc(KIND_LABELS.get(kind, kind))}</div>'
            f'<h3>{esc(highlight.get("title"))}</h3>'
            f'<p>{esc(highlight.get("detail"))}</p>'
            + (
                f'<p class="why"><strong>为什么重要：</strong>{esc(highlight.get("why_it_matters"))}</p>'
                if highlight.get("why_it_matters")
                else ""
            )
            + f'<div class="refs">{_source_links(highlight.get("source_ids"))}</div>'
            "</div></article>"
        )
    return '<div class="highlights">' + "".join(cards) + "</div>"


def _model_cards(data: dict[str, Any]) -> str:
    models = [item for item in data.get("models") or [] if isinstance(item, dict)]
    if not models:
        return '<p class="empty">本期没有记录到新的模型发布或版本更新。</p>'
    cards = []
    for model in models:
        specs = model.get("specs") or {}
        chips = [
            f'<span class="chip">{esc(_region_label(model.get("region")))}</span>',
            f'<span class="chip">{esc(_access_label(model.get("access")))}</span>',
        ]
        if specs.get("context_tokens"):
            chips.append(f'<span class="chip">上下文 {esc(fmt_tokens(specs.get("context_tokens")))}</span>')
        if specs.get("input_price_usd_per_m") is not None:
            chips.append(
                '<span class="chip">输入 '
                f'{esc(fmt_price(specs.get("input_price_usd_per_m")))} / 百万 tokens</span>'
            )
        if specs.get("open_weights"):
            chips.append('<span class="chip open">开放权重</span>')
        benchmark_html = ""
        for benchmark in model.get("benchmarks") or []:
            if not isinstance(benchmark, dict):
                continue
            benchmark_html += (
                '<li>'
                f'<span>{esc(benchmark.get("name"))}</span>'
                f'<strong>{esc(fmt_score(benchmark.get("score"), str(benchmark.get("unit") or "")))}</strong>'
                "</li>"
            )
        if benchmark_html:
            benchmark_html = f'<ul class="benchmarks">{benchmark_html}</ul>'
        change_html = ""
        for change in model.get("changes") or []:
            if not isinstance(change, dict):
                continue
            change_html += (
                '<li>'
                f'{esc(change.get("metric"))}：{esc(change.get("from"))} → {esc(change.get("to"))}'
                "</li>"
            )
        if change_html:
            change_html = f'<ul class="changes">{change_html}</ul>'
        new_badge = '<span class="badge new">NEW</span>' if model.get("is_new") else ""
        cards.append(
            '<article class="card model-card">'
            '<div class="card-top">'
            f'<div class="chips">{"".join(chips)}</div>{new_badge}'
            "</div>"
            f'<h3>{esc(model.get("name"))}</h3>'
            f'<p class="vendor">{esc(model.get("vendor"))} · {esc(str(model.get("release_date") or "")[:10])}</p>'
            f'<p class="summary">{esc(model.get("summary"))}</p>'
            f"{change_html}{benchmark_html}"
            f'<div class="refs">{_source_links(model.get("source_ids"))}</div>'
            "</article>"
        )
    return '<div class="cards">' + "".join(cards) + "</div>"


def _agent_cards(data: dict[str, Any]) -> str:
    agents = [item for item in data.get("agent_updates") or [] if isinstance(item, dict)]
    if not agents:
        return '<p class="empty">本期没有记录到新的 Agent 产品更新。</p>'
    cards = []
    for agent in agents:
        highlights = "".join(
            f"<li>{esc(value)}</li>" for value in agent.get("highlights") or [] if str(value).strip()
        )
        new_badge = '<span class="badge new">NEW</span>' if agent.get("is_new") else ""
        cards.append(
            '<article class="card agent-card">'
            '<div class="card-top">'
            f'<span class="eyebrow small">{esc(AGENT_CATEGORY_LABELS.get(str(agent.get("category") or ""), str(agent.get("category") or "agent")))}</span>{new_badge}'
            "</div>"
            f'<h3>{esc(agent.get("name"))}</h3>'
            f'<p class="vendor">{esc(agent.get("vendor"))} · {esc(str(agent.get("released_at") or "")[:10])}</p>'
            f'<p class="summary">{esc(agent.get("summary"))}</p>'
            f'{"<ul class=\"bullets\">" + highlights + "</ul>" if highlights else ""}'
            f'<div class="refs">{_source_links(agent.get("source_ids"))}</div>'
            "</article>"
        )
    return '<div class="cards">' + "".join(cards) + "</div>"


def _chart_html(
    chart: dict[str, Any],
    *,
    prefix: str,
    date: str,
    figure_id: str,
) -> str:
    url = f"{prefix}assets/charts/{date}/{quote(str(chart.get('filename')), safe='')}"
    title = str(chart.get("title") or "")
    insight = ""
    if chart.get("insight"):
        insight = f'<div class="chart-insight"><strong>观察</strong> {esc(chart.get("insight"))}</div>'
    return (
        f'<figure class="chart-card" id="{esc(figure_id)}">'
        f'<a href="{url}" target="_blank" rel="noopener"><img src="{url}" '
        f'alt="{esc(title)}" loading="lazy"></a>'
        f"{insight}"
        f'<figcaption>{esc(title)}<span>{esc(chart.get("caption"))}</span></figcaption>'
        "</figure>"
    )


def _charts_of(data: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    return [chart for chart in data.get("_charts") or [] if chart.get("kind") == kind]


def _sources(data: dict[str, Any]) -> str:
    sources = source_lookup(data)
    if not sources:
        return '<p class="empty">没有来源记录。</p>'
    rows = []
    for sid, source in sources.items():
        rows.append(
            "<tr id=\"s-" + quote(str(sid), safe="") + "\">"
            f"<td><span class=\"source-id\">{esc(sid)}</span></td>"
            f"<td><a href=\"{esc(source.get('url'))}\" target=\"_blank\" rel=\"noopener\">{esc(short_text(source.get('title'), 150))}</a>"
            f"<br><small>{esc(source.get('publisher'))}</small></td>"
            f"<td><span class=\"type-tag {esc(source.get('source_type'))}\">{esc(SOURCE_TYPE_LABELS.get(str(source.get('source_type')), str(source.get('source_type') or '—')))}</span></td>"
            f"<td>{esc(str(source.get('published_at') or '')[:10])}</td>"
            f"<td>{esc(str(source.get('lang') or '—'))}</td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="source-table"><thead><tr>'
        "<th>编号</th><th>来源</th><th>类型</th><th>日期</th><th>语言</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _community(data: dict[str, Any], prefix: str, date: str, chart: dict[str, Any] | None) -> str:
    items = [item for item in (data.get("community") or {}).get("items") or [] if isinstance(item, dict)]
    if not items:
        return '<p class="empty">本期没有采集到社区平台条目。</p>'
    summaries = list(data.get("_platform_summary") or [])
    summary_rows = []
    for summary in summaries:
        if not summary.get("sample_size"):
            continue
        net = int(summary.get("net_sentiment") or 0)
        summary_rows.append(
            "<tr>"
            f"<td>{esc(summary.get('platform'))}</td>"
            f"<td>{esc(summary.get('sample_size'))}</td>"
            f"<td class=\"pos\">{esc(summary.get('positive'))}</td>"
            f"<td class=\"mixed\">{esc(summary.get('mixed'))}</td>"
            f"<td>{esc(summary.get('neutral'))}</td>"
            f"<td class=\"neg\">{esc(summary.get('negative'))}</td>"
            f"<td class=\"{'pos' if net > 0 else 'neg' if net < 0 else ''}\">{net:+d}</td>"
            "</tr>"
        )
    summary_table = (
        '<div class="table-wrap"><table><thead><tr><th>平台</th><th>样本</th><th>正面</th>'
        '<th>混合</th><th>中性</th><th>负面</th><th>净情绪</th></tr></thead><tbody>'
        + "".join(summary_rows)
        + "</tbody></table></div>"
    )
    grouped = group_community(items)
    groups_html = []
    for platform in platform_order({}) + [key for key in grouped if key not in platform_order({})]:
        platform_items = grouped.get(platform, [])
        if not platform_items:
            continue
        cards = []
        for item in sorted(
            platform_items,
            key=lambda row: (-item_engagement(row), str(row.get("published_at", ""))),
        ):
            engagement = item.get("engagement") or {}
            engagement_bits = []
            for key, label in (("views", "播放"), ("plays", "播放"), ("likes", "赞"), ("comments", "评论")):
                value = engagement.get(key) if isinstance(engagement, dict) else None
                if value:
                    engagement_bits.append(f"{label} {fmt_int(value)}")
            engagement_html = (
                f'<div class="engagement">{esc(" · ".join(engagement_bits))}</div>'
                if engagement_bits
                else ""
            )
            quote_html = (
                f'<blockquote>{esc(short_text(item.get("quote"), 220))}</blockquote>'
                if item.get("quote")
                else ""
            )
            cards.append(
                '<article class="community-card">'
                f'<div class="card-top">{_sentiment_badge(item.get("sentiment"))}'
                f'<span class="date">{esc(str(item.get("published_at") or "")[:10])}</span></div>'
                f'<h4><a href="{esc(item.get("url"))}" target="_blank" rel="noopener">{esc(short_text(item.get("title"), 150))}</a></h4>'
                f'<p class="vendor">{esc(item.get("creator") or "未知作者")}</p>'
                f'<p>{esc(short_text(item.get("summary"), 280))}</p>'
                f'{quote_html}{engagement_html}'
                "</article>"
            )
        summary = next((row for row in summaries if row.get("platform") == platform), {})
        net = int(summary.get("net_sentiment") or 0)
        groups_html.append(
            '<details class="platform-details" open>'
            f'<summary><span>{esc(platform)}</span><small>n={esc(summary.get("sample_size", len(platform_items)))} · 净 {net:+d}</small></summary>'
            f'<div class="community-grid">{"".join(cards)}</div></details>'
        )
    chart_html = ""
    if chart:
        chart_html = _chart_html(
            chart,
            prefix=prefix,
            date=date,
            figure_id="chart-sentiment",
        )
    return (
        '<p class="section-note">情绪是编辑基于公开标题、正文、简介与可访问交流内容的分类，不是平台官方评分；'
        "混合表示同一条内容同时包含明确的正反评价。</p>"
        + summary_table
        + chart_html
        + "".join(groups_html)
    )


class SiteBuilder:
    def __init__(
        self,
        data: dict[str, Any],
        *,
        prefix: str = "",
        is_latest: bool = False,
        config: dict[str, Any],
        archive: list[dict[str, Any]] | None = None,
        base_url: str | None = None,
    ) -> None:
        self.data = data
        self.prefix = prefix
        self.is_latest = is_latest
        self.config = config
        self.archive = archive or []
        self.base_url = base_url
        self.date = str(data.get("date") or "")
        self.github_url = ""
        github = config.get("github") or {}
        if github.get("owner") and github.get("repo"):
            self.github_url = f"https://github.com/{github.get('owner')}/{github.get('repo')}"

    def _nav(self) -> str:
        base = self.prefix
        github = (
            f'<a href="{esc(self.github_url)}" target="_blank" rel="noopener">GitHub</a>'
            if self.github_url
            else ""
        )
        return (
            '<header class="site-header"><div class="wrap nav">'
            f'<a class="brand" href="{base}index.html"><span class="brand-mark">◉</span> AI MODEL RADAR</a>'
            '<nav class="nav-links">'
            f'<a href="{base}index.html">最新</a>'
            f'<a href="{base}index.html#archive">归档</a>'
            f"{github}"
            "</nav></div></header>"
        )

    def _hero(self) -> str:
        latest_highlight = next(iter(self.data.get("highlights") or []), {})
        window = self.data.get("window") or {}
        window_text = ""
        if window:
            window_text = f"{window.get('from', '—')} → {window.get('to', '—')}"
        demo = '<span class="demo-badge">演示数据 · 非真实日报</span>' if self.data.get("demo") else ""
        word_url = f"{self.prefix}reports/{self.date}/AI模型与Agent日报-{self.date}.docx"
        json_url = f"{self.prefix}data/{self.date}.json"
        download = (
            f'<a class="button primary" href="{esc(word_url)}" download>下载 Word 日报</a>'
            f'<a class="button ghost" href="{esc(json_url)}" target="_blank" rel="noopener">查看原始 JSON</a>'
            f'<a class="button ghost" href="{self.prefix}assets/charts/{self.date}/" target="_blank" rel="noopener">图表文件</a>'
        )
        return (
            '<section class="hero">'
            '<div class="hero-glow"></div>'
            '<div class="hero-top">'
            '<span class="eyebrow light">DAILY INTELLIGENCE BRIEF</span>'
            f"{demo}"
            "</div>"
            '<h1>AI 模型与 Agent 日报</h1>'
            f'<p class="hero-date">{esc(date_cn(self.date))}</p>'
            f'<p class="hero-lede">{esc(latest_highlight.get("title") or "国内外模型、Agent、基准与社区口碑的每日观察")}</p>'
            f'<p class="hero-meta">数据窗口 {esc(window_text or "—")} · 生成于 {esc(self.data.get("generated_at", "—"))}</p>'
            f'<div class="button-row">{download}</div>'
            f"{_stats(self.data)}"
            "</section>"
        )

    def _overview(self) -> str:
        return (
            '<section class="section" id="brief">'
            '<div class="section-head"><div><span class="eyebrow">01</span><h2>今日要点</h2></div>'
            '<p>先看结论，再看证据。</p></div>'
            f"{_highlights(self.data)}"
            "</section>"
        )

    def _models_section(self) -> str:
        charts = _charts_of(self.data, "benchmark") + _charts_of(self.data, "price_context")
        chart_html = "".join(
            _chart_html(chart, prefix=self.prefix, date=self.date, figure_id=f"chart-{index}")
            for index, chart in enumerate(charts, 1)
        )
        return (
            '<section class="section" id="models">'
            '<div class="section-head"><div><span class="eyebrow">02</span><h2>模型与版本</h2></div>'
            '<p>发布节奏、规格与基准。</p></div>'
            f"{_model_cards(self.data)}"
            + (
                '<h3 class="subhead">基准与价格对照</h3>' + chart_html
                if chart_html
                else ""
            )
            + "</section>"
        )

    def _versions_section(self) -> str:
        charts = _charts_of(self.data, "version")
        if not charts:
            return (
                '<section class="section" id="versions">'
                '<div class="section-head"><div><span class="eyebrow">03</span><h2>版本对比</h2></div>'
                '<p>同一模型家族的前后变化。</p></div>'
                '<p class="empty">本期没有可展示的版本对比数据。</p></section>'
            )
        chart_html = "".join(
            _chart_html(chart, prefix=self.prefix, date=self.date, figure_id=f"chart-version-{index}")
            for index, chart in enumerate(charts, 1)
        )
        return (
            '<section class="section" id="versions">'
            '<div class="section-head"><div><span class="eyebrow">03</span><h2>版本对比</h2></div>'
            '<p>同一指标单独缩放；柱高不可跨指标比较。</p></div>'
            f"{chart_html}</section>"
        )

    def _agents_section(self) -> str:
        charts = _charts_of(self.data, "agent_matrix")
        chart_html = "".join(
            _chart_html(chart, prefix=self.prefix, date=self.date, figure_id=f"chart-agent-{index}")
            for index, chart in enumerate(charts, 1)
        )
        return (
            '<section class="section" id="agents">'
            '<div class="section-head"><div><span class="eyebrow">04</span><h2>Agent 动态</h2></div>'
            '<p>产品发布、能力扩张与使用边界。</p></div>'
            f"{_agent_cards(self.data)}"
            f"{chart_html}</section>"
        )

    def _community_section(self) -> str:
        chart = next(iter(_charts_of(self.data, "sentiment")), None)
        return (
            '<section class="section" id="community">'
            '<div class="section-head"><div><span class="eyebrow">05</span><h2>社区与平台评价</h2></div>'
            '<p>视频、帖子与讨论的温度，不等于产品实力。</p></div>'
            f"{_community(self.data, self.prefix, self.date, chart)}</section>"
        )

    def _sources_section(self) -> str:
        methodology = self.data.get("methodology") or {}
        method_html = ""
        if isinstance(methodology, dict):
            for key, value in methodology.items():
                method_html += f'<p><strong>{esc(key)}：</strong>{esc(value)}</p>'
        elif isinstance(methodology, list):
            method_html = "<ul class=\"bullets\">" + "".join(f"<li>{esc(value)}</li>" for value in methodology) + "</ul>"
        elif methodology:
            method_html = f"<p>{esc(methodology)}</p>"
        warnings = list(self.data.get("warnings") or [])
        warnings_html = ""
        if warnings:
            warnings_html = (
                '<div class="callout"><h3>数据局限</h3><ul class="bullets">'
                + "".join(f"<li>{esc(value)}</li>" for value in warnings[:20])
                + "</ul></div>"
            )
        return (
            '<section class="section" id="sources">'
            '<div class="section-head"><div><span class="eyebrow">06</span><h2>来源与口径</h2></div>'
            '<p>所有事实都应可追溯。</p></div>'
            + (f'<div class="method">{method_html}</div>' if method_html else "")
            + warnings_html
            + _sources(self.data)
            + "</section>"
        )

    def _archive_section(self) -> str:
        if not self.archive:
            return ""
        rows = []
        for entry in self.archive:
            date = str(entry.get("date") or "")
            title = str(entry.get("title") or "日报")
            href = f"{self.prefix}{quote(date)}/index.html"
            rows.append(
                f'<a class="archive-row" href="{esc(href)}"><time>{esc(date)}</time>'
                f'<span>{esc(short_text(title, 80))}</span><b>打开 →</b></a>'
            )
        return (
            '<section class="section" id="archive">'
            '<div class="section-head"><div><span class="eyebrow">ARCHIVE</span><h2>往期归档</h2></div>'
            '<p>按日期回看。</p></div>'
            f'<div class="archive-list">{"".join(rows)}</div></section>'
        )

    def _footer(self) -> str:
        github = (
            f'<a href="{esc(self.github_url)}" target="_blank" rel="noopener">GitHub 仓库</a>'
            if self.github_url
            else ""
        )
        return (
            '<footer class="site-footer"><div class="wrap">'
            '<div><strong>AI Model Radar</strong><p>自动汇总模型、Agent、基准与社区评价。'
            "数据每天更新，内容仅供研究参考。</p></div>"
            f'<div class="footer-links">{github}<a href="{self.prefix}index.html#archive">归档</a>'
            f'<a href="{self.prefix}index.html">最新</a></div>'
            "</div></footer>"
        )

    def render(self) -> str:
        title = f"AI 模型与 Agent 日报 · {self.date}"
        description = str(next(iter(self.data.get("highlights") or []), {}).get("title") or title)
        style = PAGE_STYLE
        body = (
            self._nav()
            + '<main class="wrap main">'
            + self._hero()
            + self._overview()
            + self._models_section()
            + self._versions_section()
            + self._agents_section()
            + self._community_section()
            + self._sources_section()
            + self._archive_section()
            + "</main>"
            + self._footer()
        )
        return (
            "<!doctype html>\n"
            '<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{esc(title)}</title>\n"
            f'<meta name="description" content="{esc(description)}">\n'
            '<meta name="theme-color" content="#0f2a4a">\n'
            "<style>" + style + "</style>\n</head>\n<body>" + body + "</body>\n</html>\n"
        )


PAGE_STYLE = r"""
:root {
  --bg: #f4f7fb;
  --surface: #ffffff;
  --surface-soft: #f8fafc;
  --ink: #0f172a;
  --muted: #5b6b83;
  --faint: #94a3b8;
  --line: #e2e8f0;
  --brand: #1d4ed8;
  --navy: #0f2a4a;
  --teal: #0d9488;
  --pos: #15803d;
  --neg: #b91c1c;
  --mixed: #b45309;
  --shadow: 0 20px 50px rgba(15, 23, 42, .07);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background:
    radial-gradient(1000px 500px at 80% -10%, rgba(37, 99, 235, .09), transparent 60%),
    radial-gradient(800px 400px at 0% 15%, rgba(13, 148, 136, .06), transparent 55%),
    var(--bg);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", sans-serif;
  line-height: 1.65;
  -webkit-font-smoothing: antialiased;
}
a { color: inherit; }
.wrap { width: min(1120px, calc(100% - 36px)); margin: 0 auto; }
.site-header {
  position: sticky; top: 0; z-index: 10;
  background: color-mix(in srgb, var(--surface) 88%, transparent);
  border-bottom: 1px solid var(--line);
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
}
.nav { display: flex; align-items: center; justify-content: space-between; min-height: 64px; gap: 16px; }
.brand { display: flex; align-items: center; gap: 10px; text-decoration: none; font-size: 13px; font-weight: 800; letter-spacing: .13em; color: var(--navy); }
.brand-mark { color: var(--brand); font-size: 22px; line-height: 1; }
.nav-links { display: flex; gap: 20px; font-size: 13px; color: var(--muted); }
.nav-links a { text-decoration: none; }
.nav-links a:hover { color: var(--brand); }
.main { padding: 28px 0 60px; }
.hero {
  position: relative; overflow: hidden; color: white; border-radius: 26px;
  background: linear-gradient(135deg, #0b1f3a 0%, #133a63 58%, #0b4a5e 100%);
  padding: 40px 42px 32px; box-shadow: var(--shadow);
}
.hero-glow { position: absolute; width: 480px; height: 480px; border-radius: 50%; right: -140px; top: -240px; background: radial-gradient(circle, rgba(96, 165, 250, .5), transparent 65%); pointer-events: none; }
.hero-top { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.eyebrow { display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: .16em; color: var(--brand); text-transform: uppercase; }
.eyebrow.light { color: #93c5fd; }
.eyebrow.small { font-size: 10px; }
.demo-badge { border: 1px solid rgba(252, 165, 165, .55); background: rgba(127, 29, 29, .38); color: #fecaca; border-radius: 999px; padding: 4px 11px; font-size: 11px; font-weight: 700; }
.hero h1 { margin: 18px 0 4px; font-size: clamp(34px, 5vw, 58px); line-height: 1.12; letter-spacing: -.02em; }
.hero-date { margin: 0; font-size: 18px; color: #dbeafe; font-weight: 600; }
.hero-lede { max-width: 760px; margin: 16px 0 8px; font-size: clamp(17px, 2.2vw, 23px); line-height: 1.45; color: #f1f5f9; font-weight: 650; }
.hero-meta { margin: 0; color: #bfdbfe; font-size: 12px; }
.button-row { display: flex; flex-wrap: wrap; gap: 10px; margin: 20px 0 28px; }
.button { display: inline-flex; align-items: center; border-radius: 999px; padding: 10px 17px; text-decoration: none; font-size: 13px; font-weight: 700; border: 1px solid rgba(255, 255, 255, .34); }
.button.primary { background: white; color: #0f2a4a; border-color: white; }
.button.ghost { color: white; background: rgba(255, 255, 255, .08); }
.button:hover { transform: translateY(-1px); }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; border: 1px solid rgba(255, 255, 255, .15); border-radius: 16px; overflow: hidden; background: rgba(255, 255, 255, .12); }
.stat { background: rgba(4, 19, 38, .35); padding: 14px 16px 12px; display: flex; flex-direction: column; min-width: 0; }
.stat-value { font-size: 28px; line-height: 1.1; font-weight: 850; color: white; }
.stat-label { font-size: 12px; font-weight: 700; color: #dbeafe; margin-top: 4px; }
.stat-note { font-size: 10px; color: #93c5fd; }
.section { margin-top: 38px; scroll-margin-top: 78px; }
.section-head { display: flex; align-items: baseline; justify-content: space-between; gap: 18px; border-bottom: 1px solid var(--line); padding-bottom: 10px; margin-bottom: 18px; }
.section-head h2 { display: inline; margin: 0 0 0 10px; font-size: 25px; letter-spacing: -.01em; }
.section-head p { margin: 0; color: var(--muted); font-size: 12px; }
.section-note { color: var(--muted); font-size: 13px; max-width: 860px; }
.subhead { font-size: 18px; margin: 28px 0 12px; color: var(--navy); }
.highlights { display: grid; gap: 11px; }
.highlight { display: grid; grid-template-columns: 44px 1fr; gap: 14px; background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 16px 18px; box-shadow: 0 3px 14px rgba(15, 23, 42, .025); }
.highlight-index { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; font-size: 12px; font-weight: 850; color: var(--brand); background: #eff6ff; }
.highlight h3 { font-size: 16px; margin: 2px 0 5px; line-height: 1.4; }
.highlight p { margin: 3px 0; font-size: 13px; color: var(--muted); }
.highlight .why { color: #334155; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 18px; box-shadow: 0 3px 14px rgba(15, 23, 42, .025); min-width: 0; }
.card-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 8px; }
.chips { display: flex; flex-wrap: wrap; gap: 5px; }
.chip { background: #f1f5f9; color: #475569; border-radius: 999px; padding: 3px 9px; font-size: 10px; font-weight: 700; }
.chip.open { background: #ecfdf5; color: #047857; }
.badge { border-radius: 999px; padding: 3px 8px; font-size: 9px; font-weight: 850; letter-spacing: .08em; white-space: nowrap; }
.badge.new { background: #dbeafe; color: #1d4ed8; }
.card h3 { margin: 0 0 2px; font-size: 19px; line-height: 1.35; }
.vendor { margin: 0 0 10px; color: var(--faint); font-size: 11px; }
.summary { margin: 0 0 11px; color: var(--muted); font-size: 13px; }
.benchmarks, .changes { list-style: none; padding: 0; margin: 10px 0; border-top: 1px dashed var(--line); }
.benchmarks li, .changes li { display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; border-bottom: 1px dashed var(--line); font-size: 12px; color: var(--muted); }
.benchmarks strong { color: var(--ink); white-space: nowrap; }
.bullets { padding-left: 18px; margin: 9px 0; color: var(--muted); font-size: 12px; }
.bullets li { margin: 3px 0; }
.refs { margin-top: 10px; }
.ref { display: inline-block; font-size: 10px; color: var(--brand); text-decoration: none; background: #eff6ff; padding: 1px 5px; border-radius: 4px; }
.ref:hover { background: #dbeafe; }
.chart-card { margin: 16px 0 22px; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 10px; box-shadow: 0 3px 14px rgba(15, 23, 42, .025); }
.chart-card img { width: 100%; height: auto; display: block; border-radius: 12px; background: #fff; }
.chart-card figcaption { padding: 11px 8px 4px; font-weight: 800; font-size: 13px; }
.chart-card figcaption span { display: block; color: var(--faint); font-weight: 500; font-size: 10px; margin-top: 3px; line-height: 1.5; }
.chart-insight { margin: 8px 8px 0; padding: 10px 12px; border-left: 3px solid #bfdbfe; background: var(--surface-soft); border-radius: 8px; font-size: 12px; color: var(--muted); }
.chart-insight strong { color: var(--brand); margin-right: 6px; }
.chart-card .caption { color: var(--faint); }
.table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
table { border-collapse: collapse; width: 100%; font-size: 12px; }
th, td { text-align: left; padding: 9px 11px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--muted); font-size: 10px; letter-spacing: .04em; background: var(--surface-soft); white-space: nowrap; }
tr:last-child td { border-bottom: 0; }
.pos { color: var(--pos); }
.neg { color: var(--neg); }
.mixed { color: var(--mixed); }
.sentiment { border-radius: 999px; padding: 2px 8px; font-size: 10px; font-weight: 800; }
.sentiment.pos { background: #ecfdf5; color: #047857; }
.sentiment.neg { background: #fef2f2; color: #b91c1c; }
.sentiment.mixed { background: #fffbeb; color: #b45309; }
.sentiment.neutral { background: #f1f5f9; color: #64748b; }
.date { color: var(--faint); font-size: 10px; white-space: nowrap; }
.platform-details { margin: 16px 0; background: var(--surface); border: 1px solid var(--line); border-radius: 16px; overflow: hidden; }
.platform-details summary { cursor: pointer; padding: 13px 16px; display: flex; justify-content: space-between; gap: 14px; font-size: 14px; font-weight: 800; color: var(--navy); background: var(--surface-soft); }
.platform-details summary small { color: var(--faint); font-weight: 600; font-size: 11px; }
.community-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; padding: 12px; }
.community-card { border: 1px solid var(--line); border-radius: 13px; padding: 13px; background: var(--surface); min-width: 0; }
.community-card h4 { margin: 8px 0 3px; font-size: 13px; line-height: 1.45; }
.community-card h4 a { text-decoration: none; }
.community-card h4 a:hover { color: var(--brand); }
.community-card p { margin: 5px 0; font-size: 11px; color: var(--muted); }
.community-card .vendor { margin: 0; }
.community-card blockquote { margin: 8px 0 0; padding: 8px 10px; border-left: 3px solid #bfdbfe; background: #f8fafc; color: #475569; font-size: 11px; }
.engagement { margin-top: 8px; font-size: 10px; color: var(--faint); }
.callout { margin: 14px 0; border: 1px solid #fde68a; background: #fffbeb; border-radius: 14px; padding: 13px 16px; }
.callout h3 { margin: 0 0 4px; font-size: 14px; color: #92400e; }
.callout .bullets { color: #78350f; margin-bottom: 0; }
.method { margin: 12px 0; border-left: 3px solid #bfdbfe; padding: 4px 14px; color: var(--muted); font-size: 12px; }
.source-id { font-weight: 800; color: var(--brand); font-size: 10px; }
.type-tag { display: inline-block; border-radius: 999px; padding: 2px 7px; font-size: 10px; font-weight: 700; background: #f1f5f9; color: #475569; }
.type-tag.official { background: #eff6ff; color: #1d4ed8; }
.type-tag.independent { background: #ecfdf5; color: #047857; }
.type-tag.community { background: #f5f3ff; color: #6d28d9; }
.archive-list { display: grid; gap: 8px; }
.archive-row { display: grid; grid-template-columns: 110px 1fr auto; gap: 14px; align-items: center; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 12px 15px; text-decoration: none; font-size: 13px; }
.archive-row:hover { border-color: #bfdbfe; }
.archive-row time { color: var(--faint); font-size: 12px; }
.archive-row b { color: var(--brand); font-size: 12px; }
.site-footer { border-top: 1px solid var(--line); margin-top: 30px; padding: 26px 0 36px; color: var(--muted); font-size: 12px; }
.site-footer .wrap { display: flex; gap: 28px; justify-content: space-between; align-items: flex-start; }
.site-footer p { margin: 4px 0 0; color: var(--faint); }
.footer-links { display: flex; gap: 15px; flex-wrap: wrap; }
.footer-links a { text-decoration: none; }
.footer-links a:hover { color: var(--brand); }
.empty { color: var(--faint); font-size: 13px; background: var(--surface); border: 1px dashed var(--line); border-radius: 12px; padding: 16px; }
@media (max-width: 760px) {
  .wrap { width: min(1120px, calc(100% - 22px)); }
  .hero { padding: 28px 22px 22px; border-radius: 20px; }
  .stats { grid-template-columns: repeat(2, 1fr); }
  .section-head { display: block; }
  .section-head p { margin-top: 4px; }
  .highlight { grid-template-columns: 34px 1fr; }
  .highlight-index { width: 30px; height: 30px; border-radius: 9px; }
  .site-footer .wrap { display: block; }
  .archive-row { grid-template-columns: 92px 1fr; }
  .archive-row b { grid-column: 2; }
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #08111f;
    --surface: #101c2e;
    --surface-soft: #0c1728;
    --ink: #e5eef9;
    --muted: #9fb0c7;
    --faint: #70839b;
    --line: #1e3148;
    --brand: #93c5fd;
    --navy: #e5eef9;
    --shadow: 0 20px 50px rgba(0, 0, 0, .24);
  }
  .chip, .type-tag { background: #17263a; color: #cbd5e1; }
  .chip.open { background: #052e23; color: #6ee7b7; }
  .badge.new { background: #172c55; color: #93c5fd; }
  .highlight-index { background: #172c55; color: #bfdbfe; }
  .ref { background: #172c55; color: #93c5fd; }
  .ref:hover { background: #1e3a6a; }
  .callout { background: #1d1606; border-color: #713f12; }
  .callout h3 { color: #fcd34d; }
  .callout .bullets { color: #fde68a; }
  .sentiment.pos { background: #052e1d; color: #86efac; }
  .sentiment.neg { background: #3b0a0a; color: #fca5a5; }
  .sentiment.mixed { background: #2d1b04; color: #fbbf24; }
  .sentiment.neutral { background: #17263a; color: #cbd5e1; }
  .community-card blockquote { background: #0c1728; border-left-color: #1d4ed8; color: #b6c5d8; }
  .archive-row:hover { border-color: #2b4d77; }
}
"""


def build_site(
    data: dict[str, Any],
    *,
    out_path: Path,
    prefix: str,
    is_latest: bool,
    config: dict[str, Any],
    archive: list[dict[str, Any]] | None = None,
) -> Path:
    builder = SiteBuilder(
        data,
        prefix=prefix,
        is_latest=is_latest,
        config=config,
        archive=archive,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(builder.render(), encoding="utf-8")
    return out_path
