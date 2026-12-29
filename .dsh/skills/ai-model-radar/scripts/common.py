"""Shared helpers for the AI Model Radar skill.

The module deliberately depends only on the Python standard library.
Document and chart modules import third-party libraries lazily so that
``radar.py locate`` and validation still work in a minimal environment.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

APP_NAME = "ai-model-radar"
DEFAULT_TZ = "Asia/Shanghai"
DEFAULT_PLATFORMS = [
    "YouTube",
    "Bilibili",
    "Reddit",
    "Hacker News",
    "X",
    "知乎",
    "小红书",
    "抖音",
]

REGION_LABELS = {
    "cn": "中国",
    "international": "海外",
    "other": "其他",
}

SOURCE_TYPE_LABELS = {
    "official": "官方",
    "independent": "独立评测",
    "community": "社区",
    "media": "媒体",
    "research": "研究",
}

SENTIMENT_LABELS = {
    "positive": "正面",
    "mixed": "混合",
    "neutral": "中性",
    "negative": "负面",
}

ACCESS_LABELS = {
    "open_weights": "开放权重",
    "open_source": "开源",
    "api": "仅 API",
    "closed": "闭源",
    "enterprise": "企业版",
    "unknown": "未知",
}

AGENT_CATEGORY_LABELS = {
    "coding_agent": "编码 Agent",
    "computer_use": "电脑操作",
    "browser_agent": "浏览器 Agent",
    "agent_platform": "Agent 平台",
    "assistant": "助手",
    "workflow": "工作流",
    "research": "研究 Agent",
    "other": "其他",
}


class RadarError(Exception):
    """User-facing error raised by the radar pipeline."""


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


DEFAULT_CONFIG: dict[str, Any] = {
    "timezone": DEFAULT_TZ,
    "date_window_days": 2,
    "platforms": list(DEFAULT_PLATFORMS),
    "paths": {
        "data": "data",
        "charts": "charts",
        "reports": "reports",
        "docs": "docs",
    },
    "desktop": {
        "enabled": True,
        "dir": "",
        "latest_alias": "AI模型与Agent日报-最新.docx",
    },
    "github": {
        "owner": "",
        "repo": "ai-model-radar",
        "branch": "main",
        "visibility": "public",
        "auto_create": True,
        "pages": True,
        "token_env": "GITHUB_TOKEN",
        "remote_name": "origin",
    },
    "charts": {
        "max_benchmark_charts": 3,
        "max_version_charts": 3,
        "max_models_in_chart": 10,
    },
}


def _candidate_project_roots(start: Path | None = None) -> list[Path]:
    start = (start or Path.cwd()).resolve()
    candidates: list[Path] = []
    for parent in [start, *start.parents]:
        candidates.append(parent)
    for env_name in ("AI_MODEL_RADAR_HOME", "AI_RADAR_HOME"):
        value = os.environ.get(env_name)
        if value:
            candidates.append(Path(value).expanduser())
    pointer = Path.home() / ".ai-model-radar.json"
    if pointer.exists():
        try:
            payload = json.loads(pointer.read_text(encoding="utf-8"))
            value = payload.get("project_root") if isinstance(payload, dict) else None
            if value:
                candidates.append(Path(value).expanduser())
        except (OSError, ValueError):
            pass
    candidates.extend(
        [
            start / "ai-model-radar",
            Path.home() / "ai-model-radar",
            Path.home() / "AI-Model-Radar",
        ]
    )
    return candidates


def find_project_root(start: Path | None = None) -> Path:
    """Find the report repository, not the installed skill directory.

    A project root contains ``config.json`` and the bundled skill directory.
    Explicit CLI arguments remain the most reliable way to select a project;
    this function exists so that a globally installed copy of the skill can
    still find its data repository.
    """

    seen: set[Path] = set()
    for candidate in _candidate_project_roots(start):
        candidate = candidate.resolve()
        if candidate in seen:
            continue
        seen.add(candidate)
        if (candidate / "config.json").is_file() and (
            candidate / ".dsh" / "skills" / APP_NAME
        ).is_dir():
            return candidate
    raise RadarError(
        "找不到 ai-model-radar 项目根目录。请把 DSH 会话打开在仓库根目录，"
        "或用 --config 指定 config.json，或设置 AI_MODEL_RADAR_HOME。"
    )


def load_config(config_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    if config_path:
        path = Path(config_path).expanduser().resolve()
    else:
        path = find_project_root() / "config.json"
    if not path.is_file():
        raise RadarError(f"配置文件不存在：{path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        raise RadarError(f"配置文件不是有效 JSON：{path} ({exc})") from exc
    if not isinstance(payload, dict):
        raise RadarError(f"配置文件顶层必须是对象：{path}")
    config = deep_merge(DEFAULT_CONFIG, payload)
    config["_config_path"] = str(path)
    config["_project_root"] = str(path.parent)
    return config


def project_root(config: dict[str, Any]) -> Path:
    return Path(config["_project_root"])


def path_from_config(config: dict[str, Any], key: str) -> Path:
    value = config.get("paths", {}).get(key, DEFAULT_CONFIG["paths"][key])
    path = Path(str(value)).expanduser()
    if not path.is_absolute():
        path = project_root(config) / path
    return path


def timezone_name(config: dict[str, Any]) -> str:
    return str(config.get("timezone") or DEFAULT_TZ)


def now_local(config: dict[str, Any]) -> datetime:
    return datetime.now(timezone.utc).astimezone(ZoneInfo(timezone_name(config)))


def today_local(config: dict[str, Any]) -> str:
    return now_local(config).date().isoformat()


def parse_date(value: str | None, config: dict[str, Any], default_today: bool = True) -> str:
    if value:
        try:
            return date.fromisoformat(str(value)[:10]).isoformat()
        except ValueError as exc:
            raise RadarError(f"日期格式应为 YYYY-MM-DD：{value}") from exc
    if not default_today:
        raise RadarError("缺少日期")
    return today_local(config)


def read_json(path: str | os.PathLike[str]) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise RadarError(f"文件不存在：{path}") from exc
    except ValueError as exc:
        raise RadarError(f"不是有效 JSON：{path} ({exc})") from exc


def write_json(path: str | os.PathLike[str], payload: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    target.write_text(text + "\n", encoding="utf-8")


def ensure_dir(path: str | os.PathLike[str]) -> Path:
    target = Path(path)
    target.mkdir(parents=True, exist_ok=True)
    return target


def configure_stdio() -> None:
    """Keep Chinese output readable on Windows terminals."""

    import sys

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def local_iso(dt: datetime | None = None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone().isoformat(timespec="seconds")


def fmt_int(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if number >= 1_000_000_000:
        return f"{number / 1_000_000_000:.2f}B"
    if number >= 1_000_000:
        return f"{number / 1_000_000:.2f}M"
    if number >= 1_000:
        return f"{number / 1_000:.0f}K"
    return f"{number:.0f}"


def fmt_tokens(value: Any) -> str:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return "—"
    if number >= 1_000_000:
        value = f"{number / 1_000_000:.2f}".rstrip("0").rstrip(".")
        return f"{value}M"
    if number >= 1_000:
        value = f"{number / 1_000:.1f}".rstrip("0").rstrip(".")
        return f"{value}K"
    return f"{number:g}"


def fmt_price(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if number == 0:
        return "免费"
    if number >= 100:
        return f"${number:,.0f}"
    return f"${number:.4g}"


def fmt_score(value: Any, unit: str = "") -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if unit == "%":
        return f"{number:.1f}%"
    if unit in ("tokens", "token"):
        return fmt_tokens(number)
    if unit in ("usd_per_m", "USD/M"):
        return fmt_price(number)
    return f"{number:g}{(' ' + unit) if unit else ''}"


def safe_slug(value: str) -> str:
    value = re.sub(r"[^\w\u4e00-\u9fff.-]+", "-", str(value), flags=re.UNICODE).strip("-._")
    return value or "item"


def normalize_url(value: Any) -> str:
    return str(value or "").strip()


def short_text(value: Any, limit: int = 180) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


def desktop_directory(config: dict[str, Any]) -> Path:
    configured = str(config.get("desktop", {}).get("dir") or "").strip()
    if configured:
        return Path(os.path.expandvars(os.path.expanduser(configured))).resolve()
    home = Path.home()
    candidates = [
        home / "Desktop",
        home / "OneDrive" / "Desktop",
        Path(os.environ.get("OneDrive", "")) / "Desktop" if os.environ.get("OneDrive") else None,
    ]
    for candidate in candidates:
        if candidate and candidate.is_dir():
            return candidate.resolve()
    return (home / "Desktop").resolve()


def copy_to_desktop(
    source: str | os.PathLike[str],
    config: dict[str, Any],
    alias: str | None = None,
) -> list[Path]:
    source_path = Path(source)
    if not source_path.is_file():
        raise RadarError(f"无法复制到桌面，文件不存在：{source_path}")
    target_dir = desktop_directory(config)
    target_dir.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    target = target_dir / source_path.name
    shutil.copy2(source_path, target)
    copied.append(target)
    if alias:
        alias_path = target_dir / alias
        shutil.copy2(source_path, alias_path)
        copied.append(alias_path)
    return copied


def platform_order(config: dict[str, Any]) -> list[str]:
    configured = config.get("platforms")
    if isinstance(configured, list) and configured:
        return [str(item) for item in configured]
    return list(DEFAULT_PLATFORMS)


def platform_label(platform: str) -> str:
    labels = {
        "Hacker News": "Hacker News",
        "知乎": "知乎",
        "小红书": "小红书",
        "抖音": "抖音",
    }
    return labels.get(platform, platform)


def sentiment_score(value: str) -> float:
    return {"positive": 1.0, "mixed": 0.0, "neutral": 0.0, "negative": -1.0}.get(value, 0.0)


def metric_sort_key(entry: dict[str, Any]) -> tuple[int, str]:
    return (int(entry.get("order", 1000)), str(entry.get("name", "")))


def source_lookup(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(item.get("id")): item
        for item in data.get("sources", [])
        if isinstance(item, dict) and item.get("id")
    }


def group_community(items: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        grouped[str(item.get("platform", "其他"))].append(item)
    return grouped


def item_engagement(item: dict[str, Any]) -> float:
    engagement = item.get("engagement") or {}
    if not isinstance(engagement, dict):
        return 0.0
    total = 0.0
    for key in ("views", "likes", "comments", "shares", "plays"):
        try:
            total += max(0.0, float(engagement.get(key) or 0))
        except (TypeError, ValueError):
            continue
    return total


def platform_summary(
    items: list[dict[str, Any]],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    grouped = group_community(items)
    summaries: list[dict[str, Any]] = []
    for platform in platform_order(config):
        platform_items = grouped.get(platform, [])
        counts = {"positive": 0, "mixed": 0, "neutral": 0, "negative": 0}
        for item in platform_items:
            sentiment = str(item.get("sentiment", "neutral"))
            if sentiment not in counts:
                sentiment = "neutral"
            counts[sentiment] += 1
        summaries.append(
            {
                "platform": platform,
                "sample_size": len(platform_items),
                **counts,
                "net_sentiment": counts["positive"] - counts["negative"],
            }
        )
    # Keep any platforms present in data but absent from config.
    for platform, platform_items in grouped.items():
        if platform in {entry["platform"] for entry in summaries}:
            continue
        counts = {"positive": 0, "mixed": 0, "neutral": 0, "negative": 0}
        for item in platform_items:
            sentiment = str(item.get("sentiment", "neutral"))
            if sentiment not in counts:
                sentiment = "neutral"
            counts[sentiment] += 1
        summaries.append(
            {
                "platform": platform,
                "sample_size": len(platform_items),
                **counts,
                "net_sentiment": counts["positive"] - counts["negative"],
            }
        )
    return summaries


def enrich_data(data: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with display-only derived fields."""

    enriched = json.loads(json.dumps(data, ensure_ascii=False))
    enriched["_platform_summary"] = platform_summary(
        list(enriched.get("community", {}).get("items", [])), config
    )
    enriched["_stats"] = {
        "models": len(enriched.get("models", [])),
        "new_models": sum(1 for item in enriched.get("models", []) if item.get("is_new")),
        "agent_updates": len(enriched.get("agent_updates", [])),
        "community_items": len(enriched.get("community", {}).get("items", [])),
        "platforms": sum(
            1
            for entry in enriched["_platform_summary"]
            if entry.get("sample_size", 0) > 0
        ),
        "benchmarks": sum(
            len(entry.get("benchmarks", []))
            for entry in enriched.get("models", [])
            if isinstance(entry, dict)
        ),
    }
    return enriched
