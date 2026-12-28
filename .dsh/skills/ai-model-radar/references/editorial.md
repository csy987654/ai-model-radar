# Editorial rubric

Use this when turning pages and videos into structured claims. The goal is repeatable, auditable judgment, not false precision.

## Sentiment labels

Classify the **article, video, post or thread as a whole**, not just the title.

| Label | Use when | Examples |
| --- | --- | --- |
| `positive` | Clear net endorsement or strong evidence of usefulness; major caveats are secondary. | “Works well in our tests; I would use it again.” |
| `negative` | Clear net rejection, a serious unresolved failure, or a warning against use. | “Not usable for production because…” |
| `mixed` | Both a real benefit and a real limitation are central; reasonable readers could land on either side. | “Best coding quality, but too expensive for our workload.” |
| `neutral` | Mostly descriptive, comparative without a verdict, or not enough evaluation. | A launch clip listing features. |

Rules:

- Judge the **evaluation**, not the model itself. A negative review of a price increase is negative for the release even if the model is good.
- A title can mislead. If the accessible text is mostly factual, use `neutral`.
- “Benchmark is strong” + “price is high” with no clear verdict is usually `mixed`.
- Do not count comments as independent items unless the comment itself is the evaluation; otherwise treat the whole thread as one item.
- Use `confidence` for how directly you could assess content:
  - `0.85–1.00`: full article/video/thread, explicit verdict, enough context.
  - `0.65–0.84`: clear title/description/summary plus some content or strong multiple signals.
  - `0.45–0.64`: public snippet, metadata, short post, or limited visible content.
  - Below `0.45`: do not use unless coverage is explicitly weak and marked.
- Do not overstate representativeness. Add a warning when every platform has only 1–2 items or when login walls hid the content.

## Sample and platform handling

- Keep the sample count visible in the summary and the Word report.
- Use 3–8 items per platform when available. If fewer than 3 exist, include them, but flag the sample size.
- Avoid double-counting mirrored content on multiple platforms. If the same creator cross-posts, prefer the original and note it.
- Engagement counters differ: YouTube views vs. Bilibili plays vs. Reddit upvotes vs. X likes. Do not create a single cross-platform ranking from them.
- Record `retrieved_at`; engagement can change after publication.

## Benchmark comparability

Before putting a score in the same chart, ask:

1. Is this the **same benchmark and version**?
2. Same **scaffold/harness** (tools, retries, pass@k, sampling, time limit)?
3. Same **model version** and provider serving configuration?
4. Vendor-reported or independent?

If any answer differs, keep the rows but label the setting. If the raw scores are not comparable, do not average them and do not declare a winner. Prefer a “not directly comparable” warning over a misleading chart.

- `SWE-bench` and `SWE-bench Verified` are different; do not merge them.
- Agent harnesses change results dramatically. Prefer evaluations that publish the scaffold and date.
- Vendor self-reported scores are useful release evidence but not independent validation. Mark them `source_type: official`.
- Independent leaderboards can also have issues (contamination, selective submission, different prompts). Check their methodology pages.
- For percentage units, use 0–100. Do not convert a 0–1 score silently.
- If a benchmark is missing, omit it. Never put 0 for missing.

## Prices and context

- Record input and output price separately, in USD per one million tokens, with the public list-price date implied by the source.
- Cache pricing, batch pricing, long-context tiers, free tiers, and regional taxes can change the effective cost. Mention material exceptions; do not blend them into a single “price” without a note.
- Advertised context length is not the same as effective long-context performance. Use `context_tokens` for the advertised number and mention evaluation context limits in the summary/warnings.
- Output tokens are often more expensive; comparisons that only show input price may mislead. The scorecard stores both; charts currently use input price, so the report must label it.

## Agent capability matrix

The 0–2 scale is a **product assessment**, not a benchmark:

- `0`: not offered, not documented, or unknown.
- `1`: available and usable, with normal limitations.
- `2`: a first-class, native capability that the vendor actively documents and demonstrates.

Base it on official product docs, changelogs and demos. If a capability is only a third-party integration, do not mark it 2 unless the vendor documents first-class support. State the source and note that assessments are provisional. Avoid turning the matrix into a ranking when the evidence is thin.

## Version comparisons

- Compare same-family versions and similar metrics. Mention if a benchmark changed version or harness between releases.
- Price is inverse: `higher_is_better` must be false.
- A 100% score increase might be a large gain or a low baseline effect; show the raw values and percentage change. Do not infer causality or “more efficient” without cost/quality trade-off data.
- Context window and benchmark improvements often come with higher prices; include both sides.

## Fact-checking checklists

- [ ] Each numeric claim has a `source_id`.
- [ ] `published_at` is the source date, not the access date.
- [ ] Model name includes version/variant so rows cannot be confused.
- [ ] Prices, units and context are attached to the right model.
- [ ] Vendor vs. independent labels are present.
- [ ] Community entries link to the exact item, not a home page.
- [ ] Short quotes are clearly marked and do not exceed the length guidance.
- [ ] A missing platform or login wall is disclosed.
- [ ] Demo or placeholder data is flagged `demo: true` and never mixed with real data.
- [ ] The report's conclusion is supported by the data in the same report.

## Language and style

Use concise Chinese in the report. Keep model and benchmark names in their original spelling. Translate roles, not proper names. Use “未披露” rather than “0” for missing values. Distinguish “发布”“支持”“宣称”“独立评测” and “社区观点” in the text so readers can see the evidence type.
