#!/usr/bin/env python3
"""Command line entry point for the AI Model Radar skill.

Usage examples:
    python radar.py validate --date 2026-12-28
    python radar.py build --date 2026-12-28 --desktop
    python radar.py publish
    python radar.py run --date 2026-12-28 --publish
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

from common import (
    RadarError,
    configure_stdio,
    copy_to_desktop,
    enrich_data,
    find_project_root,
    load_config,
    now_local,
    parse_date,
    path_from_config,
    project_root,
    read_json,
    write_json,
)
from validate_data import format_validation, validate_data

configure_stdio()

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-model-radar",
        description="生成 AI 模型与 Agent 日报：校验数据、图表、Word、GitHub Pages、发布。",
    )
    parser.add_argument("--config", help="config.json 路径；省略时自动查找项目根目录")
    subparsers = parser.add_subparsers(dest="command", required=True)

    locate_parser = subparsers.add_parser("locate", help="显示项目根目录与配置路径")
    locate_parser.add_argument("--config", help="config.json 路径")

    validate_parser = subparsers.add_parser("validate", help="校验 data/<date>.json")
    validate_parser.add_argument("--config", help="config.json 路径")
    validate_parser.add_argument("--date", help="报告日期 YYYY-MM-DD")
    validate_parser.add_argument("--data", help="数据 JSON 路径（默认 data/<date>.json）")

    build_parser = subparsers.add_parser("build", help="生成图表、Word 与 GitHub Pages")
    build_parser.add_argument("--config", help="config.json 路径")
    build_parser.add_argument("--date", help="报告日期 YYYY-MM-DD")
    build_parser.add_argument("--data", help="数据 JSON 路径（默认 data/<date>.json）")
    build_parser.add_argument("--no-desktop", action="store_true", help="不复制 Word 到桌面")

    publish_parser = subparsers.add_parser("publish", help="推送当前仓库到 GitHub 并启用 Pages")
    publish_parser.add_argument("--config", help="config.json 路径")

    run_parser = subparsers.add_parser("run", help="build + 桌面 + 可选发布")
    run_parser.add_argument("--config", help="config.json 路径")
    run_parser.add_argument("--date", help="报告日期 YYYY-MM-DD")
    run_parser.add_argument("--data", help="数据 JSON 路径（默认 data/<date>.json）")
    run_parser.add_argument("--no-desktop", action="store_true", help="不复制 Word 到桌面")
    run_parser.add_argument("--publish", action="store_true", help="构建后推送到 GitHub")

    verify_parser = subparsers.add_parser("verify", help="检查本地产物是否齐全")
    verify_parser.add_argument("--config", help="config.json 路径")
    verify_parser.add_argument("--date", help="报告日期 YYYY-MM-DD")

    return parser


def _config(args: argparse.Namespace) -> dict[str, Any]:
    return load_config(getattr(args, "config", None))


def _date(args: argparse.Namespace, config: dict[str, Any]) -> str:
    return parse_date(getattr(args, "date", None), config)


def _data_path(args: argparse.Namespace, config: dict[str, Any], date: str) -> Path:
    if getattr(args, "data", None):
        return Path(args.data).expanduser().resolve()
    return path_from_config(config, "data") / f"{date}.json"


def _dedupe(values: list[str]) -> list[str]:
    return list(dict.fromkeys(str(value) for value in values if str(value).strip()))


def _load_for_build(
    args: argparse.Namespace,
    config: dict[str, Any],
    date: str,
) -> tuple[Path, dict[str, Any], list[str]]:
    path = _data_path(args, config, date)
    data = read_json(path)
    if not isinstance(data, dict):
        raise RadarError(f"数据文件顶层必须是对象：{path}")
    if not data.get("date"):
        data["date"] = date
    errors, warnings = validate_data(data, config, expected_date=date)
    print(format_validation(data, errors, warnings))
    if errors:
        raise RadarError("数据校验失败，未生成任何文件。请先修正错误。")
    return path, data, warnings


def _archive_entries(config: dict[str, Any], *, include_date: str | None = None) -> list[dict[str, Any]]:
    data_dir = path_from_config(config, "data")
    docs_dir = path_from_config(config, "docs")
    entries: list[dict[str, Any]] = []
    for file in sorted(data_dir.glob("????-??-??.json"), reverse=True):
        date = file.stem
        page = docs_dir / date / "index.html"
        if date != include_date and not page.is_file():
            continue
        try:
            payload = read_json(file)
        except RadarError:
            continue
        highlights = payload.get("highlights") or []
        title = ""
        if highlights and isinstance(highlights[0], dict):
            title = str(highlights[0].get("title") or "")
        entries.append({"date": date, "title": title or "日报"})
    entries.sort(key=lambda item: str(item.get("date")), reverse=True)
    return entries


def _build(
    config: dict[str, Any],
    date: str,
    data_path: Path,
    *,
    desktop: bool,
) -> dict[str, Any]:
    report_style = str(config.get("report_style") or "full").lower()
    if report_style == "dashboard":
        from dashboard_charts import make_dashboard_charts
        from dashboard_report import build_dashboard_word
        from dashboard_site import build_dashboard_site
    else:
        from charts import make_charts
        from site_builder import build_site
        from word_report import build_word

    raw = read_json(data_path)
    if not isinstance(raw, dict):
        raise RadarError(f"数据文件顶层必须是对象：{data_path}")
    if not raw.get("date"):
        raw["date"] = date
    errors, validation_warnings = validate_data(raw, config, expected_date=date)
    if errors:
        print(format_validation(raw, errors, validation_warnings))
        raise RadarError("数据校验失败，未生成任何文件。请先修正错误。")
    print(format_validation(raw, errors, validation_warnings))

    generated_at = now_local(config).isoformat(timespec="seconds")
    enriched = enrich_data(raw, config)
    enriched["generated_at"] = generated_at
    merged_warnings = _dedupe(
        list(raw.get("warnings") or []) + list(validation_warnings)
    )
    enriched["warnings"] = merged_warnings

    data_dir = path_from_config(config, "data")
    charts_dir = path_from_config(config, "charts") / date
    reports_dir = path_from_config(config, "reports") / date
    docs_dir = path_from_config(config, "docs")
    data_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    if report_style == "dashboard" and raw.get("dashboard"):
        charts = make_dashboard_charts(enriched, config, charts_dir, report_date=date)
        enriched["_charts"] = charts
        word_path = reports_dir / f"最新模型能力对比-{date}.docx"
        build_dashboard_word(
            enriched,
            out_path=word_path,
            charts=charts,
            charts_dir=charts_dir,
            config=config,
            warnings=validation_warnings,
        )
    else:
        report_style = "full"
        charts = make_charts(enriched, config, charts_dir, report_date=date)
        enriched["_charts"] = charts
        word_path = reports_dir / f"AI模型与Agent日报-{date}.docx"
        build_word(
            enriched,
            out_path=word_path,
            charts=charts,
            charts_dir=charts_dir,
            config=config,
            warnings=validation_warnings,
            generated_at=generated_at,
        )

    # Copy web assets. The dated HTML page and the root (latest) page share these.
    assets_date = docs_dir / "assets" / "charts" / date
    assets_date.mkdir(parents=True, exist_ok=True)
    for chart in charts:
        source = charts_dir / str(chart["filename"])
        shutil.copy2(source, assets_date / source.name)
    docs_reports = docs_dir / "reports" / date
    docs_reports.mkdir(parents=True, exist_ok=True)
    shutil.copy2(word_path, docs_reports / word_path.name)
    docs_data = docs_dir / "data"
    docs_data.mkdir(parents=True, exist_ok=True)
    shutil.copy2(data_path, docs_data / f"{date}.json")
    (docs_dir / ".nojekyll").write_text("", encoding="utf-8")

    # Keep a machine-readable manifest next to the local report.
    manifest = {
        "date": date,
        "generated_at": generated_at,
        "report_style": report_style,
        "report": str(word_path),
        "data": str(data_path),
        "charts": [chart.get("filename") for chart in charts],
        "warnings": merged_warnings,
        "demo": bool(raw.get("demo")),
    }
    write_json(reports_dir / "manifest.json", manifest)

    # Save the input enriched with the build timestamp. Derived fields remain in memory only.
    # The canonical data file is the one linked from the web page, even when --data
    # points at an example.
    canonical_data = data_dir / f"{date}.json"
    saved = dict(raw)
    saved["generated_at"] = generated_at
    write_json(canonical_data, saved)
    # The site link should show the same JSON that was just validated, plus generation time.
    shutil.copy2(canonical_data, docs_data / f"{date}.json")

    # Build dated page first so that the archive can include it.
    archive_for_page = _archive_entries(config, include_date=date)
    if report_style == "dashboard":
        build_dashboard_site(
            enriched,
            out_path=docs_dir / date / "index.html",
            prefix="../",
            config=config,
            archive=archive_for_page,
        )
        build_dashboard_site(
            enriched,
            out_path=docs_dir / "index.html",
            prefix="",
            config=config,
            archive=archive_for_page,
        )
    else:
        build_site(
            enriched,
            out_path=docs_dir / date / "index.html",
            prefix="../",
            is_latest=False,
            config=config,
            archive=archive_for_page,
        )
        build_site(
            enriched,
            out_path=docs_dir / "index.html",
            prefix="",
            is_latest=True,
            config=config,
            archive=archive_for_page,
        )
    write_json(docs_dir / "data" / "index.json", {"reports": archive_for_page})

    desktop_files: list[Path] = []
    if desktop and config.get("desktop", {}).get("enabled", True):
        default_alias = (
            "最新模型能力对比-最新.docx"
            if report_style == "dashboard"
            else "AI模型与Agent日报-最新.docx"
        )
        desktop_files = copy_to_desktop(
            word_path,
            config,
            alias=str(config.get("desktop", {}).get("latest_alias") or default_alias),
        )

    print(f"构建完成：{date}")
    print(f"  Word：{word_path}")
    for file in desktop_files:
        print(f"  桌面：{file}")
    print(f"  图表：{len(charts)} 张（{charts_dir}）")
    print(f"  网站：{docs_dir / 'index.html'}")
    if merged_warnings:
        print(f"  质量提示：{len(merged_warnings)} 条（见报告末尾）")
    return {
        "date": date,
        "word": str(word_path),
        "charts": charts,
        "desktop": [str(item) for item in desktop_files],
        "docs_index": str(docs_dir / "index.html"),
        "data": str(data_path),
        "warnings": merged_warnings,
        "generated_at": generated_at,
    }


def _cmd_locate(args: argparse.Namespace) -> int:
    try:
        root = find_project_root()
    except RadarError:
        if args.config:
            root = Path(args.config).expanduser().resolve().parent
        else:
            raise
    print(root)
    print(root / "config.json")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    config = _config(args)
    date = _date(args, config)
    path = _data_path(args, config, date)
    data = read_json(path)
    errors, warnings = validate_data(data, config, expected_date=date)
    print(format_validation(data, errors, warnings))
    return 1 if errors else 0


def _cmd_build(args: argparse.Namespace) -> int:
    config = _config(args)
    date = _date(args, config)
    path = _data_path(args, config, date)
    _build(config, date, path, desktop=not args.no_desktop)
    return 0


def _cmd_publish(args: argparse.Namespace) -> int:
    config = _config(args)
    from publish_github import publish_repository

    result = publish_repository(config)
    print("发布完成")
    print(f"  仓库：{result['url']}")
    print(f"  提交：{result['commit_url']}")
    if result.get("pages_url"):
        print(f"  Pages：{result['pages_url']}")
    if result.get("pages_error"):
        print(f"  Pages 提示：{result['pages_error']}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    config = _config(args)
    date = _date(args, config)
    path = _data_path(args, config, date)
    _build(config, date, path, desktop=not args.no_desktop)
    if args.publish:
        from publish_github import publish_repository

        try:
            result = publish_repository(config)
        except RadarError as exc:
            print(f"发布失败：{exc}")
            print("本地产物已经生成；修复凭据/权限后可只运行 publish 命令。")
            return 3
        print("发布完成")
        print(f"  仓库：{result['url']}")
        print(f"  提交：{result['commit_url']}")
        if result.get("pages_url"):
            print(f"  Pages：{result['pages_url']}")
        if result.get("pages_error"):
            print(f"  Pages 提示：{result['pages_error']}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    config = _config(args)
    date = _date(args, config)
    data_path = path_from_config(config, "data") / f"{date}.json"
    report_style = str(config.get("report_style") or "full").lower()
    report_name = (
        f"最新模型能力对比-{date}.docx"
        if report_style == "dashboard"
        else f"AI模型与Agent日报-{date}.docx"
    )
    report_path = path_from_config(config, "reports") / date / report_name
    charts_path = path_from_config(config, "charts") / date
    docs_index = path_from_config(config, "docs") / "index.html"
    dated_index = path_from_config(config, "docs") / date / "index.html"
    expected = [
        ("数据", data_path),
        ("报告", report_path),
        ("图表目录", charts_path),
        ("网站首页", docs_index),
        ("日期页面", dated_index),
    ]
    missing = [label for label, path in expected if not path.exists()]
    charts = sorted(charts_path.glob("*.png")) if charts_path.is_dir() else []
    print(f"日期：{date}")
    for label, path in expected:
        print(f"  {'OK' if path.exists() else '缺失'}  {label}：{path}")
    print(f"  图表：{len(charts)} 张")
    if missing:
        print("缺少：" + "、".join(missing))
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "locate":
            return _cmd_locate(args)
        if args.command == "validate":
            return _cmd_validate(args)
        if args.command == "build":
            return _cmd_build(args)
        if args.command == "publish":
            return _cmd_publish(args)
        if args.command == "run":
            return _cmd_run(args)
        if args.command == "verify":
            return _cmd_verify(args)
        raise RadarError(f"未知命令：{args.command}")
    except RadarError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("已取消。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
