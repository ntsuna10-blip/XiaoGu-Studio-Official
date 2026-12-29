# XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
import asyncio
import json
import os
from typing import Literal

import httpx
from pydantic import BaseModel
import typer

from opendirector.domain.projects import ProjectError
from opendirector.installation import data_root
from opendirector.updates import RELEASES, STABLE, SUFFIX, Updates


class ServerUpdate(BaseModel):
    current: str
    platform: str
    installation: str
    latest: str | None
    compatible: str | None
    status: Literal["idle", "pending", "current", "available"]
    notes: str
    error: Literal["network", "timeout", "server", "limited", "invalid", "storage"] | None
    upgradeMethod: Literal["download", "source", "pip", "uv", "manual"]
    releaseUrl: str
    downloadUrl: str | None
    lastSuccess: int | None
    retryAt: int | None
    checking: bool
    automatic: bool
    canAutomate: bool
    badge: bool
    skipped: str | None


ERRORS = {
    "network": ("Cannot reach GitHub. Check your connection and retry.", "无法连接 GitHub，请检查网络后重试。"),
    "timeout": ("The check timed out. Try again.", "检查超时，请重试。"),
    "server": ("GitHub is unavailable. Try again later.", "GitHub 暂不可用，请稍后重试。"),
    "limited": ("GitHub rate limit reached. Try again later.", "已达到 GitHub 请求上限，请稍后重试。"),
    "invalid": ("Cannot verify release information.", "无法验证版本信息。"),
    "storage": ("Check permissions for the update cache.", "请检查更新缓存的读写权限。"),
    "unavailable": ("Cannot reach OpenDirector. Check --url.", "无法连接 OpenDirector，请检查 --url。"),
}

GUIDANCE = {
    "download": ("Use the official installer to update Desktop.", "请使用官方安装包更新桌面应用。"),
    "source": ("Save local changes, update the source and run python -m pip install -e . in the checkout.",
               "请保存本地修改，更新源码后在仓库中运行 python -m pip install -e ."),
    "pip": ("Use pip in the same environment with a compatible official wheel.",
            "请在原环境中使用 pip 安装匹配的官方 wheel。"),
    "uv": ("Update from the original package source with uv.", "请使用 uv 从原安装来源更新。"),
    "manual": ("See the official release for upgrade instructions.", "请查看官方发布页上的升级说明。"),
}


def _snapshot(client, version_only):
    # Always report the local fork, even when a remote server was configured.
    return Updates(data_root(), development=True).snapshot()


def _lines(state, mode, language):
    yield f"XiaoGu Studio {state['current']} (OpenDirector)  {state['platform']}  {state['installation']}"
    if mode != "version":
        yield ("Upstream updates are disabled in XiaoGu Studio.", "小咕製片已停用原版更新。")[language]


def report(client, mode, as_json):
    language = int(os.environ.get("OPENDIRECTOR_LANGUAGE", "en-US").lower().startswith("zh"))
    try:
        state = _snapshot(client, mode == "version")
        if mode == "version":
            state = {key: state[key] for key in ("current", "platform", "installation")}
    except (httpx.HTTPError, ProjectError):
        state = {"error": "unavailable"}
    except (ValueError, httpx.InvalidURL):
        state = {"error": "invalid"}
    except OSError:
        state = {"error": "storage"}

    error = state.get("error")
    if as_json:
        typer.echo(json.dumps(state))
    elif error:
        typer.echo(ERRORS.get(error, ERRORS["invalid"])[language], err=True)
    else:
        text = "\n".join(_lines(state, mode, language))
        typer.echo("".join(c for c in text if c == "\n" or c.isprintable()))
    if error:
        raise typer.Exit(1)
