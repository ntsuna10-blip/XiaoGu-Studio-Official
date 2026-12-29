# Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""XiaoGu: explicitly enabled, local receipt reader. Never accept a path or runner from the UI."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from uuid import UUID

from opendirector.domain.projects import ProjectError


def native_error(code="native_conflict"):
    return ProjectError("Native receipt could not be verified. No job was submitted.", 409, code=code)


def connector():
    # Provisioned only by the trusted desktop launch environment. Never consult
    # a project, a preferences endpoint, PATH or an executable in the archive.
    path = Path(os.environ.get("XIAOGU_NATIVE_CONNECTOR", ""))
    pin = os.environ.get("XIAOGU_NATIVE_SHA256", "")
    if not (path.is_absolute() and path.suffix == ".py" and re.fullmatch("[0-9a-f]{64}", pin)):
        raise native_error("native_unavailable")
    try:
        if (path.drive.startswith("\\\\") or path.is_symlink() or not path.is_file()
                or path.stat().st_size > 256 * 1024 or hashlib.sha256(path.read_bytes()).hexdigest() != pin):
            raise native_error("native_version")
    except OSError:
        raise native_error("native_unavailable") from None
    return path


def receipt_reader(repository):
    """Changing workspaces, including to a duplicate project ID, must sever the binding."""
    root = Path(os.environ.get("XIAOGU_NATIVE_WORKSPACE", ""))
    if not root.is_absolute() or root.drive.startswith("\\\\") or root != repository:
        return None
    return read_take


def valid_line(line):
    return (isinstance(line, dict) and set(line) == {"name", "sha256"}
            and re.fullmatch(r"[\w-][\w.-]{0,175}\.flac", line["name"])
            and re.fullmatch(r"[a-f0-9]{64}", line["sha256"]))


def _local_request(request, *, timeout):
    script = connector()
    try:
        # Do not pass API tokens, model settings, the host environment or a
        # shell to the reader. It only receives the file identity, never its contents.
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TEMP", "TMP") if k in os.environ}
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(script)],
            input=json.dumps(request).encode(), cwd=script.parent, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        item = json.loads(result.stdout)
        if not isinstance(item, dict):
            raise native_error()
        if "error" in item:
            code = item["error"]
            if code in {"native_unavailable", "native_version", "native_scope", "native_ambiguous", "native_in_flight",
                        "signoff_port_taken"}:
                raise native_error(code)
            raise native_error()
        return item
    except (OSError, subprocess.SubprocessError):
        raise native_error("native_unavailable") from None
    except (ValueError, TypeError, KeyError, AttributeError):
        raise native_error() from None


def native_job(project_id, prompt_id=None, *, recheck=False):
    """Only a reviewed, caller-bound ID can be cancelled. Inspection is offline."""
    request = dict(action="inspect", projectId=str(project_id))
    if prompt_id is not None:
        request.update(action="recheck" if recheck else "cancel", promptId=str(UUID(str(prompt_id))))
    try:
        item = _local_request(request, timeout=15)
        state = item.get("state")
        job = str(UUID(item["promptId"])) if item.get("promptId") else None
        if state not in {"no_receipt", "receipt", "unconfirmed", "cancelled", "finished"}:
            raise native_error()
        if prompt_id is not None and job != request["promptId"]:
            raise native_error()
        if state in {"cancelled", "finished"} and prompt_id is None:
            raise native_error()
        return dict(projectId=str(project_id), state=state, promptId=job)
    except (ProjectError, ValueError, TypeError, AttributeError) as exc:
        code = getattr(exc, "code", "")
        return dict(projectId=str(project_id), promptId=None,
                    state="unlinked" if code in {"native_scope", "native_unavailable"} else "unconfirmed")


def signoffs(project_id):
    """What the owner can open for this project. Reading never opens, signs or sends anything."""
    try:
        found = _local_request(dict(action="signoffs", projectId=str(project_id)), timeout=30)["requests"]
        rows = [dict(id=row["id"], stage=row["stage"], about=row["about"], state=row["state"],
                     ready=row["ready"] is True, at=int(row["at"])) for row in found]
    except (ValueError, TypeError, KeyError, AttributeError):
        raise native_error() from None
    if any(not isinstance(row["id"], str) or not isinstance(row["stage"], str) or not isinstance(row["about"], str)
           or row["state"] not in {"PENDING", "APPROVE", "UNREADABLE"} for row in rows):
        raise native_error()
    return rows


def open_signoff(project_id, request_id, language):
    """Show the owner's existing sign-off page for one exact request. Only the owner can sign on it."""
    if not re.fullmatch("[0-9a-f]{64}", request_id) or language not in {"en", "zh-TW", "zh-CN"}:
        raise native_error()
    item = _local_request(dict(action="signoff", projectId=str(project_id), requestId=request_id, lang=language), timeout=60)
    state, shown = item.get("state"), item.get("requestId")
    if state not in {"opened", "reused", "other_open"} or (state == "other_open") == (shown == request_id):
        raise native_error()
    return state


def read_take(project_id, name, digest, *, choice=None):
    if not re.fullmatch(r"[\w-][\w.-]{0,175}\.json", name) or not re.fullmatch("[a-f0-9]{64}", digest):
        raise native_error()
    request = dict(action="recover", projectId=str(project_id), name=name, sha256=digest)
    if choice is not None:
        if not valid_line(choice):
            raise native_error()
        request["choice"] = choice
    try:
        item = _local_request(request, timeout=90)
        if "choices" in item:
            lines = item["choices"]
            if (choice is not None or item["receiptSha256"] != digest or not isinstance(lines, list)
                    or len(lines) < 2 or any(not valid_line(line) for line in lines)
                    or len({line["sha256"] for line in lines}) != len(lines)
                    or len({line["name"].casefold() for line in lines}) != len(lines)):
                raise native_error()
            return dict(choices=lines, receiptSha256=digest)
        path = Path(item["path"])
        if choice is not None and (item["kind"] != "audio" or item["sha256"] != choice["sha256"]
                                   or path.name != choice["name"]):
            raise native_error()
        if (not path.is_absolute() or path.drive.startswith("\\\\") or path.is_symlink()
                or (choice is None and path.stem != name[:-5]) or item["receiptSha256"] != digest
                or not re.fullmatch("[a-f0-9]{64}", item["sha256"])
                or item["kind"] not in {"video", "audio", "image"}
                or str(UUID(item["promptId"])) != item["promptId"]):
            raise native_error()
        return path, item["kind"], item["sha256"], item["promptId"]
    except (OSError, subprocess.SubprocessError):
        raise native_error("native_unavailable") from None
    except (ValueError, TypeError, KeyError, AttributeError):
        raise native_error() from None
