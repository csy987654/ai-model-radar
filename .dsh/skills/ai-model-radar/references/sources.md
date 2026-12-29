# Sources and search patterns

Use this file when you need to discover what changed, not when you already know the answer. Prefer primary sources and open them before copying a number. Search snippets are leads, not evidence.

## Source hierarchy

1. **Official** (`source_type: official`): release notes, product pages, model cards, API pricing pages, changelogs, papers, official videos.
2. **Independent evaluation** (`independent`): benchmark leaderboards, reproducible evaluations, independent labs. Record version, date, tool harness, pass@k, and sampling settings.
3. **Media** (`media`): technology press used for context and cross-checking; do not let a headline override a primary number.
4. **Community** (`community`): YouTube, Bilibili, Reddit, Hacker News, X, 知乎, 小红书, 抖音. These are evaluations of perceived quality, not authoritative specifications.

If sources disagree, keep the discrepancy visible in `warnings` or in a note. Do not silently average.

## Current source entry points

Use menu/site search when a deep link has moved.

### Model providers

- OpenAI: <https://openai.com/news/> and <https://platform.openai.com/docs/models>
- Anthropic: <https://www.anthropic.com/news> and <https://docs.anthropic.com/en/docs/about-claude/models/overview>
- Google DeepMind: <https://deepmind.google/discover/blog/>; Gemini API changelog: <https://ai.google.dev/gemini-api/docs/changelog>
- Meta AI: <https://ai.meta.com/blog/>; Llama: <https://www.llama.com/>
- Mistral: <https://mistral.ai/news>
- xAI: <https://x.ai/news> and <https://docs.x.ai/docs/models>
- DeepSeek: <https://api-docs.deepseek.com/>; code and release notes: <https://github.com/deepseek-ai>
- Qwen / Alibaba: <https://qwen.ai/blog> and <https://qwenlm.github.io/blog/>
- Moonshot / Kimi: <https://www.moonshot.cn/> and <https://platform.moonshot.cn/docs/>
- Zhipu / GLM: <https://www.z.ai/> and <https://open.bigmodel.cn/dev/api>
- MiniMax: <https://www.minimax.io/news> and <https://platform.minimaxi.com/document/>
- ByteDance Seed / Doubao: <https://seed.bytedance.com/> and <https://www.volcengine.com/product/doubao>
- Baidu ERNIE: <https://yiyan.baidu.com/>; Tencent Hunyuan: <https://hunyuan.tencent.com/>
- Other providers worth checking when relevant: Microsoft AI, Cohere, AI21, Amazon Nova, Nvidia, Baichuan, 01.AI, StepFun, OpenBMB.

### Agents and agent infrastructure

- OpenAI: Codex / ChatGPT agent product pages and developer docs
- Anthropic: <https://www.anthropic.com/claude-code>
- Google: Jules, Gemini API agent docs, Project Mariner research pages
- Microsoft: AutoGen <https://github.com/microsoft/autogen>, Copilot Studio, Semantic Kernel
- GitHub Copilot changelog: <https://github.blog/changelog/label/copilot/>
- Cursor changelog: <https://cursor.com/changelog>
- Devin: <https://devin.ai/>; Manus: <https://manus.im/>
- OpenHands: <https://github.com/All-Hands-AI/OpenHands>
- Browser Use: <https://github.com/browser-use/browser-use>
- LangGraph: <https://github.com/langchain-ai/langgraph>; CrewAI: <https://github.com/crewAIInc/crewAI>
- OpenAI Agents SDK: <https://github.com/openai/openai-agents-python>
- Google Agent Development Kit: <https://github.com/google/adk-python>
- Model Context Protocol: <https://modelcontextprotocol.io/>

### Independent benchmarks and leaderboards

- Artificial Analysis: <https://artificialanalysis.ai/>
- LLM Stats (third-party capability indexes, benchmark and price comparisons): <https://llm-stats.com/>
- LMArena: <https://lmarena.ai/leaderboard>
- SWE-bench: <https://www.swebench.com/>
- Terminal-Bench: <https://www.tbench.ai/>
- LiveCodeBench: <https://livecodebench.github.io/>
- Aider Polyglot: <https://aider.chat/docs/leaderboards/>
- OSWorld: <https://os-world.github.io/>
- WebArena: <https://webarena.dev/>
- GAIA: <https://huggingface.co/datasets/gaia-benchmark/GAIA>
- τ-bench: <https://github.com/sierra-research/tau-bench>
- Epoch AI benchmarks: <https://epoch.ai/benchmarks>
- METR: <https://metr.org/>
- HELM: <https://crfm.stanford.edu/helm/>
- Scale SEAL: <https://scale.com/leaderboard>

For each benchmark, write the benchmark name, version, score, unit, source id and `setting`. Do not mix vendor-reported and independent numbers without labels.

### Media and translation

Use major technology outlets and Chinese technology media for context, not as the only basis for a numeric claim. Examples: The Verge, TechCrunch, Ars Technica, Reuters, 36Kr, 机器之心, 量子位, 新智元. Prefer the original announcement linked by the article.

## Platform collection

Prefer recent results (24–48 hours). When a platform has too little coverage, you may extend to seven days and keep the actual publication date. Label the extension in `warnings` if it affects comparability.

| Platform | Search surface | Notes |
| --- | --- | --- |
| YouTube | <https://www.youtube.com/results?search_query=...> | Reviews, hands-on tests, benchmark videos, comments. Use public title/description; do not copy transcripts. |
| Bilibili | <https://search.bilibili.com/all?keyword=...> | Search models and agents by Chinese name; capture creator, views and comments. |
| Reddit | <https://www.reddit.com/search/?q=...> | Check r/LocalLLaMA, r/OpenAI, r/ClaudeAI, r/singularity and relevant product subreddits. |
| Hacker News | <https://hn.algolia.com/?q=...> | Use the discussion thread as the unit; record the original link if the submission is a launch. |
| X | <https://x.com/search?q=...&f=live> | Login may be required. Do not bypass. Short posts need careful context; avoid attributing a general claim to a single reply. |
| 知乎 | <https://www.zhihu.com/search?type=content&q=...> | Prefer long answers and clearly dated model comparisons. |
| 小红书 | <https://www.xiaohongshu.com/search_result?keyword=...> | Often login- or region-gated. Record public snippets and reduce confidence. |
| 抖音 | <https://www.douyin.com/search/...> | Prefer video title/description, creator, date and visible engagement; short-video claims may lack methodology. |

Useful query patterns:

```text
site:youtube.com "model name" review
site:youtube.com "model name" benchmark after:2026-12-20
site:bilibili.com "模型名" 实测
site:reddit.com/r/LocalLLaMA "model name" OR "agent name"
site:news.ycombinator.com "model name"
site:x.com "model name" (test OR review OR benchmark)
site:zhihu.com "模型名" 如何评价
site:xiaohongshu.com "模型名" 体验
site:douyin.com "模型名" 测评
"model name" "release date" "context window" site:official-domain
```

For agent products, also search the official changelog and the changelog of the product that ecosystem depends on (for example, a coding agent's release notes). A community post is a lead; the official changelog is the release evidence.

## What to capture

- Model: exact name (including version), vendor, region, release date, access model, context/output limits, price and unit, key capability changes, benchmark source and setting.
- Agent: product name, vendor, category, update date, changed capability, availability/region, official link.
- Community item: platform, title, creator, date, URL, engagement counters that are actually visible, a short summary, a short quote if useful, and confidence.
- Version comparison: the family and two version labels, plus 2–6 metrics that both versions report. For prices, mark `higher_is_better: false`.
- Images: do not publish third-party artwork or screenshots unless rights are clear. The generated charts and public link titles are sufficient.

## Freshness and limits

- Dates on release pages, leaderboards and community posts can differ. Use the date of the actual update for the event; use the retrieval date for `retrieved_at`.
- Many leaderboards are updated asynchronously and may show scores for old versions. Verify the model version and the benchmark date.
- YouTube, X, 小红书 and 抖音 often require login or hide counters. If inaccessible, note the gap; do not impersonate a login or scrape private content.
- A video with high engagement is not a representative sample. Record counts and avoid population-level claims.
- Search results change over time. A daily report is a snapshot; keep the URL and retrieval date.
