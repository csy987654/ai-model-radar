"""Validate a daily AI Model Radar dataset before any artifact is built."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date
from typing import Any
from urllib.parse import urlparse

from common import (
    ACCESS_LABELS,
    REGION_LABELS,
    SENTIMENT_LABELS,
    SOURCE_TYPE_LABELS,
    RadarError,
    platform_order,
)

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _date_value(value: Any) -> date | None:
    if not value:
        return None
    text = str(value).strip()
    if ISO_DATE_RE.match(text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    # Accept ISO timestamps, including a trailing Z.
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _number_ok(value: Any, *, allow_none: bool = True, minimum: float | None = None) -> bool:
    if value is None:
        return allow_none
    if not _is_number(value):
        return False
    if minimum is not None and float(value) < minimum:
        return False
    return True


def _url_ok(value: Any) -> bool:
    try:
        parsed = urlparse(str(value))
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _add(
    errors: list[str],
    warnings: list[str],
    condition: bool,
    message: str,
    *,
    severity: str = "error",
) -> bool:
    if condition:
        return True
    (errors if severity == "error" else warnings).append(message)
    return False


def _check_source_refs(
    sources: set[str],
    value: Any,
    label: str,
    errors: list[str],
) -> list[str]:
    refs = value if isinstance(value, list) else []
    ids: list[str] = []
    if not refs:
        errors.append(f"{label}: 至少需要一个 source_id")
        return ids
    for ref in refs:
        ref = str(ref)
        ids.append(ref)
        if ref not in sources:
            errors.append(f"{label}: 引用了不存在的 source_id {ref!r}")
    return ids


def validate_data(
    data: Any,
    config: dict[str, Any],
    expected_date: str | None = None,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(data, dict):
        raise RadarError("数据文件顶层必须是 JSON 对象")
    if not _add(errors, warnings, bool(data.get("date")), "data.date 必填"):
        return errors, warnings

    report_date = _date_value(data.get("date"))
    if not _add(
        errors, warnings, report_date is not None,
        f"data.date 不是有效日期：{data.get('date')!r}",
    ):
        return errors, warnings
    if expected_date and str(data.get("date")) != expected_date:
        errors.append(f"data.date={data.get('date')!r} 与 --date={expected_date} 不一致")

    # ------------------------------------------------------------------ sources
    sources_payload = data.get("sources")
    if not _add(
        errors, warnings,
        isinstance(sources_payload, list) and bool(sources_payload),
        "data.sources 必须是非空数组",
    ):
        sources_payload = []

    source_ids: set[str] = set()
    for index, source in enumerate(sources_payload, 1):
        label = f"sources[{index}]"
        if not isinstance(source, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        sid = str(source.get("id") or "")
        if not sid:
            errors.append(f"{label}: id 必填")
        elif sid in source_ids:
            errors.append(f"{label}: source_id {sid!r} 重复")
        else:
            source_ids.add(sid)
        for field in ("title", "publisher", "url", "source_type"):
            if not source.get(field):
                errors.append(f"{label}: {field} 必填")
        if source.get("url") and not _url_ok(source.get("url")):
            errors.append(f"{label}: url 必须是 http(s) 链接")
        if source.get("source_type") and source.get("source_type") not in SOURCE_TYPE_LABELS:
            warnings.append(
                f"{label}: 未识别的 source_type {source.get('source_type')!r}，"
                "将按原文原样展示"
            )
        if source.get("published_at") and not _date_value(source.get("published_at")):
            errors.append(f"{label}: published_at 不是有效日期")
        elif not source.get("published_at"):
            warnings.append(f"{label}: 缺少 published_at，将降低来源可信度标注")
        if source.get("published_at"):
            published = _date_value(source.get("published_at"))
            if published and report_date and (published - report_date).days > 1:
                warnings.append(
                    f"{label}: published_at={published} 晚于报告日期 {report_date}"
                )

    # ------------------------------------------------------------------- models
    models = data.get("models")
    if not isinstance(models, list):
        errors.append("data.models 必须是数组")
        models = []
    model_ids: set[str] = set()
    for index, model in enumerate(models, 1):
        label = f"models[{index}]"
        if not isinstance(model, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        mid = str(model.get("id") or "")
        if not mid:
            errors.append(f"{label}: id 必填")
        elif mid in model_ids:
            errors.append(f"{label}: model id {mid!r} 重复")
        else:
            model_ids.add(mid)
        for field in ("name", "vendor", "region", "release_date", "summary"):
            if not model.get(field):
                errors.append(f"{label}: {field} 必填")
        if model.get("region") and model.get("region") not in REGION_LABELS:
            warnings.append(f"{label}: region 建议使用 cn/international/other")
        if model.get("release_date") and not _date_value(model.get("release_date")):
            errors.append(f"{label}: release_date 不是有效日期")
        if model.get("access") and model.get("access") not in ACCESS_LABELS:
            warnings.append(
                f"{label}: 未识别的 access {model.get('access')!r}，"
                "建议使用 open_weights/api/closed/unknown"
            )
        if isinstance(model.get("source_ids"), list) and model.get("source_ids"):
            _check_source_refs(source_ids, model.get("source_ids"), f"{label}.source_ids", errors)
        else:
            errors.append(f"{label}: source_ids 必填，且至少一个")
        specs = model.get("specs") or {}
        if not isinstance(specs, dict):
            errors.append(f"{label}.specs 必须是对象")
            specs = {}
        for field in (
            "context_tokens",
            "max_output_tokens",
            "input_price_usd_per_m",
            "output_price_usd_per_m",
        ):
            value = specs.get(field)
            if not _number_ok(value, allow_none=True, minimum=0):
                errors.append(f"{label}.specs.{field}: 必须是非负数字或 null")
        if specs.get("context_tokens") in (0, None):
            warnings.append(f"{label}: 缺少有效的 context_tokens，价格-上下文图将跳过")
        if "open_weights" in specs and not isinstance(specs.get("open_weights"), bool):
            warnings.append(f"{label}.specs.open_weights 应为布尔值")
        if "multimodal" in specs and not isinstance(specs.get("multimodal"), list):
            warnings.append(f"{label}.specs.multimodal 应为数组")

        benchmarks = model.get("benchmarks") or []
        if not isinstance(benchmarks, list):
            errors.append(f"{label}.benchmarks 必须是数组")
            benchmarks = []
        seen_benchmarks: Counter[tuple[str, str]] = Counter()
        for b_index, benchmark in enumerate(benchmarks, 1):
            b_label = f"{label}.benchmarks[{b_index}]"
            if not isinstance(benchmark, dict):
                errors.append(f"{b_label}: 必须是对象")
                continue
            name = str(benchmark.get("name") or "")
            unit = str(benchmark.get("unit") or "")
            if not name:
                errors.append(f"{b_label}: name 必填")
            if not _number_ok(benchmark.get("score"), allow_none=False):
                errors.append(f"{b_label}: score 必须是数字")
            if not unit:
                warnings.append(f"{b_label}: 缺少 unit；图表会无法标注单位")
            if unit == "%":
                score = benchmark.get("score")
                if _is_number(score) and not 0 <= float(score) <= 100:
                    errors.append(f"{b_label}: 百分比分数应在 0–100 之间")
            source_id = benchmark.get("source_id")
            if not source_id:
                errors.append(f"{b_label}: source_id 必填")
            elif str(source_id) not in source_ids:
                errors.append(f"{b_label}: 引用了不存在的 source_id {source_id!r}")
            if benchmark.get("source_type") and benchmark.get("source_type") not in SOURCE_TYPE_LABELS:
                warnings.append(f"{b_label}: 未识别的 source_type")
            if name and unit:
                seen_benchmarks[(name, unit)] += 1
                if seen_benchmarks[(name, unit)] > 1:
                    warnings.append(f"{b_label}: 同一模型下基准 {name!r} 重复")
            if benchmark.get("score") is not None and not benchmark.get("setting"):
                warnings.append(
                    f"{b_label}: 建议填写 setting（如 agentic / 无工具 / 自洽投票），"
                    "否则不同来源的口径可能不可比"
                )

    # --------------------------------------------------------------- dashboard
    dashboard = data.get("dashboard")
    if dashboard is None and str(config.get("report_style") or "") == "dashboard":
        errors.append("report_style=dashboard 需要 data.dashboard")
    if dashboard is not None:
        if not isinstance(dashboard, dict):
            errors.append("data.dashboard 必须是对象")
        else:
            order = dashboard.get("model_order")
            if order is not None:
                if not isinstance(order, list):
                    errors.append("dashboard.model_order 必须是数组")
                else:
                    if set(map(str, order)) != model_ids:
                        warnings.append("dashboard.model_order 未完整覆盖 data.models 的 id")
                    if len(order) != len(set(map(str, order))):
                        errors.append("dashboard.model_order 存在重复 id")
            metric_list = dashboard.get("metrics")
            if not isinstance(metric_list, list) or not metric_list:
                errors.append("dashboard.metrics 必须是非空数组")
                metric_list = []
            seen_metric_ids: set[str] = set()
            for index, metric in enumerate(metric_list, 1):
                label = f"dashboard.metrics[{index}]"
                if not isinstance(metric, dict):
                    errors.append(f"{label}: 必须是对象")
                    continue
                for field in ("id", "label", "group", "unit", "source_id"):
                    if not metric.get(field):
                        errors.append(f"{label}: {field} 必填")
                metric_id = str(metric.get("id") or "")
                if metric_id:
                    if metric_id in seen_metric_ids:
                        errors.append(f"{label}: id {metric_id!r} 重复")
                    seen_metric_ids.add(metric_id)
                if metric.get("source_id") and str(metric.get("source_id")) not in source_ids:
                    errors.append(f"{label}: 引用了不存在的 source_id {metric.get('source_id')!r}")
                values = metric.get("values")
                if not isinstance(values, dict):
                    errors.append(f"{label}: values 必须是对象")
                    continue
                for model_id, value in values.items():
                    if str(model_id) not in model_ids:
                        errors.append(f"{label}: values 包含未知模型 id {model_id!r}")
                    if not _number_ok(value, allow_none=False):
                        errors.append(f"{label}: {model_id!r} 的分值必须是数字")
                missing_models = sorted(model_ids - set(map(str, values)))
                if missing_models:
                    errors.append(f"{label}: 缺少模型分值 {', '.join(missing_models)}")
            if len(metric_list) < 2:
                warnings.append("dashboard.metrics 少于两项，比较图的信息量会很低")
            takeaways = dashboard.get("takeaways")
            if takeaways is not None and not isinstance(takeaways, list):
                errors.append("dashboard.takeaways 必须是字符串数组")

    # ------------------------------------------------------- version comparisons
    comparisons = data.get("version_comparisons") or []
    if not isinstance(comparisons, list):
        errors.append("data.version_comparisons 必须是数组（可为空）")
        comparisons = []
    seen_comparison_ids: set[str] = set()
    for index, comparison in enumerate(comparisons, 1):
        label = f"version_comparisons[{index}]"
        if not isinstance(comparison, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        cid = str(comparison.get("id") or "")
        if not cid:
            errors.append(f"{label}: id 必填")
        elif cid in seen_comparison_ids:
            errors.append(f"{label}: id {cid!r} 重复")
        else:
            seen_comparison_ids.add(cid)
        for field in ("family", "from_version", "to_version"):
            if not comparison.get(field):
                errors.append(f"{label}: {field} 必填")
        _check_source_refs(source_ids, comparison.get("source_ids"), f"{label}.source_ids", errors)
        metrics = comparison.get("metrics")
        if not isinstance(metrics, list) or not metrics:
            errors.append(f"{label}.metrics 至少需要一项")
            metrics = []
        for m_index, metric in enumerate(metrics, 1):
            m_label = f"{label}.metrics[{m_index}]"
            if not isinstance(metric, dict):
                errors.append(f"{m_label}: 必须是对象")
                continue
            if not metric.get("name"):
                errors.append(f"{m_label}: name 必填")
            if not metric.get("unit"):
                errors.append(f"{m_label}: unit 必填")
            if not _number_ok(metric.get("previous"), allow_none=False):
                errors.append(f"{m_label}: previous 必须是数字")
            if not _number_ok(metric.get("current"), allow_none=False):
                errors.append(f"{m_label}: current 必须是数字")
            if "higher_is_better" in metric and not isinstance(
                metric.get("higher_is_better"), bool
            ):
                warnings.append(f"{m_label}: higher_is_better 应为布尔值")

    # -------------------------------------------------------------- agent updates
    agents = data.get("agent_updates")
    if not isinstance(agents, list):
        errors.append("data.agent_updates 必须是数组")
        agents = []
    seen_agents: set[str] = set()
    for index, agent in enumerate(agents, 1):
        label = f"agent_updates[{index}]"
        if not isinstance(agent, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        aid = str(agent.get("id") or "")
        if not aid:
            errors.append(f"{label}: id 必填")
        elif aid in seen_agents:
            errors.append(f"{label}: id {aid!r} 重复")
        else:
            seen_agents.add(aid)
        for field in ("name", "vendor", "summary"):
            if not agent.get(field):
                errors.append(f"{label}: {field} 必填")
        if agent.get("released_at") and not _date_value(agent.get("released_at")):
            errors.append(f"{label}: released_at 不是有效日期")
        if isinstance(agent.get("source_ids"), list) and agent.get("source_ids"):
            _check_source_refs(source_ids, agent.get("source_ids"), f"{label}.source_ids", errors)
        else:
            errors.append(f"{label}: source_ids 必填，且至少一个")

    # -------------------------------------------------------------- agent matrix
    matrix = data.get("agent_matrix")
    if matrix is not None:
        if not isinstance(matrix, dict):
            errors.append("data.agent_matrix 必须是对象或省略")
        else:
            features = matrix.get("features") or []
            matrix_agents = matrix.get("agents") or []
            if not isinstance(features, list) or len(features) < 2:
                warnings.append("agent_matrix.features 少于两项，能力矩阵可能信息不足")
            if not isinstance(matrix_agents, list) or len(matrix_agents) < 2:
                warnings.append("agent_matrix.agents 少于两项，能力矩阵可能信息不足")
            feature_ids: set[str] = set()
            for f_index, feature in enumerate(features if isinstance(features, list) else [], 1):
                if not isinstance(feature, dict) or not feature.get("id") or not feature.get("label"):
                    errors.append(f"agent_matrix.features[{f_index}]: id 与 label 必填")
                    continue
                fid = str(feature["id"])
                if fid in feature_ids:
                    errors.append(f"agent_matrix.features[{f_index}]: id {fid!r} 重复")
                feature_ids.add(fid)
            for a_index, agent in enumerate(matrix_agents if isinstance(matrix_agents, list) else [], 1):
                a_label = f"agent_matrix.agents[{a_index}]"
                if not isinstance(agent, dict) or not agent.get("name"):
                    errors.append(f"{a_label}: name 必填")
                    continue
                if not agent.get("vendor"):
                    warnings.append(f"{a_label}: 建议填写 vendor")
                values = agent.get("values") or {}
                if not isinstance(values, dict):
                    errors.append(f"{a_label}.values 必须是对象")
                    continue
                for fid in feature_ids:
                    value = values.get(fid, 0)
                    if value is None:
                        continue
                    if not _is_number(value) or int(value) != value or not 0 <= int(value) <= 2:
                        errors.append(f"{a_label}.values.{fid}: 只能是 0、1、2")
                if agent.get("source_ids"):
                    _check_source_refs(source_ids, agent.get("source_ids"), f"{a_label}.source_ids", errors)

    # ---------------------------------------------------------------- community
    community = data.get("community")
    if not isinstance(community, dict):
        errors.append("data.community 必须是对象")
        community = {}
    items = community.get("items")
    if not isinstance(items, list):
        errors.append("data.community.items 必须是数组")
        items = []
    seen_item_urls: set[str] = set()
    seen_item_ids: set[str] = set()
    platforms_in_use: Counter[str] = Counter()
    per_platform: Counter[str] = Counter()
    configured_platforms = {p.casefold() for p in platform_order(config)}
    for index, item in enumerate(items, 1):
        label = f"community.items[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        item_id = str(item.get("id") or "")
        if item_id and item_id in seen_item_ids:
            errors.append(f"{label}: id {item_id!r} 重复")
        elif item_id:
            seen_item_ids.add(item_id)
        for field in ("platform", "title", "url", "published_at", "sentiment", "summary"):
            if not item.get(field):
                errors.append(f"{label}: {field} 必填")
        if item.get("sentiment") and item.get("sentiment") not in SENTIMENT_LABELS:
            errors.append(f"{label}: sentiment 只能是 positive/mixed/neutral/negative")
        if item.get("url") and not _url_ok(item.get("url")):
            errors.append(f"{label}: url 必须是 http(s) 链接")
        if item.get("published_at") and not _date_value(item.get("published_at")):
            errors.append(f"{label}: published_at 不是有效日期")
        published = _date_value(item.get("published_at"))
        if published and report_date and (published - report_date).days > 1:
            warnings.append(f"{label}: published_at={published} 晚于报告日期 {report_date}")
        if not item.get("retrieved_at"):
            warnings.append(f"{label}: 缺少 retrieved_at，将视为当天检索")
        if "confidence" in item and not (
            _is_number(item.get("confidence")) and 0 <= float(item.get("confidence")) <= 1
        ):
            errors.append(f"{label}: confidence 必须在 0–1 之间")
        engagement = item.get("engagement")
        if engagement is not None:
            if not isinstance(engagement, dict):
                errors.append(f"{label}.engagement 必须是对象")
            else:
                for key, value in engagement.items():
                    if value is not None and not _number_ok(value, minimum=0):
                        errors.append(f"{label}.engagement.{key}: 必须是非负数字或 null")
        platform = str(item.get("platform") or "")
        if platform:
            platforms_in_use[platform] += 1
            per_platform[platform.casefold()] += 1
            if platform.casefold() not in configured_platforms:
                warnings.append(f"{label}: 平台 {platform!r} 不在配置的平台清单中")
        if item.get("url"):
            url = str(item["url"]).strip()
            if url in seen_item_urls:
                warnings.append(f"{label}: 与前面的社区条目重复 URL：{url}")
            seen_item_urls.add(url)
        if not item.get("quote"):
            warnings.append(f"{label}: 缺少 quote；评价摘要仍会保留，但可追溯性较弱")

    if str(data.get("scope") or "") != "models":
        missing_platforms = [
            platform
            for platform in platform_order(config)
            if per_platform.get(platform.casefold(), 0) == 0
        ]
        low_sample_platforms = [
            f"{platform}（{per_platform[platform.casefold()]} 条）"
            for platform in platform_order(config)
            if 0 < per_platform.get(platform.casefold(), 0) < 3
        ]
        if missing_platforms:
            warnings.append(
                "配置的平台本期没有任何条目（coverage gap）：" + "、".join(missing_platforms)
            )
        if low_sample_platforms:
            warnings.append(
                "以下平台本期样本量小于 3，解读需谨慎：" + "、".join(low_sample_platforms)
            )

    # ----------------------------------------------------------------- highlights
    highlights = data.get("highlights")
    if not isinstance(highlights, list) or not highlights:
        warnings.append("没有 highlights；Word 与网页的摘要区会比较空")
    else:
        for index, highlight in enumerate(highlights, 1):
            label = f"highlights[{index}]"
            if not isinstance(highlight, dict):
                errors.append(f"{label}: 必须是对象")
                continue
            if not highlight.get("title"):
                errors.append(f"{label}: title 必填")
            if not highlight.get("detail"):
                errors.append(f"{label}: detail 必填")
            _check_source_refs(source_ids, highlight.get("source_ids"), f"{label}.source_ids", errors)

    if not data.get("models") and not data.get("agent_updates") and not items:
        warnings.append("本期没有模型、Agent 或社区条目，将生成空报告")

    warnings_payload = data.get("warnings")
    if warnings_payload is not None and not isinstance(warnings_payload, list):
        warnings.append("data.warnings 应为字符串数组")

    # A compact, deterministic report of the validation result.
    summary = {
        "models": len(models),
        "benchmarks": sum(
            len(m.get("benchmarks", []))
            for m in models
            if isinstance(m, dict) and isinstance(m.get("benchmarks"), list)
        ),
        "version_comparisons": len(comparisons),
        "agent_updates": len(agents),
        "community_items": len(items),
        "platforms_with_items": len(platforms_in_use),
        "sources": len(sources_payload),
    }
    warnings = list(dict.fromkeys(warnings))
    return errors, warnings


def format_validation(
    data: dict[str, Any],
    errors: list[str],
    warnings: list[str],
    *,
    max_items: int = 30,
) -> str:
    summary = {
        "models": len(data.get("models") or []),
        "agent_updates": len(data.get("agent_updates") or []),
        "community_items": len(data.get("community", {}).get("items") or []),
        "sources": len(data.get("sources") or []),
    }
    lines: list[str] = []
    if errors:
        lines.append(
            f"校验失败：{summary['models']} 个模型，{summary['agent_updates']} 条 Agent 动态，"
            f"{summary['community_items']} 条社区评价，{summary['sources']} 个来源。"
        )
    else:
        lines.append(
            f"校验通过：{summary['models']} 个模型，{summary['agent_updates']} 条 Agent 动态，"
            f"{summary['community_items']} 条社区评价，{summary['sources']} 个来源。"
        )
    for message in errors[:max_items]:
        lines.append(f"  错误：{message}")
    if len(errors) > max_items:
        lines.append(f"  …… 其余 {len(errors) - max_items} 个错误未显示")
    for message in warnings[:max_items]:
        lines.append(f"  提示：{message}")
    if len(warnings) > max_items:
        lines.append(f"  …… 其余 {len(warnings) - max_items} 个提示未显示")
    return "\n".join(lines)
