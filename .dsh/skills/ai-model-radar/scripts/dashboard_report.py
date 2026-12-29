"""Build the concise, visual latest-model comparison Word report."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

try:
    from word_report import (
        _add_hyperlink,
        _bottom_border,
        _cell_margins,
        _cell_paragraph,
        _cell_text,
        _field,
        _set_run_font,
        _set_table_widths,
        _shade,
        _table_borders,
    )
except ImportError as exc:  # pragma: no cover
    raise RuntimeError("Unable to import Word report helpers") from exc

from dashboard_charts import VENDOR_COLORS, VENDOR_TINTS
from common import fmt_tokens, source_lookup

WHITE = RGBColor(255, 255, 255)
NAVY = RGBColor(15, 42, 74)
INK = RGBColor(15, 23, 42)
MUTED = RGBColor(71, 85, 105)
SUBTLE = RGBColor(100, 116, 139)
CONTENT_WIDTH = 10.79


def _cell_top_border(cell, color: tuple[int, int, int], size: int = 18) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    top = borders.find(qn("w:top"))
    if top is None:
        top = OxmlElement("w:top")
        borders.append(top)
    top.set(qn("w:val"), "single")
    top.set(qn("w:sz"), str(size))
    top.set(qn("w:space"), "0")
    top.set(qn("w:color"), "".join(f"{channel:02X}" for channel in color))


def _clear_cell_borders(cell) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "nil")


def _tiny_spacer(doc) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = Pt(1)
    run = paragraph.add_run(" ")
    _set_run_font(run, size=1, color=WHITE)


def _page_footer(section, date_text: str) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.text = ""
    paragraph.paragraph_format.tab_stops.clear_all()
    paragraph.paragraph_format.tab_stops.add_tab_stop(Inches(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    run = paragraph.add_run("AI MODEL RADAR")
    _set_run_font(run, size=7, bold=True, color=RGBColor(96, 165, 250))
    run = paragraph.add_run(f"  最新模型能力对比 · {date_text}")
    _set_run_font(run, size=7, color=SUBTLE)
    run = paragraph.add_run("\t第 ")
    _set_run_font(run, size=7, color=SUBTLE)
    _field(paragraph, "PAGE", "1")
    run = paragraph.add_run(" 页")
    _set_run_font(run, size=7, color=SUBTLE)


def _title_band(doc, data: dict[str, Any]) -> None:
    dashboard = data.get("dashboard") or {}
    title = str(dashboard.get("title") or "最新模型能力对比")
    subtitle = str(dashboard.get("subtitle") or "")
    date_text = str(data.get("date") or "")
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_widths(table, [7.5, 3.29])
    _table_borders(table, none=True)
    _cell_margins(table, top=75, bottom=75, left=180, right=180)
    left, right = table.rows[0].cells
    for cell in (left, right):
        _shade(cell, "0B1F3A")
        _clear_cell_borders(cell)
    paragraph = _cell_paragraph(left, first=True)
    run = paragraph.add_run("AI MODEL RADAR")
    _set_run_font(run, size=6.5, bold=True, color=RGBColor(147, 197, 253))
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph = _cell_paragraph(left)
    run = paragraph.add_run(title)
    _set_run_font(run, size=22, bold=True, color=WHITE)
    paragraph.paragraph_format.space_after = Pt(1)
    paragraph = _cell_paragraph(left)
    run = paragraph.add_run(subtitle)
    _set_run_font(run, size=8.5, color=RGBColor(219, 234, 254))
    paragraph = _cell_paragraph(left)
    run = paragraph.add_run("按各厂商截至 " + date_text + " 最新公开版本选取 · 价格 USD / 百万 tokens")
    _set_run_font(run, size=6.2, color=RGBColor(147, 197, 253))

    paragraph = _cell_paragraph(right, first=True)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run(date_text)
    _set_run_font(run, size=15, bold=True, color=WHITE)
    paragraph = _cell_paragraph(right)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("最新公开版本")
    _set_run_font(run, size=7.2, bold=True, color=RGBColor(191, 219, 254))
    paragraph = _cell_paragraph(right)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("5 家厂商 · 6 项指标")
    _set_run_font(run, size=6.2, color=RGBColor(147, 197, 253))


def _model_cards(doc, data: dict[str, Any]) -> None:
    dashboard = data.get("dashboard") or {}
    lookup = {str(model.get("id")): model for model in data.get("models") or [] if isinstance(model, dict)}
    order = [str(item) for item in dashboard.get("model_order") or [] if str(item) in lookup]
    if not order:
        order = list(lookup)
    cards = [lookup[item] for item in order][:5]
    table = doc.add_table(rows=1, cols=9)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = []
    for index in range(5):
        widths.append(2.02)
        if index < 4:
            widths.append(0.1725)
    _set_table_widths(table, widths)
    _table_borders(table, none=True)
    _cell_margins(table, top=45, bottom=45, left=80, right=80)
    for card_index, model in enumerate(cards):
        cell = table.rows[0].cells[card_index * 2]
        vendor = str(model.get("vendor") or "")
        color = VENDOR_COLORS.get(vendor, (100, 116, 139))
        tint = VENDOR_TINTS.get(vendor, (248, 250, 252))
        _shade(cell, "".join(f"{channel:02X}" for channel in tint))
        _clear_cell_borders(cell)
        _cell_top_border(cell, color, 22)
        paragraph = _cell_paragraph(cell, first=True)
        run = paragraph.add_run(f"{card_index + 1:02d}")
        _set_run_font(run, size=6.5, bold=True, color=RGBColor(*color))
        run = paragraph.add_run(f"  {vendor.upper()}")
        _set_run_font(run, size=6, bold=True, color=RGBColor(*color))
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph = _cell_paragraph(cell)
        run = paragraph.add_run(str(model.get("name") or ""))
        _set_run_font(run, size=11.5, bold=True, color=NAVY)
        paragraph.paragraph_format.space_after = Pt(1)
        paragraph = _cell_paragraph(cell)
        specs = model.get("specs") or {}
        run = paragraph.add_run(
            f"{str(model.get('release_date') or '')[:10]} · {fmt_tokens(specs.get('context_tokens'))} 上下文"
        )
        _set_run_font(run, size=6.3, color=MUTED)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph = _cell_paragraph(cell)
        run = paragraph.add_run("输入/输出  ")
        _set_run_font(run, size=6, color=SUBTLE)
        run = paragraph.add_run(
            f"${float(specs.get('input_price_usd_per_m') or 0):.2f} / "
            f"${float(specs.get('output_price_usd_per_m') or 0):.2f}"
        )
        _set_run_font(run, size=10, bold=True, color=INK)


def _takeaways(doc, data: dict[str, Any]) -> None:
    dashboard = data.get("dashboard") or {}
    items = [str(item) for item in dashboard.get("takeaways") or [] if str(item).strip()][:3]
    if not items:
        return
    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [3.45, 0.22, 3.45, 0.22, 3.45]
    _set_table_widths(table, widths)
    _table_borders(table, none=True)
    _cell_margins(table, top=90, bottom=90, left=120, right=120)
    for index, item in enumerate(items):
        cell = table.rows[0].cells[index * 2]
        _shade(cell, "F8FAFC")
        _cell_top_border(cell, (37, 99, 235), 14)
        paragraph = _cell_paragraph(cell, first=True)
        run = paragraph.add_run(f"{index + 1:02d}  ")
        _set_run_font(run, size=8, bold=True, color=RGBColor(37, 99, 235))
        run = paragraph.add_run(item)
        _set_run_font(run, size=8.1, color=INK)


def _charts_table(doc, chart_paths: list[Path]) -> None:
    if not chart_paths:
        return
    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_widths(table, [5.3, 0.19, 5.3])
    _table_borders(table, none=True)
    _cell_margins(table, top=0, bottom=0, left=0, right=0)
    for index, path in enumerate(chart_paths[:2]):
        cell = table.rows[0].cells[index * 2]
        _clear_cell_borders(cell)
        paragraph = _cell_paragraph(cell, first=True)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.add_run().add_picture(str(path), width=Inches(5.22))


def _sources_line(doc, data: dict[str, Any]) -> None:
    sources = source_lookup(data)
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run("来源：")
    _set_run_font(run, size=6.5, bold=True, color=SUBTLE)
    links = [
        ("S1", "DeepSeek 更新日志"),
        ("S2", "DeepSeek 价格"),
        ("S3", "Anthropic Claude Opus 5.6"),
        ("S4", "OpenAI 发布说明"),
        ("S5", "Kimi K3.2 Flash"),
        ("S6", "Gemini Helium"),
        ("S7", "LLM Stats"),
    ]
    for index, (sid, label) in enumerate(links):
        source = sources.get(sid)
        if not source:
            continue
        if index:
            run = paragraph.add_run(" · ")
            _set_run_font(run, size=6.5, color=SUBTLE)
        _add_hyperlink(paragraph, str(source.get("url") or ""), label, size=6.5)
    run = paragraph.add_run(f"  数据抓取：{data.get('date')}")
    _set_run_font(run, size=6.5, color=SUBTLE)

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(2)
    run = note.add_run(
        "注：LLM Stats 能力指数为第三方聚合，部分测试为厂商自报或不同 harness；"
        "价格按公开标准 API 标价，缓存/批处理/优惠未计入。DeepSeek 有空闲时段半价。"
    )
    _set_run_font(run, size=6.2, color=SUBTLE)


def build_dashboard_word(
    data: dict[str, Any],
    *,
    out_path: Path,
    charts: list[dict[str, Any]],
    charts_dir: Path,
    config: dict[str, Any],
    warnings: list[str],
) -> Path:
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Inches(11.69)
    section.page_height = Inches(8.27)
    section.top_margin = Inches(0.34)
    section.bottom_margin = Inches(0.34)
    section.left_margin = Inches(0.45)
    section.right_margin = Inches(0.45)
    section.header_distance = Inches(0.15)
    section.footer_distance = Inches(0.14)

    styles = doc.styles
    styles["Normal"].font.name = "Calibri"
    styles["Normal"].font.size = Pt(9)
    styles["Normal"]._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")
    styles["Normal"].paragraph_format.space_after = Pt(0)

    doc.core_properties.title = f"最新模型能力对比 {data.get('date', '')}"
    doc.core_properties.author = "AI Model Radar"
    doc.core_properties.subject = "DeepSeek / Claude / OpenAI / Kimi / Gemini 最新版本能力与价格对比"

    _page_footer(section, str(data.get("date") or ""))
    _title_band(doc, data)
    _tiny_spacer(doc)
    _model_cards(doc, data)
    _tiny_spacer(doc)

    heatmap = next((chart for chart in charts if chart.get("kind") == "dashboard_heatmap"), None)
    if heatmap:
        path = charts_dir / str(heatmap["filename"])
        if path.is_file():
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.add_run().add_picture(str(path), width=Inches(10.72))

    doc.add_page_break()

    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(0)
    heading.paragraph_format.space_after = Pt(6)
    run = heading.add_run("能力画像与价格")
    _set_run_font(run, size=15, bold=True, color=NAVY)
    _bottom_border(heading, "D9E2EF", 6)

    chart_paths = []
    for kind in ("dashboard_radar", "dashboard_price"):
        chart = next((item for item in charts if item.get("kind") == kind), None)
        if chart:
            path = charts_dir / str(chart["filename"])
            if path.is_file():
                chart_paths.append(path)
    _charts_table(doc, chart_paths)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = Pt(5)
    _takeaways(doc, data)
    _sources_line(doc, data)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    check = Document(str(out_path))
    if not check.paragraphs or not check.inline_shapes:
        raise RuntimeError("Dashboard Word report failed validation")
    return out_path
