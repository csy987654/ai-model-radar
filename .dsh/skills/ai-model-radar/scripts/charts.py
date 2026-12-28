"""Render comparison charts with Pillow (no matplotlib dependency)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from common import (
    ACCESS_LABELS,
    REGION_LABELS,
    SENTIMENT_LABELS,
    SOURCE_TYPE_LABELS,
    RadarError,
    fmt_price,
    fmt_score,
    safe_slug,
    source_lookup,
)

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover - environment-specific
    raise RadarError(
        "生成图表需要 Pillow。请使用 DSH 自带的 Python（其中已包含 Pillow），"
        "或安装 pillow 后重试。"
    ) from exc

W = 1800
WHITE = (255, 255, 255)
INK = (15, 23, 42)
MUTED = (71, 85, 105)
SUBTLE = (148, 163, 184)
LINE = (226, 232, 240)
GRID = (226, 232, 240)
NAVY = (15, 42, 74)
BLUE = (37, 99, 235)
BLUE_DARK = (29, 78, 216)
TEAL = (13, 148, 136)
RED = (220, 38, 38)
ORANGE = (217, 119, 6)
GREEN = (22, 163, 74)
PURPLE = (124, 58, 237)
SLATE = (100, 116, 139)
SURFACE = (248, 250, 252)

REGION_COLORS = {
    "cn": RED,
    "international": BLUE,
    "other": SLATE,
}
SENTIMENT_COLORS = {
    "positive": GREEN,
    "mixed": (245, 158, 11),
    "neutral": SLATE,
    "negative": RED,
}
MATRIX_COLORS = {
    0: ((241, 245, 249), SUBTLE, "—"),
    1: ((191, 219, 254), (30, 64, 175), "1"),
    2: ((37, 99, 235), WHITE, "2"),
}

FONT_CANDIDATES = {
    "regular": [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    ],
    "bold": [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/PingFang.ttc",
    ],
}

_FONT_CACHE: dict[tuple[int, str], ImageFont.FreeTypeFont] = {}
_FONT_PATHS: dict[str, str | None] = {}


def _font_path(weight: str) -> str | None:
    if weight in _FONT_PATHS:
        return _FONT_PATHS[weight]
    for candidate in FONT_CANDIDATES[weight]:
        if Path(candidate).is_file():
            _FONT_PATHS[weight] = candidate
            return candidate
    _FONT_PATHS[weight] = None
    return None


def font(size: int, weight: str = "regular") -> ImageFont.FreeTypeFont:
    key = (size, weight)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    path = _font_path(weight)
    if path:
        loaded = ImageFont.truetype(path, size)
    else:
        try:
            loaded = ImageFont.load_default(size=size)
        except TypeError:  # older Pillow
            loaded = ImageFont.load_default()
    _FONT_CACHE[key] = loaded
    return loaded


def _text_width(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> int:
    return int(draw.textlength(text, font=fnt))


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    fnt: ImageFont.FreeTypeFont,
    max_width: int,
) -> list[str]:
    text = " ".join(str(text or "").split())
    if not text:
        return [""]
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9._+\-/]*|\s+|.", text)
    lines: list[str] = []
    current = ""
    for token in tokens:
        if not current and token.isspace():
            continue
        candidate = current + token
        if _text_width(draw, candidate, fnt) <= max_width or not current:
            current = candidate
        else:
            lines.append(current.rstrip())
            current = token.lstrip()
    if current.strip():
        lines.append(current.rstrip())
    # Break a single overlong token rather than letting it leave the card.
    fixed: list[str] = []
    for line in lines:
        if _text_width(draw, line, fnt) <= max_width:
            fixed.append(line)
            continue
        piece = ""
        for char in line:
            if _text_width(draw, piece + char, fnt) > max_width and piece:
                fixed.append(piece)
                piece = char
            else:
                piece += char
        if piece:
            fixed.append(piece)
    return fixed or [""]


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    max_width: int,
    *,
    align: str = "left",
    spacing: int = 8,
) -> int:
    lines = wrap_text(draw, text, fnt, max_width)
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill, anchor="la")
        y += fnt.size + spacing
    return y


def _right_wrapped(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    max_width: int,
    *,
    spacing: int = 6,
) -> None:
    lines = wrap_text(draw, text, fnt, max_width)
    x, y = xy
    # Vertically center the whole label block around y.
    total = len(lines) * fnt.size + (len(lines) - 1) * spacing
    y -= total / 2
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill, anchor="ra")
        y += fnt.size + spacing


def _nice_max(value: float, ticks: int = 5) -> float:
    if value <= 0:
        return 1.0
    raw = value / ticks
    exponent = math.floor(math.log10(raw))
    magnitude = 10 ** exponent
    for factor in (1, 2, 2.5, 5, 10):
        if raw <= factor * magnitude:
            return factor * magnitude * ticks
    return 10 ** (exponent + 1) * ticks


def _tick_values(max_value: float, count: int = 5) -> list[float]:
    if max_value <= 0:
        return [0.0]
    return [max_value * index / count for index in range(count + 1)]


def _unit_label(unit: str) -> str:
    labels = {
        "%": "百分比",
        "percent": "百分比",
        "tokens": "tokens",
        "USD/M": "USD / 百万 tokens",
        "usd_per_m": "USD / 百万 tokens",
        "score": "分数",
    }
    return labels.get(unit, unit or "")


class Canvas:
    def __init__(
        self,
        title: str,
        subtitle: str = "",
        *,
        height: int = 1000,
        report_date: str = "",
        footer_note: str = "",
    ) -> None:
        self.width = W
        self.height = height
        self.image = Image.new("RGB", (self.width, self.height), WHITE)
        self.draw = ImageDraw.Draw(self.image)
        self.report_date = report_date
        self.footer_note = footer_note
        self._draw_header(title, subtitle)

    def _draw_header(self, title: str, subtitle: str) -> None:
        draw = self.draw
        draw.rectangle((0, 0, self.width, 10), fill=NAVY)
        draw.text((72, 38), "AI MODEL RADAR", font=font(22, "bold"), fill=BLUE, anchor="la")
        draw.text((72, 82), title, font=font(54, "bold"), fill=INK, anchor="la")
        y = 152
        if subtitle:
            y = _draw_wrapped(
                draw,
                (72, y),
                subtitle,
                font(26),
                MUTED,
                self.width - 144,
                spacing=4,
            )
        y = max(y + 12, 216)
        self.header_bottom = y
        draw.line((72, y, self.width - 72, y), fill=GRID, width=2)

    def finish(self, filename: Path) -> None:
        draw = self.draw
        footer_y = self.height - 64
        draw.line((72, footer_y - 10, self.width - 72, footer_y - 10), fill=GRID, width=2)
        draw.text(
            (72, footer_y),
            self.footer_note or "AI Model Radar · 自动生成 · 数据来源见报告",
            font=font(20),
            fill=SUBTLE,
            anchor="la",
        )
        if self.report_date:
            draw.text(
                (self.width - 72, footer_y),
                self.report_date,
                font=font(20),
                fill=SUBTLE,
                anchor="ra",
            )
        filename.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(filename, format="PNG", optimize=True)


def _source_type_hint(rows: Iterable[dict[str, Any]]) -> str:
    types: list[str] = []
    for row in rows:
        value = row.get("source_type")
        if value:
            label = SOURCE_TYPE_LABELS.get(str(value), str(value))
            if label not in types:
                types.append(label)
    return "、".join(types) if types else "来源见附件"


def _settings_hint(rows: Iterable[dict[str, Any]]) -> str:
    settings: list[str] = []
    for row in rows:
        value = row.get("setting")
        if value:
            value = str(value)
            if value not in settings:
                settings.append(value)
    return "、".join(settings[:3])


def make_benchmark_chart(
    name: str,
    unit: str,
    rows: list[dict[str, Any]],
    out_path: Path,
    *,
    report_date: str,
    index: int,
) -> dict[str, Any]:
    rows = sorted(rows, key=lambda row: float(row.get("score", 0)), reverse=True)
    max_rows = 12
    rows = rows[:max_rows]
    row_height = 86
    height = max(880, 310 + row_height * len(rows) + 120)
    draw_types = _source_type_hint(rows)
    settings = _settings_hint(rows)
    subtitle = (
        f"单位：{_unit_label(unit)} · 仅在同一基准、同一口径内横向比较 · 来源：{draw_types}"
        + (f" · 口径：{settings}" if settings else "")
        + " · 颜色：蓝=海外，红=中国"
    )
    canvas = Canvas(
        f"基准对比 · {name}",
        subtitle,
        height=height,
        report_date=report_date,
        footer_note="AI Model Radar · 基准数据可能存在自报、复现差异，解读请回到原始来源",
    )
    draw = canvas.draw
    left, right = 380, canvas.width - 100
    top, bottom = max(250, canvas.header_bottom + 28), canvas.height - 150
    plot_width = right - left
    plot_height = bottom - top
    values = [float(row.get("score", 0)) for row in rows]
    max_value = _nice_max(max(values) if values else 0, 5)
    ticks = _tick_values(max_value, 5)

    # Vertical grid and x labels.
    for tick in ticks:
        x = left + plot_width * (tick / max_value if max_value else 0)
        draw.line((x, top, x, bottom), fill=GRID, width=2)
        draw.text(
            (x, bottom + 18),
            fmt_score(tick, unit),
            font=font(21),
            fill=SLATE,
            anchor="ma",
        )

    band = plot_height / max(1, len(rows))
    bar_height = min(52, max(22, band * 0.56))
    for number, row in enumerate(rows):
        center_y = top + band * (number + 0.5)
        value = float(row.get("score", 0))
        color = REGION_COLORS.get(str(row.get("region") or ""), SLATE)
        _right_wrapped(
            draw,
            (left - 26, int(center_y)),
            str(row.get("label") or "未命名"),
            font(26, "bold" if row.get("is_new") else "regular"),
            INK,
            300,
        )
        x_end = left + plot_width * (value / max_value if max_value else 0)
        y0 = int(center_y - bar_height / 2)
        y1 = int(center_y + bar_height / 2)
        if x_end > left + 1:
            draw.rounded_rectangle(
                (left, y0, int(x_end), y1),
                radius=min(12, int(bar_height / 2)),
                fill=color,
            )
        value_text = fmt_score(value, unit)
        draw.text(
            (min(int(x_end) + 14, right - 8), int(center_y)),
            value_text,
            font=font(23, "bold"),
            fill=INK,
            anchor="lm",
        )

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "benchmark",
        "title": name,
        "caption": (
            f"{name} 各模型得分（{_unit_label(unit)}）。来源类型：{draw_types}。"
            "同一基准内才可直接比较；不同基准、不同工具设置的分值不可混用。"
        ),
    }


def make_price_context_chart(
    models: list[dict[str, Any]],
    out_path: Path,
    *,
    report_date: str,
) -> dict[str, Any] | None:
    points: list[dict[str, Any]] = []
    for model in models:
        specs = model.get("specs") or {}
        try:
            context = float(specs.get("context_tokens"))
            price = float(specs.get("input_price_usd_per_m"))
        except (TypeError, ValueError):
            continue
        if context <= 0 or price < 0:
            continue
        points.append(
            {
                "label": str(model.get("name") or model.get("id")),
                "context": context,
                "price": price,
                "region": str(model.get("region") or "other"),
                "open": bool(specs.get("open_weights")),
                "access": str(model.get("access") or ""),
                "is_new": bool(model.get("is_new")),
            }
        )
    if len(points) < 2:
        return None
    points.sort(key=lambda item: item["context"])
    canvas = Canvas(
        "价格 × 上下文窗口",
        "横轴：上下文 tokens（对数刻度） · 纵轴：输入价格 USD / 百万 tokens · "
        "颜色：蓝=海外、红=中国 · 空心=开放权重，实心=闭源/仅 API",
        height=1000,
        report_date=report_date,
        footer_note="AI Model Radar · 价格为公开标价，实际账单受缓存、批处理、阶梯定价影响",
    )
    draw = canvas.draw
    left, right = 180, canvas.width - 90
    top, bottom = max(260, canvas.header_bottom + 28), canvas.height - 145
    plot_width = right - left
    plot_height = bottom - top
    contexts = [point["context"] for point in points]
    x_min = min(contexts) / 1.25
    x_max = max(contexts) * 1.25
    log_min = math.log10(x_min)
    log_max = math.log10(x_max)
    if log_max - log_min < 0.2:
        x_min /= 1.5
        x_max *= 1.5
        log_min = math.log10(x_min)
        log_max = math.log10(x_max)
    max_price = _nice_max(max(point["price"] for point in points), 5)
    y_ticks = _tick_values(max_price, 5)

    # y grid + labels
    for tick in y_ticks:
        y = bottom - plot_height * (tick / max_price if max_price else 0)
        draw.line((left, y, right, y), fill=GRID, width=2)
        draw.text(
            (left - 16, y),
            fmt_price(tick),
            font=font(21),
            fill=SLATE,
            anchor="rm",
        )

    # x ticks: prefer readable powers of two.
    standard = [8_000, 16_000, 32_000, 64_000, 128_000, 256_000, 512_000, 1_000_000, 2_000_000]
    ticks = [value for value in standard if x_min <= value <= x_max]
    if len(ticks) < 3:
        ticks = [
            round(10 ** (log_min + (log_max - log_min) * index / 5), -2)
            for index in range(6)
        ]
        ticks = [int(value) for value in ticks if value > 0]
    for tick in ticks:
        x = left + plot_width * (math.log10(tick) - log_min) / (log_max - log_min)
        draw.line((x, top, x, bottom), fill=GRID, width=2)
        draw.text(
            (int(x), bottom + 18),
            fmt_score(tick, "tokens"),
            font=font(21),
            fill=SLATE,
            anchor="ma",
        )

    def pos(point: dict[str, Any]) -> tuple[float, float]:
        x = left + plot_width * (math.log10(point["context"]) - log_min) / (log_max - log_min)
        y = bottom - plot_height * (point["price"] / max_price if max_price else 0)
        return x, y

    radius = 18
    marker_boxes: list[tuple[int, int, int, int]] = []
    centers: list[tuple[float, float]] = []
    for point in points:
        x, y = pos(point)
        centers.append((x, y))
        color = REGION_COLORS.get(point["region"], SLATE)
        if point["open"]:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=WHITE, outline=color, width=4)
            draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=color)
        else:
            draw.ellipse(
                (x - radius - 2, y - radius - 2, x + radius + 2, y + radius + 2),
                fill=(255, 255, 255),
            )
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
        marker_boxes.append(
            (int(x - radius - 4), int(y - radius - 4), int(x + radius + 4), int(y + radius + 4))
        )

    # Place labels after markers; avoid covering any marker, including a label
    # belonging to a different point.  The white label backing also keeps grid
    # lines from running through the text.
    label_font = font(23, "bold")
    placed: list[tuple[int, int, int, int]] = []
    for point, (x, y) in sorted(
        zip(points, centers), key=lambda pair: pair[1][1], reverse=True
    ):
        text = point["label"]
        text_w = _text_width(draw, text, label_font)
        text_h = label_font.size + 10
        candidates = [
            (int(x + radius + 16), int(y - text_h / 2)),
            (int(x + radius + 16), int(y - text_h - 10)),
            (int(x - radius - 16 - text_w), int(y - text_h / 2)),
            (int(x - text_w / 2), int(y - radius - text_h - 10)),
            (int(x - text_w / 2), int(y + radius + 10)),
            (int(x - radius - 16 - text_w), int(y - text_h - 10)),
            (int(x + radius + 16), int(y + 10)),
            (int(x - radius - 16 - text_w), int(y + 10)),
        ]
        chosen = None
        for bx, by in candidates:
            box = (bx, by, bx + text_w, by + text_h)
            if box[0] < left - 4 or box[2] > right + 4 or box[1] < top - 4 or box[3] > bottom + 4:
                continue
            overlaps = False
            for other in marker_boxes + placed:
                if not (
                    box[2] < other[0]
                    or box[0] > other[2]
                    or box[3] < other[1]
                    or box[1] > other[3]
                ):
                    overlaps = True
                    break
            if overlaps:
                continue
            chosen = box
            break
        if chosen is None:
            bx, by = int(x + radius + 16), int(y - text_h / 2)
            chosen = (bx, by, bx + text_w, by + text_h)
        draw.rounded_rectangle(
            (chosen[0] - 2, chosen[1] - 2, chosen[2] + 2, chosen[3] + 2),
            radius=7,
            fill=WHITE,
        )
        draw.text(
            (chosen[0], chosen[1] + 2),
            text,
            font=label_font,
            fill=INK,
            anchor="la",
        )
        placed.append(chosen)

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "price_context",
        "title": "价格与上下文窗口",
        "caption": (
            "各模型上下文窗口与输入价格对照。空心点表示开放权重；价格与上下文可能按套餐、"
            "缓存或阶梯计价变化，图中为公开标价快照。"
        ),
    }


def _format_metric_value(metric: dict[str, Any], value: float) -> str:
    return fmt_score(value, str(metric.get("unit") or ""))


def make_version_comparison_chart(
    comparison: dict[str, Any],
    out_path: Path,
    *,
    report_date: str,
) -> dict[str, Any]:
    metrics = list(comparison.get("metrics") or [])[:4]
    n = len(metrics)
    cols = 1 if n == 1 else 2
    rows = max(1, math.ceil(n / cols))
    height = 810 if n <= 2 else 1030
    canvas = Canvas(
        f"版本对比 · {comparison.get('family', '')}",
        f"{comparison.get('from_version', '')} → {comparison.get('to_version', '')} · "
        "绿色表示相对上一版本更优，红色表示更差；不同指标各自缩放",
        height=height,
        report_date=report_date,
        footer_note="AI Model Radar · 对比口径与来源见报告；未披露的指标不应视为 0",
    )
    draw = canvas.draw
    outer_left, outer_right = 70, canvas.width - 70
    grid_top, grid_bottom = max(270, canvas.header_bottom + 54), canvas.height - 120
    gap = 28
    panel_width = (outer_right - outer_left - gap * (cols - 1)) / cols
    panel_height = (grid_bottom - grid_top - gap * (rows - 1)) / rows

    for index, metric in enumerate(metrics):
        row, col = divmod(index, cols)
        x0 = int(outer_left + col * (panel_width + gap))
        y0 = int(grid_top + row * (panel_height + gap))
        x1 = int(x0 + panel_width)
        y1 = int(y0 + panel_height)
        draw.rounded_rectangle((x0, y0, x1, y1), radius=18, fill=SURFACE, outline=GRID, width=2)
        title = str(metric.get("name") or "")
        unit = str(metric.get("unit") or "")
        draw.text(
            (x0 + 28, y0 + 22),
            title,
            font=font(27, "bold"),
            fill=INK,
            anchor="la",
        )
        draw.text(
            (x0 + 28, y0 + 58),
            _unit_label(unit),
            font=font(20),
            fill=SLATE,
            anchor="la",
        )
        previous = float(metric.get("previous") or 0)
        current = float(metric.get("current") or 0)
        scale_max = max(previous, current, 1e-9) * 1.2
        chart_top = y0 + 118
        chart_bottom = y1 - 76
        chart_height = max(20, chart_bottom - chart_top)
        center = (x0 + x1) / 2
        bar_width = min(88, max(48, (x1 - x0) * 0.15))
        positions = (center - bar_width * 0.85, center + bar_width * 0.85)
        base_line = y1 - 64

        # baseline and top reference line
        draw.line((x0 + 28, base_line, x1 - 28, base_line), fill=(203, 213, 225), width=2)
        draw.line((x0 + 28, chart_top, x1 - 28, chart_top), fill=GRID, width=1)

        for label, value, bar_x, color in (
            ("上一版本", previous, positions[0], (148, 163, 184)),
            ("当前版本", current, positions[1], BLUE),
        ):
            bar_height = chart_height * (value / scale_max if scale_max else 0)
            bar_y0 = base_line - bar_height
            if value > 0:
                draw.rounded_rectangle(
                    (bar_x - bar_width / 2, bar_y0, bar_x + bar_width / 2, base_line),
                    radius=min(10, bar_width / 3),
                    fill=color,
                )
            draw.text(
                (bar_x, bar_y0 - 8),
                _format_metric_value(metric, value),
                font=font(22, "bold"),
                fill=INK,
                anchor="mb",
            )
            draw.text(
                (bar_x, base_line + 16),
                label,
                font=font(20),
                fill=SLATE,
                anchor="ma",
            )

        # trend badge
        if previous == 0:
            delta = "新增" if current > 0 else "0%"
            improvement = 1 if current > 0 else 0
        else:
            raw = (current - previous) / abs(previous) * 100
            delta = f"{'↑' if raw > 0 else '↓' if raw < 0 else '→'} {abs(raw):.0f}%"
            higher_is_better = metric.get("higher_is_better", True)
            improvement = current - previous if higher_is_better else previous - current
        badge_color = GREEN if improvement > 0 else RED if improvement < 0 else SLATE
        badge_x = x1 - 28
        badge_y = y0 + 36
        draw.text(
            (badge_x, badge_y),
            delta,
            font=font(22, "bold"),
            fill=badge_color,
            anchor="ra",
        )

    # legend
    legend_y = canvas.header_bottom + 18
    draw.rounded_rectangle((outer_left + 8, legend_y + 6, outer_left + 24, legend_y + 22), radius=3, fill=(148, 163, 184))
    draw.text((outer_left + 34, legend_y), "上一版本", font=font(20), fill=SLATE, anchor="la")
    draw.rounded_rectangle((outer_left + 168, legend_y + 6, outer_left + 184, legend_y + 22), radius=3, fill=BLUE)
    draw.text((outer_left + 194, legend_y), "当前版本", font=font(20), fill=SLATE, anchor="la")

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "version",
        "title": f"{comparison.get('from_version', '')} → {comparison.get('to_version', '')}",
        "caption": (
            f"{comparison.get('family', '')} 版本对比：{comparison.get('from_version', '')} → "
            f"{comparison.get('to_version', '')}。每个指标单独缩放，不宜跨指标比较柱高。"
        ),
        "insight": str(comparison.get("insight") or ""),
        "source_ids": list(comparison.get("source_ids") or []),
    }


def make_sentiment_chart(
    summaries: list[dict[str, Any]],
    out_path: Path,
    *,
    report_date: str,
) -> dict[str, Any] | None:
    rows = [row for row in summaries if int(row.get("sample_size") or 0) > 0]
    if not rows:
        return None
    rows = sorted(rows, key=lambda row: (-int(row.get("sample_size") or 0), str(row.get("platform"))))
    height = max(820, 300 + 78 * len(rows) + 120)
    canvas = Canvas(
        "社区评价 · 情绪分布",
        "按平台统计公开视频、帖子与评论的编辑判断；条末为样本量，混合表示正反都有",
        height=height,
        report_date=report_date,
        footer_note="AI Model Radar · 情绪是编辑分类，不是平台官方评分；样本量小需谨慎解读",
    )
    draw = canvas.draw
    left, right = 350, canvas.width - 225
    top, bottom = max(286, canvas.header_bottom + 58), canvas.height - 130
    plot_width = right - left
    plot_height = bottom - top

    # Legend.
    legend_x, legend_y = 380, canvas.header_bottom + 16
    for key in ("positive", "mixed", "neutral", "negative"):
        draw.rounded_rectangle((legend_x, legend_y + 5, legend_x + 18, legend_y + 23), radius=4, fill=SENTIMENT_COLORS[key])
        draw.text((legend_x + 26, legend_y), SENTIMENT_LABELS[key], font=font(20), fill=SLATE, anchor="la")
        legend_x += 150

    band = plot_height / max(1, len(rows))
    bar_height = min(46, max(26, band * 0.56))
    for number, row in enumerate(rows):
        y_center = top + band * (number + 0.5)
        _right_wrapped(
            draw,
            (left - 26, int(y_center)),
            str(row.get("platform")),
            font(25, "bold"),
            INK,
            240,
        )
        total = int(row.get("sample_size") or 0)
        x = left
        y0 = int(y_center - bar_height / 2)
        y1 = int(y_center + bar_height / 2)
        draw.rounded_rectangle((left, y0, right, y1), radius=min(12, int(bar_height / 2)), fill=(241, 245, 249))
        for key in ("positive", "mixed", "neutral", "negative"):
            count = int(row.get(key) or 0)
            if not count or total <= 0:
                continue
            segment = plot_width * count / total
            draw.rectangle((int(x), y0, int(x + segment), y1), fill=SENTIMENT_COLORS[key])
            if segment > 42:
                draw.text(
                    (int(x + segment / 2), int(y_center)),
                    str(count),
                    font=font(20, "bold"),
                    fill=WHITE if key in ("positive", "negative", "mixed") else INK,
                    anchor="mm",
                )
            x += segment
        # Pillow rounded corners are hidden by the rectangles above; redraw the outer ends
        # is unnecessary for readability, but a final white outline would add noise.
        net = int(row.get("positive") or 0) - int(row.get("negative") or 0)
        draw.text(
            (right + 22, int(y_center)),
            f"n={total}  ·  净 {net:+d}",
            font=font(21),
            fill=SLATE,
            anchor="lm",
        )

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "sentiment",
        "title": "社区情绪分布",
        "caption": (
            "各平台样本的情绪分布。净情绪 = 正面条数 − 负面条数，仅用于描述本期样本，"
            "不构成总体比例估计；平台样本量差异较大。"
        ),
    }


def make_agent_matrix_chart(
    matrix: dict[str, Any],
    out_path: Path,
    *,
    report_date: str,
) -> dict[str, Any] | None:
    features = [item for item in matrix.get("features", []) if isinstance(item, dict) and item.get("id")]
    agents = [item for item in matrix.get("agents", []) if isinstance(item, dict) and item.get("name")]
    if not features or not agents:
        return None
    features = features[:8]
    agents = agents[:10]
    height = max(870, 300 + 88 * len(agents) + 110)
    canvas = Canvas(
        "Agent 能力矩阵",
        "按公开产品资料对能力进行 0–2 级标注；只表示“当前公开可见能力”，不代表实测排名",
        height=height,
        report_date=report_date,
        footer_note="AI Model Radar · 能力判断会随产品更新变化；详细依据见数据文件与来源",
    )
    draw = canvas.draw
    left, right = 420, canvas.width - 90
    top, bottom = max(360, canvas.header_bottom + 122), canvas.height - 120
    col_width = (right - left) / len(features)
    row_height = (bottom - top) / len(agents)

    # Legend.
    legend_x, legend_y = 430, canvas.header_bottom + 16
    for level in (0, 1, 2):
        fill, text_color, glyph = MATRIX_COLORS[level]
        draw.rounded_rectangle((legend_x, legend_y + 5, legend_x + 20, legend_y + 25), radius=4, fill=fill)
        label = {0: "0 无/未知", 1: "1 具备", 2: "2 强/原生"}[level]
        draw.text((legend_x + 28, legend_y), label, font=font(20), fill=SLATE, anchor="la")
        legend_x += 210

    # Feature headers sit above the row boxes; the tallest wrapped label
    # determines the whole block's starting point.
    header_gap = 16
    line_height = 26
    for index, feature in enumerate(features):
        cx = left + col_width * (index + 0.5)
        lines = wrap_text(draw, str(feature.get("label") or feature.get("id")), font(22, "bold"), int(col_width - 18))[:3]
        block_height = line_height * len(lines)
        y = top - header_gap - block_height + 4
        for line in lines:
            draw.text((cx, y), line, font=font(22, "bold"), fill=INK, anchor="ma")
            y += line_height

    for row_index, agent in enumerate(agents):
        y_center = top + row_height * (row_index + 0.5)
        label_y = y_center
        _right_wrapped(
            draw,
            (left - 24, int(label_y - 14)),
            str(agent.get("name")),
            font(25, "bold" if agent.get("is_new") else "regular"),
            INK,
            300,
        )
        vendor = str(agent.get("vendor") or "")
        if vendor:
            draw.text(
                (left - 24, int(label_y + 22)),
                vendor,
                font=font(18),
                fill=SLATE,
                anchor="ra",
            )
        values = agent.get("values") or {}
        for col_index, feature in enumerate(features):
            value = values.get(feature["id"], 0)
            try:
                level = int(value or 0)
            except (TypeError, ValueError):
                level = 0
            level = min(2, max(0, level))
            fill, text_color, glyph = MATRIX_COLORS[level]
            x0 = int(left + col_width * col_index + 4)
            x1 = int(left + col_width * (col_index + 1) - 4)
            draw.rounded_rectangle(
                (x0, int(y_center - 22), x1, int(y_center + 22)),
                radius=10,
                fill=fill,
            )
            draw.text(
                (int((x0 + x1) / 2), int(y_center)),
                glyph,
                font=font(22, "bold"),
                fill=text_color,
                anchor="mm",
            )

    canvas.finish(out_path)
    return {
        "filename": out_path.name,
        "kind": "agent_matrix",
        "title": "Agent 能力矩阵",
        "caption": (
            "Agent 产品当前公开能力矩阵。0=无或未披露，1=具备，2=强/原生；"
            "该矩阵是产品层比较，不是独立基准测试分数。"
        ),
    }


def _model_row(model: dict[str, Any], benchmark: dict[str, Any], sources: dict[str, dict[str, Any]]) -> dict[str, Any]:
    source = sources.get(str(benchmark.get("source_id") or ""), {})
    source_type = benchmark.get("source_type") or source.get("source_type")
    return {
        "label": str(model.get("name") or model.get("id")),
        "score": benchmark.get("score"),
        "region": model.get("region"),
        "is_new": bool(model.get("is_new")),
        "source_type": source_type,
        "setting": benchmark.get("setting"),
    }


def make_charts(
    data: dict[str, Any],
    config: dict[str, Any],
    out_dir: Path,
    *,
    report_date: str,
) -> list[dict[str, Any]]:
    """Create all available charts and return ordered metadata."""

    out_dir.mkdir(parents=True, exist_ok=True)
    charts: list[dict[str, Any]] = []
    models = [item for item in data.get("models", []) if isinstance(item, dict)]
    sources = source_lookup(data)

    # Benchmark panels, one per benchmark (name + unit).
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for model in models:
        for benchmark in model.get("benchmarks") or []:
            if not isinstance(benchmark, dict):
                continue
            name = str(benchmark.get("name") or "")
            unit = str(benchmark.get("unit") or "")
            if not name or benchmark.get("score") is None:
                continue
            grouped[(name, unit)].append(_model_row(model, benchmark, sources))
    ranked = sorted(grouped.items(), key=lambda pair: (-len(pair[1]), pair[0][0]))
    max_bench = int(config.get("charts", {}).get("max_benchmark_charts", 3))
    for index, ((name, unit), rows) in enumerate(ranked[:max_bench], 1):
        filename = f"benchmark-{index:02d}-{safe_slug(name)}.png"
        metadata = make_benchmark_chart(
            name,
            unit,
            rows,
            out_dir / filename,
            report_date=report_date,
            index=index,
        )
        metadata["index"] = index
        charts.append(metadata)

    price_chart = make_price_context_chart(
        models,
        out_dir / "price-vs-context.png",
        report_date=report_date,
    )
    if price_chart:
        charts.append(price_chart)

    comparisons = [item for item in data.get("version_comparisons") or [] if isinstance(item, dict)]
    max_versions = int(config.get("charts", {}).get("max_version_charts", 3))
    for item in comparisons[:max_versions]:
        filename = f"version-{safe_slug(str(item.get('id') or item.get('family') or 'compare'))}.png"
        charts.append(
            make_version_comparison_chart(item, out_dir / filename, report_date=report_date)
        )

    sentiment_chart = make_sentiment_chart(
        list(data.get("_platform_summary") or []),
        out_dir / "community-sentiment.png",
        report_date=report_date,
    )
    if sentiment_chart:
        charts.append(sentiment_chart)

    matrix = data.get("agent_matrix")
    if isinstance(matrix, dict):
        matrix_chart = make_agent_matrix_chart(
            matrix,
            out_dir / "agent-capabilities.png",
            report_date=report_date,
        )
        if matrix_chart:
            charts.append(matrix_chart)

    # A compact data appendix: keep the numbers next to the visuals for auditability.
    for chart in charts:
        chart["width"] = W
        chart["height"] = None
    return charts
