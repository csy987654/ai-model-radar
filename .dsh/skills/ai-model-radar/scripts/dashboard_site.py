"""Static one-page dashboard site for the latest-model comparison."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any
from urllib.parse import quote

from common import fmt_tokens, source_lookup
from dashboard_charts import VENDOR_COLORS


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _color_hex(vendor: str) -> str:
    return "#{:02x}{:02x}{:02x}".format(*VENDOR_COLORS.get(vendor, (100, 116, 139)))


def _models(data: dict[str, Any]) -> list[dict[str, Any]]:
    lookup = {str(item.get("id")): item for item in data.get("models") or [] if isinstance(item, dict)}
    dashboard = data.get("dashboard") or {}
    order = [str(item) for item in dashboard.get("model_order") or []]
    return [lookup[item] for item in order if item in lookup]


def _cards(data: dict[str, Any]) -> str:
    cards = []
    for index, model in enumerate(_models(data), 1):
        vendor = str(model.get("vendor") or "")
        specs = model.get("specs") or {}
        color = _color_hex(vendor)
        cards.append(
            f'<article class="model-card" style="--brand:{color}">'
            f'<div class="card-head"><span class="rank">{index:02d}</span><span class="vendor">{esc(vendor)}</span></div>'
            f'<h3>{esc(model.get("name"))}</h3>'
            f'<p class="meta">{esc(str(model.get("release_date") or "")[:10])} · {esc(fmt_tokens(specs.get("context_tokens")))} 上下文</p>'
            '<div class="price-label">输入 / 输出</div>'
            f'<div class="price">${float(specs.get("input_price_usd_per_m") or 0):.2f} / ${float(specs.get("output_price_usd_per_m") or 0):.2f}</div>'
            "</article>"
        )
    return '<div class="model-grid">' + "".join(cards) + "</div>"


def _source_links(data: dict[str, Any]) -> str:
    sources = source_lookup(data)
    items = []
    for sid, source in sources.items():
        items.append(
            f'<a href="{esc(source.get("url"))}" target="_blank" rel="noopener">'
            f'{esc(source.get("title"))}</a>'
        )
    return " · ".join(items)


def _page(
    data: dict[str, Any],
    *,
    prefix: str,
    config: dict[str, Any],
    archive: list[dict[str, Any]],
) -> str:
    dashboard = data.get("dashboard") or {}
    date = str(data.get("date") or "")
    title = str(dashboard.get("title") or "最新模型能力对比")
    subtitle = str(dashboard.get("subtitle") or "")
    word_name = f"最新模型能力对比-{date}.docx"
    word_url = f"{prefix}reports/{date}/{quote(word_name)}"
    json_url = f"{prefix}data/{date}.json"
    github = ""
    github_config = config.get("github") or {}
    if github_config.get("owner") and github_config.get("repo"):
        github = (
            f'<a href="https://github.com/{quote(str(github_config["owner"]))}/'
            f'{quote(str(github_config["repo"]))}" target="_blank" rel="noopener">GitHub</a>'
        )
    chart = lambda name: f"{prefix}assets/charts/{date}/{name}"
    takeaways = "".join(
        f'<article class="takeaway"><span>{index:02d}</span>{esc(item)}</article>'
        for index, item in enumerate(dashboard.get("takeaways") or [], 1)
    )
    archive_html = ""
    if archive:
        rows = []
        for entry in archive:
            entry_date = str(entry.get("date") or "")
            rows.append(
                f'<a href="{prefix}{quote(entry_date)}/index.html"><b>{esc(entry_date)}</b>'
                f'<span>{esc(entry.get("title") or "日报")}</span><i>打开 →</i></a>'
            )
        archive_html = (
            '<section class="section" id="archive"><div class="section-head"><span>ARCHIVE</span>'
            '<h2>往期归档</h2></div><div class="archive">' + "".join(rows) + "</div></section>"
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · {esc(date)}</title>
<meta name="description" content="{esc(subtitle)}">
<style>{SITE_CSS}</style>
</head>
<body>
<header class="top"><div class="wrap nav">
<a class="brand" href="{prefix}index.html"><span>◉</span> AI MODEL RADAR</a>
<nav><a href="{prefix}index.html">最新</a><a href="#compare">能力</a><a href="#price">价格</a>{github}</nav>
</div></header>
<main class="wrap">
<section class="hero">
<div class="hero-copy">
<span class="eyebrow">LATEST MODEL INTELLIGENCE</span>
<h1>{esc(title)}</h1>
<p class="hero-sub">{esc(subtitle)}</p>
<p class="hero-meta">截至 {esc(date)} · 5 家厂商 · 6 项指标</p>
<div class="actions"><a class="button primary" href="{esc(word_url)}" download>下载 Word</a><a class="button ghost" href="{esc(json_url)}" target="_blank" rel="noopener">原始 JSON</a></div>
</div>
<div class="hero-date"><b>{esc(date)}</b><span>最新公开版本</span></div>
</section>
{_cards(data)}
<section class="section" id="compare">
<div class="section-head"><div><span>01</span><h2>能力与测试矩阵</h2></div></div>
<figure class="chart"><img src="{chart('dashboard-heatmap.png')}" alt="能力与测试矩阵"></figure>
</section>
<section class="section dual" id="price">
<figure class="chart small"><img src="{chart('dashboard-radar.png')}" alt="能力画像"></figure>
<figure class="chart small"><img src="{chart('dashboard-price.png')}" alt="价格对比"></figure>
</section>
<section class="takeaways">{takeaways}</section>
<section class="section sources"><h2>来源</h2><p>{_source_links(data)}</p><p class="note">LLM Stats 能力指数为第三方聚合，部分测试为厂商自报或不同 harness；价格按公开标准 API 标价，缓存/批处理/优惠未计入。DeepSeek 有空闲时段半价。</p></section>
{archive_html}
</main>
<footer><div class="wrap footer-inner"><span>AI Model Radar</span><span>数据与研究 · {esc(date)}</span></div></footer>
</body>
</html>"""


SITE_CSS = r"""
:root{
  --bg:#f4f7fb;--surface:#fff;--ink:#0f172a;--muted:#5b6b83;--line:#e2e8f0;--navy:#0b1f3a;--blue:#2563eb;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(900px 460px at 80% -10%,rgba(37,99,235,.10),transparent 60%),var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.55}
.wrap{width:min(1180px,calc(100% - 32px));margin:0 auto}
.top{background:rgba(255,255,255,.88);border-bottom:1px solid var(--line);backdrop-filter:blur(14px);position:sticky;top:0;z-index:20}
.nav{min-height:58px;display:flex;align-items:center;justify-content:space-between;gap:18px}
.brand{display:flex;align-items:center;gap:9px;color:var(--navy);text-decoration:none;font-size:12px;font-weight:850;letter-spacing:.14em}
.brand span{color:var(--blue);font-size:22px}
nav{display:flex;gap:20px;font-size:12px;color:var(--muted)}
nav a{text-decoration:none}
nav a:hover{color:var(--blue)}
main{padding:26px 0 48px}
.hero{background:linear-gradient(135deg,#0b1f3a,#123d67 58%,#0b4e61);color:#fff;border-radius:22px;padding:30px 34px;display:flex;justify-content:space-between;align-items:flex-end;gap:20px;box-shadow:0 22px 55px rgba(15,23,42,.12);position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;width:420px;height:420px;border-radius:50%;right:-120px;top:-230px;background:radial-gradient(circle,rgba(96,165,250,.5),transparent 65%)}
.hero-copy{position:relative;z-index:1}
.eyebrow{font-size:10px;letter-spacing:.18em;color:#93c5fd;font-weight:800}
.hero h1{margin:8px 0 2px;font-size:clamp(28px,4vw,45px);line-height:1.15;letter-spacing:-.02em}
.hero-sub{margin:4px 0;color:#dbeafe;font-size:17px;font-weight:650}
.hero-meta{margin:0;color:#93c5fd;font-size:12px}
.actions{display:flex;gap:9px;margin-top:16px;flex-wrap:wrap}
.button{border-radius:999px;padding:8px 15px;font-size:12px;text-decoration:none;font-weight:800;border:1px solid rgba(255,255,255,.28)}
.button.primary{background:#fff;color:#0b1f3a;border-color:#fff}
.button.ghost{color:#fff;background:rgba(255,255,255,.08)}
.hero-date{position:relative;z-index:1;text-align:right;white-space:nowrap}
.hero-date b{display:block;font-size:23px}
.hero-date span{font-size:11px;color:#bfdbfe}
.model-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:11px;margin-top:16px}
.model-card{background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--brand);border-radius:13px;padding:13px 14px}
.card-head{display:flex;justify-content:space-between;align-items:center;color:var(--brand);font-size:9px;font-weight:850;letter-spacing:.08em}
.rank{font-size:11px}
.model-card h3{margin:7px 0 2px;font-size:16px;line-height:1.3}
.meta{margin:0 0 10px;color:#94a3b8;font-size:10px}
.price-label{font-size:9px;color:#94a3b8}
.price{font-size:15px;font-weight:850;white-space:nowrap}
.section{margin-top:26px}
.section-head{display:flex;align-items:baseline;gap:10px;margin-bottom:10px}
.section-head div{display:flex;align-items:baseline;gap:9px}
.section-head span{font-size:10px;font-weight:850;color:var(--blue);letter-spacing:.1em}
.section-head h2{margin:0;font-size:22px}
.chart{margin:0;background:#fff;border:1px solid var(--line);border-radius:16px;padding:5px;overflow:hidden}
.chart img{display:block;width:100%;height:auto;border-radius:12px}
.dual{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.dual .chart{margin:0}
.takeaways{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:18px}
.takeaway{background:#fff;border:1px solid var(--line);border-top:3px solid var(--blue);border-radius:12px;padding:12px 14px;font-size:12px;color:var(--ink)}
.takeaway span{display:block;color:var(--blue);font-size:10px;font-weight:850;margin-bottom:3px}
.sources{margin-top:26px;border-top:1px solid var(--line);padding-top:14px}
.sources h2{font-size:14px;margin:0 0 6px;color:var(--navy)}
.sources p{margin:0;font-size:10px;line-height:1.75;color:var(--muted);word-break:break-word}
.sources a{color:#2563eb}
.note{color:#94a3b8 !important;margin-top:5px !important}
.archive{display:grid;gap:8px}
.archive a{display:grid;grid-template-columns:90px 1fr auto;gap:12px;text-decoration:none;background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 13px;font-size:12px}
.archive b{color:#94a3b8;font-size:11px}
.archive span{color:var(--ink)}
.archive i{color:var(--blue);font-style:normal;font-size:11px;font-weight:800}
footer{border-top:1px solid var(--line);padding:20px 0;color:#94a3b8;font-size:11px}
.footer-inner{display:flex;justify-content:space-between}
@media(max-width:960px){
  .model-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .hero{display:block}
  .hero-date{text-align:left;margin-top:14px}
  .dual,.takeaways{grid-template-columns:1fr}
}
@media(max-width:560px){
  .wrap{width:min(1180px,calc(100% - 20px))}
  .hero{padding:24px 20px;border-radius:18px}
  .model-grid{grid-template-columns:1fr}
  nav{gap:12px}
  .archive a{grid-template-columns:78px 1fr}
  .archive i{display:none}
  .footer-inner{display:block}
}
"""


def build_dashboard_site(
    data: dict[str, Any],
    *,
    out_path: Path,
    prefix: str,
    config: dict[str, Any],
    archive: list[dict[str, Any]] | None = None,
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        _page(data, prefix=prefix, config=config, archive=archive or []),
        encoding="utf-8",
    )
    return out_path
