"""Publish the radar repository to GitHub.

The module deliberately keeps credentials out of the repository and out of the
git remote URL. It uses a short-lived askpass helper (in the OS temp directory)
for ``git push`` and the GitHub REST API for repository creation and Pages.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

from common import RadarError, ensure_dir, project_root

API_ROOT = "https://api.github.com"
TOKEN_PATTERNS = [
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
]


class PublishError(RadarError):
    pass


def _command_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    if extra:
        env.update(extra)
    return env


def _run(
    args: list[str],
    *,
    cwd: Path,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        process = subprocess.run(
            args,
            cwd=str(cwd),
            env=_command_env(env),
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise PublishError(f"找不到命令：{args[0]}") from exc
    if check and process.returncode != 0:
        output = (process.stderr or process.stdout or "").strip()
        raise PublishError(f"命令失败：{' '.join(args)}\n{output[-2000:]}")
    return process


def _http_json(
    method: str,
    url: str,
    token: str,
    *,
    payload: dict[str, Any] | None = None,
    tolerate: tuple[int, ...] = (),
) -> tuple[int, Any]:
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ai-model-radar",
    }
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw).get("message", raw)
        except ValueError:
            detail = raw
        if exc.code in tolerate:
            return exc.code, detail
        raise PublishError(f"GitHub API {method} {url} 失败（{exc.code}）：{detail}") from exc
    except urllib.error.URLError as exc:
        raise PublishError(f"无法访问 GitHub API：{exc.reason}") from exc


def _token_from_git_credential() -> str | None:
    if not shutil.which("git"):
        return None
    try:
        process = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=_command_env(),
            timeout=12,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if process.returncode != 0:
        return None
    for line in process.stdout.splitlines():
        if line.startswith("password="):
            token = line.split("=", 1)[1].strip()
            if token:
                return token
    return None


def find_token(config: dict[str, Any]) -> str:
    github = config.get("github") or {}
    env_name = str(github.get("token_env") or "GITHUB_TOKEN")
    for name in (env_name, "GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(name)
        if value:
            return value.strip()
    token = _token_from_git_credential()
    if token:
        return token
    raise PublishError(
        "没有找到 GitHub 凭据。请先设置环境变量 GITHUB_TOKEN（推荐，细粒度 token 需 "
        "Contents: Read and write、Administration: Read and write、Pages: Read and write；"
        "公开仓库可用经典 token 的 repo 权限），或先用 Git Credential Manager 登录 github.com。"
    )


def _scan_secrets(root: Path) -> list[str]:
    findings: list[str] = []
    candidates: list[Path] = []
    ignore_parts = {".git", "__pycache__", "node_modules", ".venv", "venv"}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in ignore_parts for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".docx", ".xlsx", ".pptx", ".pdf"}:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pattern in TOKEN_PATTERNS:
            if pattern.search(text):
                findings.append(str(path.relative_to(root)))
                break
    return findings


class GitHubPublisher:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.root = project_root(config)
        self.github = dict(config.get("github") or {})
        self.token = find_token(config)
        self.user = self._get_user()
        self.owner = str(self.github.get("owner") or self.user.get("login") or "").strip()
        if not self.owner:
            raise PublishError("无法确定 GitHub owner，请在 config.json 的 github.owner 中设置")
        self.repo = str(self.github.get("repo") or "ai-model-radar").strip()
        self.branch = str(self.github.get("branch") or "main").strip()
        self.remote = str(self.github.get("remote_name") or "origin").strip()

    def _get_user(self) -> dict[str, Any]:
        status, payload = _http_json("GET", f"{API_ROOT}/user", self.token)
        if status != 200 or not isinstance(payload, dict):
            raise PublishError("无法读取 GitHub 当前用户")
        return payload

    def ensure_repo(self) -> dict[str, Any]:
        url = f"{API_ROOT}/repos/{quote(self.owner)}/{quote(self.repo)}"
        status, payload = _http_json("GET", url, self.token, tolerate=(404,))
        if status == 200 and isinstance(payload, dict):
            return payload
        if not bool(self.github.get("auto_create", True)):
            raise PublishError(
                f"仓库 {self.owner}/{self.repo} 不存在，且 auto_create=false。"
                "请先创建仓库或打开 auto_create。"
            )
        visibility = str(self.github.get("visibility") or "public").lower()
        private = visibility != "public"
        body = {
            "name": self.repo,
            "private": private,
            "description": str(
                self.github.get("description")
                or "Daily AI model and agent radar: releases, benchmarks, pricing and community sentiment."
            ),
            "has_issues": True,
            "has_wiki": False,
            "auto_init": False,
        }
        login = str(self.user.get("login") or "")
        if self.owner.casefold() == login.casefold():
            creation_url = f"{API_ROOT}/user/repos"
        else:
            creation_url = f"{API_ROOT}/orgs/{quote(self.owner)}/repos"
        status, created = _http_json("POST", creation_url, self.token, payload=body)
        if status not in (200, 201) or not isinstance(created, dict):
            raise PublishError(f"创建 GitHub 仓库失败：{self.owner}/{self.repo}")
        return created

    def ensure_pages(self) -> tuple[str | None, str | None]:
        if not bool(self.github.get("pages", True)):
            return None, None
        base = f"{API_ROOT}/repos/{quote(self.owner)}/{quote(self.repo)}"
        status, _payload = _http_json("GET", f"{base}/pages", self.token, tolerate=(404,))
        source = {"branch": self.branch, "path": "/docs"}
        if status == 404:
            status, pages = _http_json(
                "POST",
                f"{base}/pages",
                self.token,
                payload={"source": source},
            )
        else:
            status, pages = _http_json(
                "PUT",
                f"{base}/pages",
                self.token,
                payload={"source": source},
            )
        if status not in (200, 201, 204):
            return None, f"GitHub Pages API 返回 {status}"
        pages_url = None
        if isinstance(pages, dict):
            pages_url = pages.get("html_url")
        if not pages_url:
            if self.repo.casefold() == f"{self.owner.casefold()}.github.io":
                pages_url = f"https://{self.owner}.github.io/"
            else:
                pages_url = f"https://{self.owner}.github.io/{self.repo}/"
        return str(pages_url), None

    def _ensure_git(self) -> None:
        if not shutil.which("git"):
            raise PublishError("找不到 git。请先安装 Git for Windows / Git。")
        if not (self.root / ".git").exists():
            result = _run(["git", "init", "-b", self.branch], cwd=self.root, check=False)
            if result.returncode != 0:
                _run(["git", "init"], cwd=self.root)
                _run(["git", "symbolic-ref", "HEAD", f"refs/heads/{self.branch}"], cwd=self.root)
        current = _run(["git", "symbolic-ref", "--short", "HEAD"], cwd=self.root, check=False)
        current_branch = current.stdout.strip() if current.returncode == 0 else ""
        if current_branch and current_branch != self.branch:
            head = _run(["git", "rev-parse", "--verify", "HEAD"], cwd=self.root, check=False)
            if head.returncode != 0:
                _run(["git", "symbolic-ref", "HEAD", f"refs/heads/{self.branch}"], cwd=self.root)
            else:
                raise PublishError(
                    f"本地当前分支是 {current_branch!r}，配置要求 {self.branch!r}。"
                    "请先切换分支，避免把日报推到错误分支。"
                )

        login = str(self.user.get("login") or "ai-model-radar")
        name = str(self.user.get("name") or login)
        email = str(self.user.get("email") or f"{login}@users.noreply.github.com")
        _run(["git", "config", "user.name", name], cwd=self.root)
        _run(["git", "config", "user.email", email], cwd=self.root)

        remote_url = f"https://github.com/{self.owner}/{self.repo}.git"
        existing = _run(["git", "remote", "get-url", self.remote], cwd=self.root, check=False)
        if existing.returncode == 0:
            _run(["git", "remote", "set-url", self.remote, remote_url], cwd=self.root)
        else:
            _run(["git", "remote", "add", self.remote, remote_url], cwd=self.root)

    def _askpass(self) -> tuple[Path, str | None]:
        directory = Path(tempfile.mkdtemp(prefix="ai-model-radar-askpass-"))
        if os.name == "nt":
            path = directory / "askpass.cmd"
            path.write_text(
                "@echo off\r\n"
                "echo %~1 | findstr /I \"Username\" >NUL\r\n"
                "if %ERRORLEVEL%==0 (\r\n"
                "  echo %AI_RADAR_GIT_USER%\r\n"
                ") else (\r\n"
                "  echo %AI_RADAR_GIT_TOKEN%\r\n"
                ")\r\n",
                encoding="ascii",
            )
        else:
            path = directory / "askpass.sh"
            path.write_text(
                "#!/bin/sh\n"
                'case "$1" in\n'
                '  *Username*) printf "%s\\n" "$AI_RADAR_GIT_USER" ;;\n'
                '  *) printf "%s\\n" "$AI_RADAR_GIT_TOKEN" ;;\n'
                "esac\n",
                encoding="utf-8",
            )
            path.chmod(0o700)
        return path, None

    def _push(self) -> None:
        if not (self.root / ".git").exists():
            raise PublishError("当前项目还没有 git 仓库")
        other = self.root / ".git"
        if not other.exists():
            raise PublishError("git 仓库初始化失败")
        askpass, _ = self._askpass()
        try:
            env = {
                "GIT_ASKPASS": str(askpass),
                "AI_RADAR_GIT_TOKEN": self.token,
                "AI_RADAR_GIT_USER": str(self.user.get("login") or "x-access-token"),
            }
            _run(["git", "add", "-A"], cwd=self.root)
            status = _run(["git", "status", "--porcelain"], cwd=self.root)
            head = _run(["git", "rev-parse", "--verify", "HEAD"], cwd=self.root, check=False)
            if status.stdout.strip() or head.returncode != 0:
                _run(
                    ["git", "commit", "-m", f"Daily AI model & agent radar: {self._report_date()}"],
                    cwd=self.root,
                )
            push_args = [
                "git",
                "-c",
                "credential.helper=",
                "push",
                "-u",
                self.remote,
                f"{self.branch}:{self.branch}",
            ]
            first = _run(push_args, cwd=self.root, check=False, env=env)
            if first.returncode == 0:
                return
            stderr = (first.stderr or first.stdout or "")
            if not any(
                marker in stderr.lower()
                for marker in ("rejected", "non-fast-forward", "fetch first", "updates were rejected")
            ):
                raise PublishError(f"git push 失败：{stderr[-1600:]}")
            fetch = _run(["git", "fetch", self.remote, self.branch], cwd=self.root, check=False, env=env)
            if fetch.returncode != 0:
                raise PublishError(f"git fetch 失败：{(fetch.stderr or fetch.stdout)[-1200:]}")
            rebase = _run(
                ["git", "rebase", f"{self.remote}/{self.branch}"],
                cwd=self.root,
                check=False,
                env=env,
            )
            if rebase.returncode != 0:
                # Abort a conflicting rebase; never leave a half-finished operation behind.
                _run(["git", "rebase", "--abort"], cwd=self.root, check=False, env=env)
                raise PublishError(
                    "远端有本地没有的提交，自动 rebase 出现冲突。请在本项目中手动解决后重试。"
                )
            second = _run(push_args, cwd=self.root, check=False, env=env)
            if second.returncode != 0:
                raise PublishError(
                    "git push 仍然失败；请检查分支保护、权限或远端变化："
                    + (second.stderr or second.stdout)[-1200:]
                )
        finally:
            shutil.rmtree(askpass.parent, ignore_errors=True)

    def _report_date(self) -> str:
        data_files = sorted((self.root / "data").glob("????-??-??.json"))
        return data_files[-1].stem if data_files else "unknown"

    def publish(self) -> dict[str, Any]:
        repo = self.ensure_repo()
        self._ensure_git()
        self._push()
        head = _run(["git", "rev-parse", "HEAD"], cwd=self.root)
        commit = head.stdout.strip()
        pages_url = None
        pages_error = None
        try:
            pages_url, pages_error = self.ensure_pages()
        except PublishError as exc:
            pages_error = str(exc)
        url = f"https://github.com/{self.owner}/{self.repo}"
        result = {
            "owner": self.owner,
            "repo": self.repo,
            "branch": self.branch,
            "url": url,
            "commit": commit,
            "commit_url": f"{url}/commit/{commit}",
            "pages_url": pages_url,
            "pages_error": pages_error,
            "repository": repo.get("html_url", url) if isinstance(repo, dict) else url,
        }
        return result


def publish_repository(config: dict[str, Any]) -> dict[str, Any]:
    root = project_root(config)
    findings = _scan_secrets(root)
    if findings:
        raise PublishError(
            "发布前扫描到疑似 GitHub token 的文本，已中止上传："
            + ", ".join(findings[:10])
        )
    return GitHubPublisher(config).publish()
