# Data schema

The source of truth is `data/<date>.json`. The full working example is `examples/sample_data.json`; use it as the template. The validator in `scripts/validate_data.py` is authoritative when this document and the example disagree.

## Top level

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `date` | `YYYY-MM-DD` | yes | Report date in `config.timezone`. Must equal `--date`. |
| `demo` | boolean | no | `true` marks fictional or illustrative data. Avoid publishing demo data as real news. |
| `window` | object | no | `{ "from": "YYYY-MM-DD", "to": "YYYY-MM-DD" }` collection window. |
| `highlights` | array | recommended | 3–5 items. Each has `title`, `detail`, optional `why_it_matters`, `kind`, `source_ids`. |
| `sources` | array | yes | Non-empty. Official, independent, media and research sources. |
| `models` | array | yes (may be empty) | Model releases and/or current versions used for comparison. |
| `version_comparisons` | array | yes (may be empty) | Explicit same-family version pairs. |
| `agent_updates` | array | yes (may be empty) | Agent product / framework / platform changes. |
| `agent_matrix` | object | no | Product capability matrix. |
| `community` | object | yes | `{ "items": [...] }` for platform reviews. |
| `methodology` | object / array / string | no | Notes shown near the sources. |
| `warnings` | array of strings | no | Limitations, coverage gaps, demo notice. |
| `generated_at` | ISO timestamp | no | Filled by the build if missing. |

`kind` in a highlight is one of `model`, `agent`, `benchmark`, `community`, `policy`, `other`.

## Sources

```json
{
  "id": "S1",
  "title": "Release notes",
  "publisher": "Vendor",
  "url": "https://example.com/release",
  "published_at": "2026-12-27",
  "retrieved_at": "2026-12-28",
  "source_type": "official",
  "lang": "en",
  "notes": "Optional"
}
```

- `id`: unique, usually `S1`, `S2`, …; every reference must exist.
- `source_type`: `official`, `independent`, `media`, `research`, or `community`.
- `url`: `http`/`https`. Use the primary link, not a search result.
- `published_at`: a real date (or ISO timestamp). Do not use the access date.
- `lang`: `zh`, `en`, etc.
- Use one source for one distinct page. Do not point multiple model claims at an unrelated home page.

## Models

```json
{
  "id": "model-v2",
  "name": "Model V2",
  "vendor": "Vendor",
  "region": "cn",
  "release_date": "2026-12-27",
  "is_new": true,
  "access": "api",
  "summary": "One or two sentences on what changed.",
  "source_ids": ["S1", "S2"],
  "specs": {
    "context_tokens": 1000000,
    "max_output_tokens": 64000,
    "input_price_usd_per_m": 1.2,
    "output_price_usd_per_m": 6.0,
    "multimodal": ["text", "image"],
    "open_weights": false,
    "tool_use": true,
    "reasoning": true
  },
  "benchmarks": [
    {
      "name": "SWE-bench Verified",
      "score": 78.2,
      "unit": "%",
      "source_id": "S2",
      "source_type": "independent",
      "setting": "agentic"
    }
  ],
  "changes": [
    {"metric": "上下文窗口", "from": "512K", "to": "1M"}
  ]
}
```

- `region`: `cn`, `international`, or `other`.
- `access`: `open_weights`, `open_source`, `api`, `closed`, `enterprise`, or `unknown`.
- `specs.*_price_usd_per_m`: USD per **one million tokens**. Use current public list prices. Note cache/batch pricing in `warnings` or summary. If a provider bills in another currency, convert and state the conversion; otherwise use `null`.
- `context_tokens`: advertised context length in tokens. Prefer exact numbers.
- `benchmarks`: `score` is numeric; `unit` is required. Use `%` for percentages. `setting` should say `agentic`, `no tools`, `pass@1`, harness details, etc. `source_type` can be supplied per benchmark or inherited from the source.
- `changes`: strings are fine; use for quick version deltas.
- Add the previous version to `models` as well when you need it for a version comparison chart; set `"is_new": false`. This is not mandatory, but it lets the cross-model benchmark chart show both.

## Version comparisons

```json
{
  "id": "model-v1-to-v2",
  "family": "Model",
  "from_version": "Model V1",
  "to_version": "Model V2",
  "released_at": "2026-12-27",
  "source_ids": ["S1", "S2"],
  "insight": "What the comparison means.",
  "metrics": [
    {"name": "上下文窗口", "previous": 512000, "current": 1000000, "unit": "tokens", "higher_is_better": true},
    {"name": "输入价格", "previous": 0.9, "current": 1.2, "unit": "USD/M", "higher_is_better": false}
  ]
}
```

- Use 2–4 metrics so the comparison reads clearly. The renderer shows at most four.
- Both values must be numeric. If a metric is not disclosed, omit it rather than using zero.
- Price metrics use `higher_is_better: false`.
- Only compare metrics that are genuinely comparable. State version/harness differences in `insight` or `warnings`.

## Agent updates

```json
{
  "id": "agent-product-update",
  "name": "Agent Product",
  "vendor": "Vendor",
  "category": "coding_agent",
  "released_at": "2026-12-27",
  "is_new": true,
  "summary": "What changed.",
  "highlights": ["Capability A", "Capability B"],
  "source_ids": ["S7"]
}
```

Categories: `coding_agent`, `computer_use`, `browser_agent`, `agent_platform`, `assistant`, `workflow`, `research`, `other`.

## Agent matrix (optional)

```json
{
  "features": [{"id": "coding", "label": "代码开发"}],
  "agents": [
    {
      "name": "Agent Product",
      "vendor": "Vendor",
      "is_new": true,
      "source_ids": ["S7"],
      "values": {"coding": 2, "browser": 1, "desktop": 0}
    }
  ]
}
```

Scale: `0` = not available or not disclosed, `1` = available, `2` = strong/native. This is a product-level assessment based on public documentation and demos, not a benchmark. Write the same rubric in `methodology`. Missing feature keys are treated as 0. Omit the whole matrix if the evidence is too thin.

## Community items

```json
{
  "id": "platform-item-1",
  "platform": "YouTube",
  "title": "Review title",
  "creator": "Channel name",
  "url": "https://youtube.com/watch?v=...",
  "published_at": "2026-12-27",
  "retrieved_at": "2026-12-28",
  "sentiment": "positive",
  "confidence": 0.82,
  "summary": "One-paragraph summary.",
  "quote": "A short, relevant quotation.",
  "engagement": {"views": 128000, "likes": 6400, "comments": 420},
  "model_ids": ["model-v2"]
}
```

- `platform` must be one of the configured values: YouTube, Bilibili, Reddit, Hacker News, X, 知乎, 小红书, 抖音 (or whatever `config.json` declares).
- `sentiment`: `positive`, `mixed`, `neutral`, `negative`.
- `confidence`: 0–1. Use it to express how directly the accessible content supports the classification.
- `quote`: optional, short, and meaningful. Do not use a long excerpt. If you cannot see enough content, prefer a summary and lower confidence.
- `engagement`: only counters you actually saw. Use `null` or omit unknown values. Counters are not comparable across platforms and dates.
- `published_at`: the item's publication date, not the report date.
- `retrieved_at`: when you accessed it.

## Highlights

Each highlight should be a real conclusion, not a generic label. Example:

```json
{
  "title": "New version doubles context but raises input price",
  "detail": "V1 had 512K context at $0.90/M; V2 reports 1M at $1.20/M.",
  "why_it_matters": "Cost per task may rise even if the benchmark score improves.",
  "kind": "model",
  "source_ids": ["S1", "S2"]
}
```

Every highlight needs at least one source id. Do not present an opinion as a fact unless it is clearly marked as analysis.

## Validation behavior

The validator reports errors for missing required fields, broken source references, malformed dates, duplicate ids, invalid sentiment, out-of-range percentages and missing source ids. Warnings cover small platform samples, missing benchmark `setting`, duplicate URLs, missing `retrieved_at`, and unusual dates. Fix errors; justify or accept warnings in the report.
