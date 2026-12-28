"""Build the Word version of the daily AI model and agent report."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from common import (
    ACCESS_LABELS,
    AGENT_CATEGORY_LABELS,
    REGION_LABELS,
    SENTIMENT_LABELS,
    SOURCE_TYPE_LABELS,
    RadarError,
    fmt_price,
    fmt_score,
    fmt_tokens,
    group_community,
    item_engagement,
    platform_order,
    source_lookup,
    short_text,
)

try:
    from docx import Document
    from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    from PIL import Image
except ImportError as exc:  # pragma: no cover - environment-specific
    raise RadarError(
        "生成 Word 需要 python-docx、Pillow 与 DSH 自带 Python；请先用 "
        "load_workspace_dependencies 获取正确解释器。"
    ) from exc


INK = RGBColor(15, 23, 42)
MUTED = RGBColor(71, 85, 105)
SUBTLE = RGBColor(100, 116, 139)
WHITE = RGBColor(255, 255, 255)
BLUE = RGBColor(37, 99, 235)
NAVY = RGBColor(15, 42, 74)
RED = RGBColor(185, 28, 28)
GREEN = RGBColor(21, 128, 61)
CN_FONT = "微软雅黑"
LATIN_FONT = "Calibri"
PAGE_WIDTH = 6.9


def _set_run_font(
    run,
    *,
    size: float = 10,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor | None = None,
    latin: str = LATIN_FONT,
    east_asia: str = CN_FONT,
) -> None:
    run.font.name = latin
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _style_font(style, *, size: float, bold: bool = False, color: RGBColor | None = None) -> None:
    style.font.name = LATIN_FONT
    style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), CN_FONT)
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color


def _shade(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)


def _table_borders(table, *, none: bool = False, color: str = "D9E2EF") -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    edges = ("top", "left", "bottom", "right", "insideH", "insideV")
    for edge in edges:
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        if none:
            element.set(qn("w:val"), "nil")
        else:
            element.set(qn("w:val"), "single")
            element.set(qn("w:sz"), "4")
            element.set(qn("w:space"), "0")
            element.set(qn("w:color"), color)


def _cell_margins(table, top: int = 70, bottom: int = 70, left: int = 90, right: int = 90) -> None:
    tbl_pr = table._tbl.tblPr
    margins = tbl_pr.first_child_found_in("w:tblCellMar")
    if margins is None:
        margins = OxmlElement("w:tblCellMar")
        tbl_pr.append(margins)
    for edge, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        element = margins.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            margins.append(element)
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")


def _repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def _cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    cant_split.set(qn("w:val"), "true")
    tr_pr.append(cant_split)


def _cell_text(
    cell,
    text: Any,
    *,
    size: float = 8.5,
    bold: bool = False,
    color: RGBColor | None = None,
    align=WD_ALIGN_PARAGRAPH.LEFT,
    italic: bool = False,
) -> None:
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = align
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run(str(text if text is not None else ""))
    _set_run_font(run, size=size, bold=bold, italic=italic, color=color or INK)


def _cell_paragraph(cell, *, first: bool = False):
    paragraph = cell.paragraphs[0] if first else cell.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    return paragraph


def _add_hyperlink(paragraph, url: str, text: str, *, size: float = 8.5, bold: bool = False) -> None:
    part = paragraph.part
    rel_id = part.relate_to(str(url), RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rel_id)
    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "2563EB")
    r_pr.append(color)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    r_pr.append(u)
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), LATIN_FONT)
    fonts.set(qn("w:hAnsi"), LATIN_FONT)
    fonts.set(qn("w:eastAsia"), CN_FONT)
    r_pr.append(fonts)
    size_el = OxmlElement("w:sz")
    size_el.set(qn("w:val"), str(int(size * 2)))
    r_pr.append(size_el)
    if bold:
        b = OxmlElement("w:b")
        b.set(qn("w:val"), "true")
        r_pr.append(b)
    new_run.append(r_pr)
    text_el = OxmlElement("w:t")
    text_el.text = str(text)
    new_run.append(text_el)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def _field(paragraph, instruction: str, fallback: str = "") -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = fallback
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(separate)
    run._r.append(text)
    run._r.append(end)


def _bottom_border(paragraph, color: str = "CBD5E1", size: int = 6) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = p_pr.find(qn("w:pBdr"))
    if borders is None:
        borders = OxmlElement("w:pBdr")
        p_pr.append(borders)
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)


def _set_table_widths(table, widths: list[float]) -> None:
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for row in table.rows:
        for index, width in enumerate(widths):
            if index < len(row.cells):
                row.cells[index].width = Inches(width)
    for index, width in enumerate(widths):
        if index < len(table.columns):
            table.columns[index].width = Inches(width)


def _add_section_heading(doc, text: str, level: int = 1):
    paragraph = doc.add_heading(level=level)
    paragraph.text = ""
    run = paragraph.add_run(text)
    if level == 1:
        _set_run_font(run, size=17, bold=True, color=NAVY)
        paragraph.paragraph_format.space_before = Pt(18)
        paragraph.paragraph_format.space_after = Pt(8)
        _bottom_border(paragraph, "D9E2EF", 8)
    else:
        _set_run_font(run, size=12, bold=True, color=BLUE)
        paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.keep_with_next = True
    return paragraph


def _set_cell_vertical(cell, value=WD_ALIGN_VERTICAL.CENTER) -> None:
    cell.vertical_alignment = value


def _add_footer_fields(section, date_text: str) -> None:
    header = section.header
    paragraph = header.paragraphs[0]
    paragraph.text = ""
    paragraph.paragraph_format.tab_stops.clear_all()
    paragraph.paragraph_format.tab_stops.add_tab_stop(Inches(PAGE_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    run = paragraph.add_run("AI 模型与 Agent 日报")
    _set_run_font(run, size=8.5, bold=True, color=NAVY)
    run = paragraph.add_run("\t")
    _set_run_font(run, size=8.5, color=SUBTLE)
    run = paragraph.add_run(date_text)
    _set_run_font(run, size=8.5, color=SUBTLE)
    _bottom_border(paragraph, "D9E2EF", 4)

    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.text = ""
    paragraph.paragraph_format.tab_stops.clear_all()
    paragraph.paragraph_format.tab_stops.add_tab_stop(Inches(PAGE_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    run = paragraph.add_run("AI Model Radar · 自动生成 · 数据来源见正文")
    _set_run_font(run, size=7.5, color=SUBTLE)
    run = paragraph.add_run("\t第 ")
    _set_run_font(run, size=7.5, color=SUBTLE)
    _field(paragraph, "PAGE", "1")
    run = paragraph.add_run(" 页")
    _set_run_font(run, size=7.5, color=SUBTLE)


def _source_refs(ids: list[str] | None) -> str:
    values = [str(item) for item in ids or [] if item]
    return " ".join(f"[{value}]" for value in values)


def _short_access(value: Any) -> str:
    return ACCESS_LABELS.get(str(value or ""), str(value or "—"))


def _short_region(value: Any) -> str:
    return REGION_LABELS.get(str(value or ""), str(value or "—"))


def _display_time(value: Any) -> str:
    text = str(value or "")
    try:
        parsed = datetime.fromisoformat(text)
        return parsed.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return text or "—"


def _top_community_items(items: list[dict[str, Any]], platforms: list[str], per_platform: int = 2) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    grouped = group_community(items)
    for platform in platforms:
        rows = grouped.get(platform, [])
        rows = sorted(rows, key=lambda item: (-item_engagement(item), str(item.get("published_at", ""))))
        result.extend(rows[:per_platform])
    return result


def _add_cover(doc, data: dict[str, Any], *, date_text: str, generated_at: str) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_widths(table, [PAGE_WIDTH])
    _table_borders(table, none=True)
    _cell_margins(table, top=500, bottom=500, left=360, right=360)
    cell = table.cell(0, 0)
    _shade(cell, "0B1F3A")
    paragraph = _cell_paragraph(cell, first=True)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = paragraph.add_run("AI MODEL RADAR")
    _set_run_font(run, size=11, bold=True, color=RGBColor(147, 197, 253))
    paragraph.paragraph_format.space_after = Pt(22)

    paragraph = _cell_paragraph(cell)
    run = paragraph.add_run("AI 模型与 Agent 日报")
    _set_run_font(run, size=29, bold=True, color=WHITE)
    paragraph.paragraph_format.space_after = Pt(12)

    paragraph = _cell_paragraph(cell)
    run = paragraph.add_run(date_text)
    _set_run_font(run, size=16, bold=True, color=WHITE)
    paragraph.paragraph_format.space_after = Pt(4)

    paragraph = _cell_paragraph(cell)
    run = paragraph.add_run("国内外模型 · Agent · 基准测评 · 社区口碑")
    _set_run_font(run, size=10, color=RGBColor(203, 213, 225))
    if data.get("demo"):
        paragraph.paragraph_format.space_before = Pt(16)
        run = paragraph.add_run("  ·  演示数据")
        _set_run_font(run, size=10, bold=True, color=RGBColor(252, 165, 165))

    # A calm cover section with stats and a one-sentence lead.
    doc.add_paragraph()
    stats = data.get("_stats") or {}
    lead = ""
    if data.get("highlights"):
        lead = str(data["highlights"][0].get("title") or "")
    if lead:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(16)
        paragraph.paragraph_format.space_after = Pt(8)
        run = paragraph.add_run(lead)
        _set_run_font(run, size=17, bold=True, color=NAVY)

    paragraph = doc.add_paragraph()
    run = paragraph.add_run("本期数据")
    _set_run_font(run, size=10, bold=True, color=BLUE)
    paragraph.paragraph_format.space_after = Pt(2)

    stat_table = doc.add_table(rows=2, cols=4)
    stat_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_widths(stat_table, [PAGE_WIDTH / 4] * 4)
    _table_borders(stat_table, color="E2E8F0")
    _cell_margins(stat_table, top=120, bottom=120, left=80, right=80)
    labels = [
        ("新增/更新模型", stats.get("models", 0)),
        ("Agent 动态", stats.get("agent_updates", 0)),
        ("社区样本", stats.get("community_items", 0)),
        ("覆盖平台", stats.get("platforms", 0)),
    ]
    for index, (label, value) in enumerate(labels):
        cell = stat_table.cell(0, index)
        _shade(cell, "F1F5F9")
        _cell_text(cell, str(value), size=21, bold=True, color=NAVY, align=WD_ALIGN_PARAGRAPH.CENTER)
        _set_cell_vertical(cell)
        cell = stat_table.cell(1, index)
        _shade(cell, "F8FAFC")
        _cell_text(cell, label, size=8.5, color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER)
        _set_cell_vertical(cell)

    doc.add_paragraph()
    window = data.get("window") or {}
    window_text = ""
    if window.get("from") or window.get("to"):
        window_text = f"数据窗口：{window.get('from', '—')} → {window.get('to', '—')}  ·  "
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(18)
    run = paragraph.add_run(window_text + f"生成时间：{_display_time(generated_at)}")
    _set_run_font(run, size=8.5, color=SUBTLE)

    paragraph = doc.add_paragraph()
    run = paragraph.add_run(
        "每一条数据都应对应一个可追溯来源。基准分数、价格、上下文与社区评价的口径请在正文和来源表中核对；"
        "未披露的信息不使用推测值补齐。"
    )
    _set_run_font(run, size=9, italic=True, color=SUBTLE)
    paragraph.paragraph_format.space_before = Pt(14)
    doc.add_page_break()


def _add_overview(doc, data: dict[str, Any]) -> None:
    _add_section_heading(doc, "本期概览", 1)
    highlights = [item for item in data.get("highlights") or [] if isinstance(item, dict)]
    if highlights:
        table = doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_widths(table, [PAGE_WIDTH])
        _table_borders(table, none=True)
        _cell_margins(table, top=150, bottom=150, left=180, right=180)
        cell = table.cell(0, 0)
        _shade(cell, "EFF6FF")
        first = True
        for index, highlight in enumerate(highlights, 1):
            paragraph = _cell_paragraph(cell, first=first)
            first = False
            if index > 1:
                paragraph.paragraph_format.space_before = Pt(8)
            run = paragraph.add_run(f"{index}. ")
            _set_run_font(run, size=10, bold=True, color=BLUE)
            run = paragraph.add_run(str(highlight.get("title") or ""))
            _set_run_font(run, size=10, bold=True, color=INK)
            detail = str(highlight.get("detail") or "")
            if detail:
                run = paragraph.add_run(f"  {detail}")
                _set_run_font(run, size=9.5, color=INK)
            why = str(highlight.get("why_it_matters") or "")
            if why:
                run = paragraph.add_run(f"\n为什么重要：{why}")
                _set_run_font(run, size=9, italic=True, color=MUTED)
            refs = _source_refs(highlight.get("source_ids"))
            if refs:
                run = paragraph.add_run(f"  {refs}")
                _set_run_font(run, size=8, color=SUBTLE)
    else:
        paragraph = doc.add_paragraph("本期没有可用的摘要高亮，主要内容见以下章节。")
        paragraph.paragraph_format.space_before = Pt(2)
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(
        "阅读提示：模型与 Agent 的更新以官方公告、产品文档与独立评测为主；社区平台用于观察讨论热度与实际使用口碑，"
        "不能替代基准测试。"
    )
    _set_run_font(run, size=9, italic=True, color=SUBTLE)
    paragraph.paragraph_format.space_before = Pt(6)


def _add_models(doc, data: dict[str, Any]) -> None:
    models = [item for item in data.get("models") or [] if isinstance(item, dict)]
    _add_section_heading(doc, "模型与版本动态", 1)
    if not models:
        doc.add_paragraph("本期没有记录到新的模型发布或版本更新。")
        return
    paragraph = doc.add_paragraph()
    run = paragraph.add_run("下表保留本期收录模型的公开规格；详细变化、基准与来源见下方说明。")
    _set_run_font(run, size=9.5, color=MUTED)

    table = doc.add_table(rows=1, cols=6)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_widths(table, [1.6, 1.2, 0.85, 0.95, 0.8, 1.5])
    _table_borders(table)
    _cell_margins(table)
    headers = ["模型", "厂商 / 地区", "发布日", "开放 / 访问", "上下文", "输入 / 输出 $/M"]
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        _shade(cell, "0F2A4A")
        _cell_text(cell, header, size=8.2, bold=True, color=WHITE)
        _set_cell_vertical(cell)
    _repeat_header(table.rows[0])
    for row_index, model in enumerate(models):
        row = table.add_row()
        _cant_split(row)
        specs = model.get("specs") or {}
        price_text = (
            f"{fmt_price(specs.get('input_price_usd_per_m'))} / "
            f"{fmt_price(specs.get('output_price_usd_per_m'))}"
        )
        values = [
            str(model.get("name") or "—"),
            f"{model.get('vendor', '—')} / {_short_region(model.get('region'))}",
            str(model.get("release_date") or "—")[:10],
            _short_access(model.get("access")),
            fmt_tokens(specs.get("context_tokens")),
            price_text,
        ]
        for index, value in enumerate(values):
            cell = row.cells[index]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            _cell_text(cell, value, size=8.2, bold=(index == 0))
            _set_cell_vertical(cell)

    for model in models:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(9)
        paragraph.paragraph_format.space_after = Pt(1)
        run = paragraph.add_run(str(model.get("name") or "未命名模型"))
        _set_run_font(run, size=11.5, bold=True, color=NAVY)
        if model.get("is_new"):
            run = paragraph.add_run("  NEW")
            _set_run_font(run, size=8.5, bold=True, color=BLUE)
        run = paragraph.add_run(f"  {_source_refs(model.get('source_ids'))}")
        _set_run_font(run, size=8, color=SUBTLE)
        paragraph = doc.add_paragraph()
        run = paragraph.add_run(str(model.get("summary") or ""))
        _set_run_font(run, size=9.5, color=INK)
        paragraph.paragraph_format.space_after = Pt(2)
        changes = [
            f"{change.get('metric')}：{change.get('from')} → {change.get('to')}"
            for change in model.get("changes") or []
            if isinstance(change, dict) and change.get("metric")
        ]
        if changes:
            paragraph = doc.add_paragraph()
            run = paragraph.add_run("版本变化：" + "；".join(changes))
            _set_run_font(run, size=9, color=MUTED)
        benchmarks = [
            benchmark
            for benchmark in model.get("benchmarks") or []
            if isinstance(benchmark, dict) and benchmark.get("score") is not None
        ]
        if benchmarks:
            paragraph = doc.add_paragraph()
            run = paragraph.add_run("基准：")
            _set_run_font(run, size=9, bold=True, color=MUTED)
            for index, benchmark in enumerate(benchmarks):
                if index:
                    run = paragraph.add_run("；")
                    _set_run_font(run, size=9, color=MUTED)
                text = (
                    f"{benchmark.get('name')} "
                    f"{fmt_score(benchmark.get('score'), str(benchmark.get('unit') or ''))}"
                )
                if benchmark.get("setting"):
                    text += f"（{benchmark.get('setting')}）"
                run = paragraph.add_run(text)
                _set_run_font(run, size=9, color=MUTED)


def _add_version_charts(doc, charts: list[dict[str, Any]], charts_dir: Path, figure_state: dict[str, int]) -> None:
    version_charts = [chart for chart in charts if chart.get("kind") == "version"]
    _add_section_heading(doc, "版本对比", 1)
    if not version_charts:
        paragraph = doc.add_paragraph(
            "本期没有记录到可横向比较的版本对。可在下一期数据中补充 version_comparisons 的指标与来源。"
        )
        _set_run_font(paragraph.runs[0], size=9.5, color=MUTED)
        return
    paragraph = doc.add_paragraph()
    run = paragraph.add_run("每个指标单独缩放，颜色表示相较上一版本的改善方向；柱高不可跨指标比较。")
    _set_run_font(run, size=9, color=MUTED)
    paragraph.paragraph_format.keep_with_next = True
    for chart in version_charts:
        path = charts_dir / str(chart["filename"])
        if not path.is_file():
            continue
        insight = str(chart.get("insight") or "").strip()
        if insight:
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(7)
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.keep_with_next = True
            run = paragraph.add_run("观察：")
            _set_run_font(run, size=9.5, bold=True, color=BLUE)
            run = paragraph.add_run(insight)
            _set_run_font(run, size=9.5, color=INK)
            refs = _source_refs(chart.get("source_ids"))
            if refs:
                run = paragraph.add_run(f"  {refs}")
                _set_run_font(run, size=8, color=SUBTLE)
        figure_state["index"] += 1
        pic_paragraph = doc.add_paragraph()
        pic_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = pic_paragraph.add_run()
        run.add_picture(str(path), width=Inches(PAGE_WIDTH - 0.05))
        pic_paragraph.paragraph_format.space_before = Pt(5)
        pic_paragraph.paragraph_format.keep_with_next = True
        caption = doc.add_paragraph()
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = caption.add_run(f"图 {figure_state['index']}  {chart.get('caption', '')}")
        _set_run_font(run, size=8.5, italic=True, color=SUBTLE)
        caption.paragraph_format.space_after = Pt(8)
        caption.paragraph_format.keep_together = True


def _add_agent_updates(doc, data: dict[str, Any]) -> None:
    agents = [item for item in data.get("agent_updates") or [] if isinstance(item, dict)]
    _add_section_heading(doc, "Agent 最新进展", 1)
    if not agents:
        doc.add_paragraph("本期没有记录到新的 Agent 产品更新。")
    else:
        table = doc.add_table(rows=1, cols=5)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_widths(table, [1.15, 0.95, 0.9, 0.8, 3.1])
        _table_borders(table)
        _cell_margins(table)
        headers = ["产品", "厂商", "类型", "更新", "摘要"]
        for index, header in enumerate(headers):
            cell = table.rows[0].cells[index]
            _shade(cell, "0F2A4A")
            _cell_text(cell, header, size=8.2, bold=True, color=WHITE)
            _set_cell_vertical(cell)
        _repeat_header(table.rows[0])
        for row_index, agent in enumerate(agents):
            row = table.add_row()
            _cant_split(row)
            values = [
                str(agent.get("name") or "—"),
                str(agent.get("vendor") or "—"),
                AGENT_CATEGORY_LABELS.get(
                    str(agent.get("category") or ""),
                    str(agent.get("category") or "—"),
                ),
                str(agent.get("released_at") or "—")[:10],
                str(agent.get("summary") or "—"),
            ]
            for index, value in enumerate(values):
                cell = row.cells[index]
                if row_index % 2:
                    _shade(cell, "F8FAFC")
                _cell_text(cell, value, size=8.2, bold=(index == 0))
                _set_cell_vertical(cell)
        for agent in agents:
            highlights = [
                str(value)
                for value in agent.get("highlights") or []
                if str(value).strip()
            ]
            if highlights:
                paragraph = doc.add_paragraph()
                paragraph.paragraph_format.left_indent = Inches(0.16)
                paragraph.paragraph_format.space_before = Pt(6)
                run = paragraph.add_run(f"{agent.get('name')}：")
                _set_run_font(run, size=9.5, bold=True, color=NAVY)
                run = paragraph.add_run("；".join(highlights) + "  " + _source_refs(agent.get("source_ids")))
                _set_run_font(run, size=9.2, color=INK)


def _add_community(doc, data: dict[str, Any], config: dict[str, Any], figure_state: dict[str, int], charts: list[dict[str, Any]], charts_dir: Path) -> None:
    community = data.get("community") or {}
    items = [item for item in community.get("items") or [] if isinstance(item, dict)]
    _add_section_heading(doc, "社区与平台评价", 1)
    summaries = data.get("_platform_summary") or []
    if not items:
        doc.add_paragraph("本期没有采集到社区平台条目。")
        return
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(
        "下表是编辑分类的样本分布。正面/负面并不等于事实判断；样本不足的平台不要外推为整体口碑。"
    )
    _set_run_font(run, size=9, color=MUTED)

    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_widths(table, [1.75, 0.8, 0.8, 0.8, 0.8, 0.8, 1.15])
    _table_borders(table)
    _cell_margins(table)
    headers = ["平台", "样本", "正面", "混合", "中性", "负面", "净情绪"]
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        _shade(cell, "0F2A4A")
        _cell_text(cell, header, size=8.2, bold=True, color=WHITE, align=WD_ALIGN_PARAGRAPH.CENTER)
        _set_cell_vertical(cell)
    _repeat_header(table.rows[0])
    for row_index, summary in enumerate(summaries):
        row = table.add_row()
        _cant_split(row)
        values = [
            summary.get("platform", "—"),
            summary.get("sample_size", 0),
            summary.get("positive", 0),
            summary.get("mixed", 0),
            summary.get("neutral", 0),
            summary.get("negative", 0),
            f"{int(summary.get('net_sentiment') or 0):+d}",
        ]
        for index, value in enumerate(values):
            cell = row.cells[index]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            _cell_text(
                cell,
                value,
                size=8.2,
                bold=(index == 0),
                align=WD_ALIGN_PARAGRAPH.CENTER if index else WD_ALIGN_PARAGRAPH.LEFT,
            )
            _set_cell_vertical(cell)

    sentiment_chart = next((chart for chart in charts if chart.get("kind") == "sentiment"), None)
    if sentiment_chart:
        path = charts_dir / str(sentiment_chart["filename"])
        if path.is_file():
            figure_state["index"] += 1
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.keep_with_next = True
            paragraph.add_run().add_picture(str(path), width=Inches(PAGE_WIDTH - 0.05))
            caption = doc.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = caption.add_run(f"图 {figure_state['index']}  {sentiment_chart.get('caption', '')}")
            _set_run_font(run, size=8.5, italic=True, color=SUBTLE)
            caption.paragraph_format.space_after = Pt(8)
            caption.paragraph_format.keep_together = True

    selected = _top_community_items(items, platform_order(config), per_platform=2)
    if selected:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.keep_with_next = True
        run = paragraph.add_run("重点评价（每平台按互动量取前两条）")
        _set_run_font(run, size=10, bold=True, color=NAVY)
        table = doc.add_table(rows=1, cols=4)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_widths(table, [0.75, 1.75, 0.65, 3.75])
        _table_borders(table)
        _cell_margins(table)
        for index, header in enumerate(["平台", "内容 / 作者 / 日期", "情绪", "摘要"]):
            cell = table.rows[0].cells[index]
            _shade(cell, "0F2A4A")
            _cell_text(cell, header, size=8.2, bold=True, color=WHITE)
            _set_cell_vertical(cell)
        _repeat_header(table.rows[0])
        for row_index, item in enumerate(selected):
            row = table.add_row()
            _cant_split(row)
            cell = row.cells[0]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            _cell_text(cell, item.get("platform", "—"), size=8.2, bold=True)
            cell = row.cells[1]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            paragraph = _cell_paragraph(cell, first=True)
            _add_hyperlink(
                paragraph,
                str(item.get("url") or ""),
                short_text(item.get("title") or "打开内容", 70),
                size=8.2,
                bold=True,
            )
            paragraph = _cell_paragraph(cell)
            meta = f"{item.get('creator', '未知作者')} · {str(item.get('published_at') or '')[:10]}"
            run = paragraph.add_run(meta)
            _set_run_font(run, size=7.5, color=SUBTLE)
            cell = row.cells[2]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            _cell_text(
                cell,
                SENTIMENT_LABELS.get(str(item.get("sentiment")), str(item.get("sentiment") or "—")),
                size=8.2,
                color={
                    "positive": GREEN,
                    "negative": RED,
                    "mixed": RGBColor(180, 83, 9),
                }.get(str(item.get("sentiment")), MUTED),
                align=WD_ALIGN_PARAGRAPH.CENTER,
            )
            cell = row.cells[3]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            _cell_text(cell, short_text(item.get("summary"), 240), size=8.2)
        paragraph = doc.add_paragraph()
        run = paragraph.add_run("完整社区清单、原帖链接与情绪样本见 GitHub Pages / data JSON。")
        _set_run_font(run, size=8.5, italic=True, color=SUBTLE)


def _add_sources(doc, data: dict[str, Any], warnings: list[str]) -> None:
    sources = source_lookup(data)
    _add_section_heading(doc, "来源、口径与局限", 1)
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(
        "来源表覆盖官方公告、独立评测与社区内容。对同一指标，优先采用独立、可复现且注明测试口径的结果；"
        "厂商自报分数单独标明。"
    )
    _set_run_font(run, size=9, color=MUTED)
    if sources:
        table = doc.add_table(rows=1, cols=5)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_widths(table, [0.45, 2.5, 0.85, 0.75, 2.3])
        _table_borders(table)
        _cell_margins(table)
        for index, header in enumerate(["编号", "来源", "类型", "日期", "链接"]):
            cell = table.rows[0].cells[index]
            _shade(cell, "0F2A4A")
            _cell_text(cell, header, size=8.2, bold=True, color=WHITE)
            _set_cell_vertical(cell)
        _repeat_header(table.rows[0])
        for row_index, (sid, source) in enumerate(sources.items()):
            row = table.add_row()
            _cant_split(row)
            values = [
                sid,
                f"{source.get('publisher', '—')} — {source.get('title', '—')}",
                SOURCE_TYPE_LABELS.get(str(source.get("source_type")), str(source.get("source_type") or "—")),
                str(source.get("published_at") or "—")[:10],
            ]
            for index, value in enumerate(values):
                cell = row.cells[index]
                if row_index % 2:
                    _shade(cell, "F8FAFC")
                _cell_text(cell, value, size=7.8, bold=(index == 0))
                _set_cell_vertical(cell)
            cell = row.cells[4]
            if row_index % 2:
                _shade(cell, "F8FAFC")
            paragraph = _cell_paragraph(cell, first=True)
            url = str(source.get("url") or "")
            _add_hyperlink(paragraph, url, short_text(url, 70), size=7.5)

    methodology = data.get("methodology")
    if methodology:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(8)
        run = paragraph.add_run("方法说明")
        _set_run_font(run, size=10, bold=True, color=NAVY)
        if isinstance(methodology, dict):
            for key, value in methodology.items():
                paragraph = doc.add_paragraph()
                run = paragraph.add_run(f"{key}：{value}")
                _set_run_font(run, size=9, color=MUTED)
        elif isinstance(methodology, list):
            for value in methodology:
                paragraph = doc.add_paragraph()
                run = paragraph.add_run(f"• {value}")
                _set_run_font(run, size=9, color=MUTED)
        else:
            paragraph = doc.add_paragraph(str(methodology))
            _set_run_font(paragraph.runs[0], size=9, color=MUTED)

    warnings = list(dict.fromkeys(str(item) for item in warnings if str(item).strip()))
    data_warnings = [str(item) for item in data.get("warnings") or [] if str(item).strip()]
    combined = list(dict.fromkeys(data_warnings + warnings))
    if combined:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(10)
        run = paragraph.add_run("数据局限与覆盖说明")
        _set_run_font(run, size=10, bold=True, color=NAVY)
        for item in combined[:16]:
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Inches(0.16)
            run = paragraph.add_run(f"• {item}")
            _set_run_font(run, size=8.5, color=MUTED)
    else:
        paragraph = doc.add_paragraph()
        run = paragraph.add_run("本期未记录额外质量提示；仍建议结合原始来源判断。")
        _set_run_font(run, size=8.5, color=SUBTLE)


def build_word(
    data: dict[str, Any],
    *,
    out_path: Path,
    charts: list[dict[str, Any]],
    charts_dir: Path,
    config: dict[str, Any],
    warnings: list[str],
    generated_at: str,
) -> Path:
    """Create the DOCX and return its path."""

    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.58)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.66)
    section.right_margin = Inches(0.66)
    section.header_distance = Inches(0.25)
    section.footer_distance = Inches(0.25)
    section.different_first_page_header_footer = True
    for header_footer in (section.first_page_header, section.first_page_footer):
        header_footer.is_linked_to_previous = False
        for header_paragraph in header_footer.paragraphs:
            header_paragraph.text = ""

    styles = doc.styles
    _style_font(styles["Normal"], size=10, color=INK)
    styles["Normal"].paragraph_format.space_after = Pt(4)
    styles["Normal"].paragraph_format.line_spacing = 1.12
    if "Heading 1" in styles:
        _style_font(styles["Heading 1"], size=17, bold=True, color=NAVY)
    if "Heading 2" in styles:
        _style_font(styles["Heading 2"], size=12, bold=True, color=BLUE)
    for style_name in ("List Bullet", "List Number"):
        if style_name in styles:
            _style_font(styles[style_name], size=9.5, color=INK)
    for style_name in ("Header", "Footer"):
        if style_name in styles:
            tab_stops = styles[style_name].paragraph_format.tab_stops
            tab_stops.clear_all()
            tab_stops.add_tab_stop(Inches(PAGE_WIDTH), WD_TAB_ALIGNMENT.RIGHT)

    doc.core_properties.title = f"AI 模型与 Agent 日报 {data.get('date', '')}"
    doc.core_properties.subject = "国内外大模型、Agent、基准与社区评价日报"
    doc.core_properties.author = "AI Model Radar"
    doc.core_properties.keywords = "AI, LLM, agent, benchmark, community"

    date_text = str(data.get("date") or "")
    _add_footer_fields(section, date_text)
    _add_cover(doc, data, date_text=date_text, generated_at=generated_at)
    _add_overview(doc, data)
    _add_models(doc, data)

    figure_state = {"index": 0}
    for chart in charts:
        if chart.get("kind") != "benchmark":
            continue
        path = charts_dir / str(chart["filename"])
        if not path.is_file():
            continue
        figure_state["index"] += 1
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.keep_with_next = True
        paragraph.add_run().add_picture(str(path), width=Inches(PAGE_WIDTH - 0.05))
        caption = doc.add_paragraph()
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = caption.add_run(f"图 {figure_state['index']}  {chart.get('caption', '')}")
        _set_run_font(run, size=8.5, italic=True, color=SUBTLE)
        caption.paragraph_format.space_after = Pt(10)
        caption.paragraph_format.keep_together = True

    price_chart = next((chart for chart in charts if chart.get("kind") == "price_context"), None)
    if price_chart:
        path = charts_dir / str(price_chart["filename"])
        if path.is_file():
            figure_state["index"] += 1
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(6)
            paragraph.paragraph_format.keep_with_next = True
            paragraph.add_run().add_picture(str(path), width=Inches(PAGE_WIDTH - 0.05))
            caption = doc.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = caption.add_run(f"图 {figure_state['index']}  {price_chart.get('caption', '')}")
            _set_run_font(run, size=8.5, italic=True, color=SUBTLE)
            caption.paragraph_format.space_after = Pt(10)
            caption.paragraph_format.keep_together = True

    _add_version_charts(doc, charts, charts_dir, figure_state)
    _add_agent_updates(doc, data)
    matrix_chart = next((chart for chart in charts if chart.get("kind") == "agent_matrix"), None)
    if matrix_chart:
        path = charts_dir / str(matrix_chart["filename"])
        if path.is_file():
            figure_state["index"] += 1
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(6)
            paragraph.paragraph_format.keep_with_next = True
            paragraph.add_run().add_picture(str(path), width=Inches(PAGE_WIDTH - 0.05))
            caption = doc.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = caption.add_run(f"图 {figure_state['index']}  {matrix_chart.get('caption', '')}")
            _set_run_font(run, size=8.5, italic=True, color=SUBTLE)
            caption.paragraph_format.space_after = Pt(10)
            caption.paragraph_format.keep_together = True

    _add_community(doc, data, config, figure_state, charts, charts_dir)
    _add_sources(doc, data, warnings)

    # Keep the repository identity out of the report unless it is useful to the reader.
    github = config.get("github") or {}
    owner = str(github.get("owner") or "").strip()
    repo = str(github.get("repo") or "").strip()
    if owner and repo:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        paragraph.paragraph_format.space_before = Pt(10)
        run = paragraph.add_run("GitHub 仓库：")
        _set_run_font(run, size=8, color=SUBTLE)
        _add_hyperlink(
            paragraph,
            f"https://github.com/{quote(owner)}/{quote(repo)}",
            f"{owner}/{repo}",
            size=8,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    # Reopen to verify the package is readable and the expected content is present.
    check = Document(str(out_path))
    if not check.paragraphs:
        raise RadarError("Word 文件保存后无法读取段落内容")
    if not check.inline_shapes and charts:
        raise RadarError("Word 文件未能嵌入任何图表")
    return out_path
