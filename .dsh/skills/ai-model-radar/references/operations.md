# Operations, credentials and scheduling

## First manual run

From the repository root:

```powershell
& $PY ".dsh\skills\ai-model-radar\scripts\radar.py" run --date 2026-12-29
```

This validates `data/2026-12-29.json`, generates the dashboard charts + 2-page Word + Pages content, and copies the Word file to the desktop. Add `--publish` only when GitHub credentials are ready:

```powershell
& $PY ".dsh\skills\ai-model-radar\scripts\radar.py" run --date 2026-12-29 --publish
```

If publishing fails, the local report is already complete. You can retry without rebuilding:

```powershell
& $PY ".dsh\skills\ai-model-radar\scripts\radar.py" publish
```

## Where the Word file goes

- Source of truth (dashboard mode): `reports/<date>/最新模型能力对比-<date>.docx`
- Desktop copy: `Desktop/最新模型能力对比-<date>.docx`
- Convenience alias: `Desktop/最新模型能力对比-最新.docx`
- Full-mode source: `reports/<date>/AI模型与Agent日报-<date>.docx`
- Override `desktop.dir` in `config.json` if the desktop is redirected (for example to OneDrive). Set `desktop.enabled` to `false` to skip the copy.

The path is resolved with the current Windows user profile; if the desktop is in OneDrive, set the full path explicitly.

## GitHub token

The repository never stores a token. The publisher reads it from, in order:

1. the environment variable named by `github.token_env` (default `GITHUB_TOKEN`);
2. `GITHUB_TOKEN`;
3. `GH_TOKEN`;
4. Git Credential Manager (`git credential fill`), with interactive prompts disabled.

For the first setup, the simplest path is a classic GitHub personal access token with the `repo` scope. It must be able to create repositories, push contents and enable Pages. A fine-grained token needs repository **Contents: Read and write**, **Administration: Read and write** (for creating the repository and Pages) and **Pages: Read and write**, plus read access to metadata. GitHub's UI wording and availability can change; use a classic `repo` token if you are unsure.

Set it in the environment that launches DSH (not only in a temporary shell), or authenticate through Git Credential Manager:

```powershell
git credential-manager github login
git credential fill
```

Enter `protocol=https` and `host=github.com` at the latter prompts to verify a credential comes back. Never paste a token into a chat message, commit, issue, `config.json` or script. If a token is accidentally exposed, revoke it immediately and create a new one.

The publisher:

- reads `/user` to discover the login and use it for git commits;
- creates `github.owner/github.repo` when `auto_create: true` and the repo is missing;
- uses the repository's `main` branch by default;
- pushes without force;
- enables GitHub Pages from the `docs/` directory when `pages: true`;
- scans for obvious GitHub token patterns before pushing and aborts if found.

## Repository naming

`github.repo` defaults to `ai-model-radar`. If `github.owner` is blank, the authenticated GitHub user is used. `visibility` controls a newly created repository (`public` by default). After the first successful publish, the GitHub Pages URL is approximately:

```text
https://<owner>.github.io/ai-model-radar/
```

GitHub Pages can take a minute or two to propagate after the first enablement. If the URL 404s immediately, check the Actions/Pages tab and wait before retrying.

## Daily scheduling (later)

The current setup is manual by design. When you want unattended runs, verify the DSH CLI first:

```powershell
dsh --profile headless "Use ai-model-radar: produce today's report and publish it."
```

The process must run from this repository root, with its own provider credentials available, and must not require interactive approval. For Windows Task Scheduler, use the **working directory** `<repo>` and a command equivalent to:

```text
dsh --profile headless "使用 ai-model-radar skill 生成今日 AI 模型与 Agent 日报，生成 Word 到桌面并发布到 GitHub 仓库。"
```

Only create the task after a successful manual headless run. If the installed DSH app does not expose a `dsh` command, install/configure the CLI or trigger the skill from an interactive DSH session instead. Do not silently replace the task with a script that fakes agent research.

A GitHub Actions alternative can generate the site in the cloud, but it cannot write to this Windows desktop. A local scheduled task (DSH headless) is the simple way to satisfy both the desktop Word and GitHub requirements. If you later add Actions, keep the two paths from overwriting each other.

## Project discovery

The scripts locate the project root by looking for `config.json` plus `.dsh/skills/ai-model-radar`, starting from the working directory and its parents. They also check:

- `AI_MODEL_RADAR_HOME` / `AI_RADAR_HOME` environment variables;
- `~/.ai-model-radar.json` with `{"project_root": "D:/path/to/repo"}`;
- common home-directory names.

If a session runs from a different directory and cannot find the repo, pass `--config <repo>/config.json` explicitly. Do not guess a different repository: writing a daily report into the wrong project is worse than failing.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `ModuleNotFoundError: docx` or `PIL` | Use the Python returned by `load_workspace_dependencies`; it bundles `python-docx` and Pillow. |
| `validation failed` | Read the error lines; fix `data/<date>.json`. Common causes are broken `source_id`, missing `release_date`, wrong `date`, and percent scores outside 0–100. |
| No benchmark chart | No model has usable benchmark scores, or units/names do not group. Check `models[].benchmarks`. |
| No price chart | Need at least two models with `context_tokens` and `input_price_usd_per_m`. |
| No sentiment chart | `community.items` is empty or has no recognized sentiment. |
| `git push` rejected | The publisher fetches and rebases automatically; if it stops, resolve the conflict in the repo and rerun `publish`. Never force push a daily report. |
| GitHub API 404 | Wrong owner/repo, insufficient token scope, or the repo is private and the token cannot see it. |
| GitHub API 403 | Token lacks repository administration or Pages rights. |
| Pages returns 404 right after creation | Wait for propagation; confirm Pages source is the `main` branch and `/docs`. |
| Word not on desktop | Check `config.json` → `desktop.enabled`/`dir`; the script prints the resolved path. |
| `create repository` fails for an organization | The token must have organization repository-create permission; or set `github.owner` to the authenticated user. |

## Updating the report after a fix

1. Edit `data/<date>.json` (or rerun research).
2. Run `validate`.
3. Run `build` / `run`.
4. Verify.
5. Run `publish` if needed.

Keep historical data files. A daily report is a snapshot, but the archive is useful; do not delete old `data/` files just to clean the folder.
