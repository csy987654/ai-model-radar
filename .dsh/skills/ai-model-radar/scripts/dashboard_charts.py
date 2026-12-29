"""Visual dashboard charts for the latest-model comparison report."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from charts import WHITE, font, wrap_text
from common import (
    AGENT_CATEGORY_LABELS,
    fmt_price,
    fmt_tokens,
    safe_slug,
)

VENDOR_COLORS = {
    "Anthropic": (217, 119, 87),
    "OpenAI": (16, 163, 127),
    "Google": (245, 158, 11),
    "Moonshot AI": (124, 58, 237),
    "DeepSeek": (77, 107, 254),
}
VENDOR_TINTS = {
    "Anthropic": (252, 239, 233),
    "OpenAI": (232, 248, 243),
    "Google": (255, 246, 227),
    "Moonshot AI": (243, 238, 255),
    "DeepSeek": (238, 242, 255),
}
VENDOR_SHORT = {
    "Anthropic": "Claude",
    "OpenAI": "GPT",
    "Google": "Gemini",
    "Moonshot AI": "Kimi",
    "DeepSeek": "DeepSeek",
}
NAVY = (15, 42, 74)
INK = (15, 23, 42)
MUTED = (71, 85, 105)
SUBTLE = (100, 116, 139)
GRID = (226, 232, 240)
SURFACE = (248, 250, 252)


def _mix(low: tuple[int, int, int], high: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return tuple(round(low[i] + (high[i] - low[i]) * t) for i in range(3))


def _luminance(color: tuple[int, int, int]) -> float:
    return (0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]) / 255


def _format_price_pair(model: dict[str, Any]) -> tuple[str, str]:
    specs = model.get("specs") or {}
    return (
        f"{float(specs.get('input_price_usd_per_m') or 0):.2f}",
        f"{float(specs.get('output_price_usd_per_m') or 0):.2f}",
    )


def _money(value: Any) -> str:
    return f"${float(value):.2f}"


class DashCanvas:
    """A smaller, adaptive version of the main chart canvas."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        *,
        width: int,
        height: int,
        report_date: str,
        footer_note: str,
    ) -> None:
        self.width = width
        self.height = height
        self.compact = width < 1600
        self.margin = 38 if self.compact else 70
        self.image = Image.new("RGB", (width, height), WHITE)
        self.draw = ImageDraw.Draw(self.image)
        self.report_date = report_date
        self.footer_note = footer_note
        self.header_bottom = 0
        self._draw_header(title, subtitle)

    def _draw_header(self, title: str, subtitle: str) -> None:
        draw = self.draw
        margin = self.margin
        brand_size = 15 if self.compact else 20
        title_size = 38 if self.compact else 52
        subtitle_size = 21 if self.compact else 26
        draw.rectangle((0, 0, self.width, 8), fill=NAVY)
        draw.text((margin, 24 if self.compact else 38), "AI MODEL RADAR", font=font(brand_size, "bold"), fill=(37, 99, 235), anchor="la")
        title_y = 50 if self.compact else 80
        subtitle_y = 98 if self.compact else 145
        draw.text((margin, title_y), title, font=font(title_size, "bold"), fill=INK, anchor="la")
        y = subtitle_y
        if subtitle:
            lines = wrap_text(draw, subtitle, font(subtitle_size), self.width - margin * 2)
            for line in lines:
                draw.text((margin, y), line, font=font(subtitle_size), fill=MUTED, anchor="la")
                y += subtitle_size + 6
        line_y = max(y + 6, 146 if self.compact else 216)
        self.header_bottom = line_y
        draw.line((margin, line_y, self.width - margin, line_y), fill=GRID, width=2)

    def finish(self, filename: Path) -> None:
        draw = self.draw
        footer_y = self.height - (48 if self.compact else 64)
        draw.line((self.margin, footer_y - 10, self.width - self.margin, footer_y - 10), fill=GRID, width=2)
        draw.text(
            (self.margin, footer_y),
            self.footer_note,
            font=font(14 if self.compact else 19),
            fill=SUBTLE,
            anchor="la",
        )
        if self.report_date:
            draw.text(
                (self.width - self.margin, footer_y),
                self.report_date,
                font=font(14 if self.compact else 19),
                fill=SUBTLE,
                anchor="ra",
            )
        filename.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(filename, format="PNG", optimize=True)


def _model_lookup(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(model.get("id")): model
        for model in data.get("models") or []
        if isinstance(model, dict) and model.get("id")
    }


def _ordered_models(data: dict[str, Any]) -> list[dict[str, Any]]:
    lookup = _model_lookup(data)
    dashboard = data.get("dashboard") or {}
    order = dashboard.get("model_order") or []
    ordered = [lookup[str(item)] for item in order if str(item) in lookup]
    if not ordered:
        ordered = list(lookup.values())
    return ordered


def _draw_model_label(
    draw: ImageDraw.ImageDraw,
    *,
    x_rank: int,
    x_dot: int,
    x_name: int,
    center_y: int,
    rank: int,
    model: dict[str, Any],
    name_width: int,
    name_size: int,
) -> None:
    vendor = str(model.get("vendor") or "")
    color = VENDOR_COLORS.get(vendor, (100, 116, 139))
    draw.text((x_rank, center_y - 3), str(rank), font=font(20, "bold"), fill=SUBTLE, anchor="ma")
    lines = wrap_text(draw, str(model.get("name") or ""), font(name_size, "bold"), name_width)[:2]
    line_height = name_size + 2
    block_height = len(lines) * line_height + 4 + 18
    y = center_y - block_height / 2
    first_line_center = y + line_height / 2
    radius = 8
    draw.ellipse(
        (x_dot - radius, first_line_center - radius, x_dot + radius, first_line_center + radius),
        fill=color,
    )
    for line in lines:
        draw.text((x_name, y), line, font=font(name_size, "bold"), fill=INK, anchor="la")
        y += line_height
    draw.text(
        (x_name, y + 4),
        vendor,
        font=font(15 if name_size <= 24 else 16),
        fill=SUBTLE,
        anchor="la",
    )


def make_heatmap_chart(data: dict[str, Any], out_path: Path, *, report_date: str) -> dict[str, Any]:
    dashboard = data.get("dashboard") or {}
    metrics = [item for item in dashboard.get("metrics") or [] if isinstance(item, dict)]
    models = _ordered_models(data)
    width, height = 2000, 900
    canvas = DashCanvas(
        "能力与测试矩阵",
        "数值越高越好 · 每列颜色按 5 个模型的相对表现独立缩放",
        width=width,
        height=height,
        report_date=report_date,
        footer_note="数据：LLM Stats、Terminal-Bench 与厂商公开资料 · 部分测试为厂商自报或不同 harness",
    )
    draw = canvas.draw
    if not metrics or not models:
        canvas.finish(out_path)
        return {
            "filename": out_path.name,
            "kind": "dashboard_heatmap",
            "title": "能力与测试矩阵",
            "caption": "模型能力与测试矩阵。",
        }

    left, right = 408, width - 66
    col_width = (right - left) / len(metrics)
    group_top = canvas.header_bottom + 18
    metric_header_y = group_top + 46
    row_top = metric_header_y + 74
    row_bottom = height - 118
    row_height = (row_bottom - row_top) / len(models)

    groups: list[tuple[str, int, int]] = []
    start = 0
    current = None
    for index, metric in enumerate(metrics):
        group = str(metric.get("group") or "指标")
        if current is None:
            current = group
            start = index
        elif group != current:
            groups.append((current, start, index - 1))
            current = group
            start = index
    if current is not None:
        groups.append((current, start, len(metrics) - 1))

    group_styles = {
        "LLM Stats 能力指数": ((239, 246, 255), (37, 99, 235)),
        "公开测试": ((255, 247, 237), (194, 65, 12)),
    }
    for group, first, last in groups:
        fill, text_color = group_styles.get(group, (SURFACE, MUTED))
        x0 = int(left + col_width * first + 5)
        x1 = int(left + col_width * (last + 1) - 5)
        draw.rounded_rectangle((x0, int(group_top), x1, int(group_top + 32)), radius=10, fill=fill)
        draw.text(
            ((x0 + x1) / 2, group_top + 3),
            group,
            font=font(20, "bold"),
            fill=text_color,
            anchor="ma",
        )

    for index, metric in enumerate(metrics):
        x0 = left + col_width * index
        label = str(metric.get("label") or metric.get("id") or "")
        lines = wrap_text(draw, label, font(22, "bold"), int(col_width - 20))[:2]
        y = metric_header_y + 6
        for line in lines:
            draw.text((x0 + col_width / 2, y), line, font=font(22, "bold"), fill=MUTED, anchor="ma")
            y += 27

    # Column scales are independent so each metric is readable within the group.
    scales: dict[str, tuple[float, float]] = {}
    for metric in metrics:
        values = list((metric.get("values") or {}).values())
        numeric = [float(value) for value in values if isinstance(value, (int, float))]
        if numeric:
            scales[str(metric.get("id"))] = (min(numeric), max(numeric))

    top_cells: set[tuple[int, int]] = set()
    for col, metric in enumerate(metrics):
        values = metric.get("values") or {}
        numeric = [float(value) for value in values.values() if isinstance(value, (int, float))]
        if numeric:
            top = max(numeric)
            for row, model in enumerate(models):
                value = values.get(str(model.get("id")))
                if value is not None and abs(float(value) - top) < 1e-9:
                    top_cells.add((row, col))
                    break

    for row, model in enumerate(models):
        center_y = row_top + row_height * (row + 0.5)
        _draw_model_label(
            draw,
            x_rank=88,
            x_dot=141,
            x_name=162,
            center_y=int(center_y),
            rank=row + 1,
            model=model,
            name_width=228,
            name_size=24,
        )
        for col, metric in enumerate(metrics):
            metric_id = str(metric.get("id"))
            value = (metric.get("values") or {}).get(str(model.get("id")))
            if value is None:
                continue
            low, high = scales.get(metric_id, (0.0, 1.0))
            t = (float(value) - low) / (high - low) if high > low else 1.0
            fill = _mix((226, 242, 255), (12, 74, 110), t)
            x0 = int(left + col_width * col + 7)
            x1 = int(left + col_width * (col + 1) - 7)
            y0 = int(center_y - 37)
            y1 = int(center_y + 37)
            draw.rounded_rectangle((x0, y0, x1, y1), radius=15, fill=fill)
            text_color = WHITE if _luminance(fill) < 0.56 else INK
            draw.text(
                ((x0 + x1) / 2, center_y - 1),
                f"{float(value):.1f}",
                font=font(31, "bold"),
                fill=text_color,
                anchor="mm",
            )
            if (row, col) in top_cells:
                draw.rounded_rectangle(
                    (x0 + 2, y0 + 2, x1 - 2, y1 - 2),
                    radius=13,
                    outline=WHITE,
                    width=4,
                )

    # Group separation and a small relative-scale legend.
    boundary = int(left + col_width * len([m for m in metrics if str(m.get("group")) == "LLM Stats 能力指数"]))
    if 0 < boundary < width:
        draw.line((boundary, row_top - 6, boundary, row_bottom + 8), fill=(226, 232, 240), width=3)

    legend_y = height - 105
    draw.text((66, legend_y), "色深 = 列内相对表现", font=font(19, "bold"), fill=MUTED, anchor="la")
    bar_x0, bar_x1 = width - 300, width - 100
    for step in range(100):
        color = _mix((226, 242, 255), (12, 74, 110), step / 99)
        draw.line(
            (bar_x0 + (bar_x1 - bar_x0) * step / 99, legend_y + 8, bar_x0 + (bar_x1 - bar_x0) * (step + 1) / 99, legend_y + 8),
            fill=color,
            width=16,
        )
    draw.text((bar_x0 - 12, legend_y - 1), "低", font=font(17), fill=SUBTLE, anchor="ra")
    draw.text((bar_x1 + 12, legend_y - 1), "高", font=font(17), fill=SUBTLE, anchor="la")

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "dashboard_heatmap",
        "title": "能力与测试矩阵",
        "caption": "模型在六项能力/测试指标上的对比；每列颜色独立缩放。",
    }


def make_radar_chart(data: dict[str, Any], out_path: Path, *, report_date: str) -> dict[str, Any]:
    dashboard = data.get("dashboard") or {}
    metrics = [item for item in dashboard.get("metrics") or [] if isinstance(item, dict)]
    models = _ordered_models(data)
    width, height = 1100, 1080
    canvas = DashCanvas(
        "能力画像",
        "六项指标按 0–100 显示 · 越高越好",
        width=width,
        height=height,
        report_date=report_date,
        footer_note="LLM Stats 能力指数 + Terminal-Bench 公开测试",
    )
    if len(metrics) < 3 or not models:
        canvas.finish(out_path)
        return {"filename": out_path.name, "kind": "dashboard_radar", "title": "能力画像", "caption": ""}

    draw = canvas.draw
    center = (width / 2, 555)
    radius = 295
    max_value = 100.0
    ax_count = len(metrics)
    angles = [-math.pi / 2 + 2 * math.pi * i / ax_count for i in range(ax_count)]

    for ring in (20, 40, 60, 80, 100):
        points = []
        for angle in angles:
            points.append((center[0] + radius * ring / max_value * math.cos(angle), center[1] + radius * ring / max_value * math.sin(angle)))
        draw.polygon(points, outline=(226, 232, 240), width=2)
        draw.text(
            (center[0], center[1] - radius * ring / max_value),
            str(ring),
            font=font(14),
            fill=(148, 163, 184),
            anchor="ma",
        )
    for angle in angles:
        draw.line(
            (center[0], center[1], center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle)),
            fill=(226, 232, 240),
            width=2,
        )

    overlay = Image.new("RGBA", canvas.image.size, (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    for model in models:
        vendor = str(model.get("vendor") or "")
        color = VENDOR_COLORS.get(vendor, (100, 116, 139))
        values = []
        for metric in metrics:
            value = (metric.get("values") or {}).get(str(model.get("id")))
            values.append(float(value) if isinstance(value, (int, float)) else 0.0)
        points = [
            (
                center[0] + radius * (value / max_value) * math.cos(angle),
                center[1] + radius * (value / max_value) * math.sin(angle),
            )
            for value, angle in zip(values, angles)
        ]
        overlay_draw.polygon(points, fill=(*color, 34))
    canvas.image = Image.alpha_composite(canvas.image.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas.image)
    canvas.draw = draw

    for model in models:
        vendor = str(model.get("vendor") or "")
        color = VENDOR_COLORS.get(vendor, (100, 116, 139))
        values = []
        for metric in metrics:
            value = (metric.get("values") or {}).get(str(model.get("id")))
            values.append(float(value) if isinstance(value, (int, float)) else 0.0)
        points = [
            (
                center[0] + radius * (value / max_value) * math.cos(angle),
                center[1] + radius * (value / max_value) * math.sin(angle),
            )
            for value, angle in zip(values, angles)
        ]
        for i in range(len(points)):
            draw.line((points[i], points[(i + 1) % len(points)]), fill=color, width=4)
        for x, y in points:
            draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=WHITE, outline=color, width=3)

    for angle, metric in zip(angles, metrics):
        label = str(metric.get("label") or metric.get("id"))
        lx = center[0] + (radius + 48) * math.cos(angle)
        ly = center[1] + (radius + 48) * math.sin(angle)
        if math.cos(angle) > 0.35:
            anchor = "lm"
        elif math.cos(angle) < -0.35:
            anchor = "rm"
        else:
            anchor = "mm"
        if math.sin(angle) < -0.65:
            anchor = "ma"
        elif math.sin(angle) > 0.65:
            anchor = "ma"
        draw.text((lx, ly), label, font=font(22, "bold"), fill=INK, anchor=anchor)

    legend_y = height - 108
    legend_items = [(str(model.get("vendor") or ""), str(model.get("name") or "")) for model in models]
    start_x = 80
    for vendor, _name in legend_items:
        color = VENDOR_COLORS.get(vendor, (100, 116, 139))
        draw.rounded_rectangle((start_x, legend_y + 2, start_x + 16, legend_y + 18), radius=4, fill=color)
        draw.text(
            (start_x + 24, legend_y - 3),
            VENDOR_SHORT.get(vendor, vendor),
            font=font(19, "bold"),
            fill=MUTED,
            anchor="la",
        )
        start_x += 190

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "dashboard_radar",
        "title": "能力画像",
        "caption": "模型六项能力/测试的雷达画像。",
    }


def make_price_chart(data: dict[str, Any], out_path: Path, *, report_date: str) -> dict[str, Any]:
    models = _ordered_models(data)
    models = sorted(
        models,
        key=lambda model: float((model.get("specs") or {}).get("output_price_usd_per_m") or 0),
    )
    width, height = 1100, 1080
    canvas = DashCanvas(
        "价格对比",
        "USD / 百万 tokens · 对数刻度 · 空心=输入，实心=输出",
        width=width,
        height=height,
        report_date=report_date,
        footer_note="公开 API 标价；缓存/批处理/阶梯价未计入",
    )
    if not models:
        canvas.finish(out_path)
        return {"filename": out_path.name, "kind": "dashboard_price", "title": "价格对比", "caption": ""}

    draw = canvas.draw
    left, right = 230, 760
    top, bottom = 210, 945
    min_price, max_price = 0.1, 100.0
    log_min, log_max = math.log10(min_price), math.log10(max_price)

    def x_pos(value: float) -> float:
        return left + (math.log10(value) - log_min) / (log_max - log_min) * (right - left)

    for tick in (0.1, 1, 10, 100):
        x = x_pos(tick)
        draw.line((x, top, x, bottom), fill=(226, 232, 240), width=2)
        draw.text((x, bottom + 16), f"${tick:g}", font=font(20), fill=SUBTLE, anchor="ma")

    draw.text((right + 50, top - 36), "输入 / 输出", font=font(18, "bold"), fill=MUTED, anchor="la")
    row_height = (bottom - top) / len(models)
    for row, model in enumerate(models):
        center_y = top + row_height * (row + 0.5)
        vendor = str(model.get("vendor") or "")
        color = VENDOR_COLORS.get(vendor, (100, 116, 139))
        _draw_model_label(
            draw,
            x_rank=56,
            x_dot=96,
            x_name=112,
            center_y=int(center_y),
            rank=row + 1,
            model=model,
            name_width=145,
            name_size=20,
        )
        specs = model.get("specs") or {}
        input_price = float(specs.get("input_price_usd_per_m") or 0)
        output_price = float(specs.get("output_price_usd_per_m") or 0)
        if input_price <= 0 or output_price <= 0:
            continue
        x1, x2 = x_pos(input_price), x_pos(output_price)
        draw.line((x1, center_y, x2, center_y), fill=color, width=4)
        draw.ellipse((x1 - 8, center_y - 8, x1 + 8, center_y + 8), fill=WHITE, outline=color, width=4)
        draw.ellipse((x2 - 10, center_y - 10, x2 + 10, center_y + 10), fill=color)
        draw.text(
            (right + 50, center_y),
            f"${input_price:.2f} / ${output_price:.2f}",
            font=font(21, "bold"),
            fill=INK,
            anchor="lm",
        )

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "dashboard_price",
        "title": "价格对比",
        "caption": "各模型输入与输出价格；对数刻度。",
    }


def make_dashboard_charts(
    data: dict[str, Any],
    config: dict[str, Any],
    out_dir: Path,
    *,
    report_date: str,
) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    charts = [
        make_heatmap_chart(data, out_dir / "dashboard-heatmap.png", report_date=report_date),
        make_radar_chart(data, out_dir / "dashboard-radar.png", report_date=report_date),
        make_price_chart(data, out_dir / "dashboard-price.png", report_date=report_date),
    ]
    return charts
