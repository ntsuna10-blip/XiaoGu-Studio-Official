"""Detect known faults, repair the reversible ones, and keep evidence for the rest.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).

A small table of checks: detect, back up, fix, verify, undo. A repair never
submits a generation, changes what the owner adopted, or lifts an owner stop.
Unknown errors are recorded without message text, prompts, names or keys.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import threading
import traceback
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from filelock import FileLock

from opendirector.application.stop_control import EXACT_RECOVERY
from opendirector.domain.projects import ProjectError
from opendirector.ports.gateway import gateway
from opendirector.product import UPSTREAM

logger = logging.getLogger(__name__)

SAFE, GUARD, UNKNOWN = 'known_safe_reversible', 'blocked_human_or_guard', 'unknown_unverified'
LOW_DISK_BYTES = 5 * 1024 ** 3
ERROR_LIMIT = 50
COLLECT_TIMEOUT = 600
LOOPBACK = frozenset({'127.0.0.1', 'localhost', '::1'})
MEDIA_TOOLS = ('ffmpeg', 'ffprobe')


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _issue(kind, code, target, *, project_id=None, title=None, **facts) -> dict:
    return dict(id=f'{code}:{target}', kind=kind, code=code, projectId=str(project_id) if project_id else None,
                title=title, facts=facts)


def _tool(folder, name):
    return Path(folder) / (name + ('.exe' if os.name == 'nt' else ''))


def known_media_folders() -> list[Path]:
    """Fixed install locations only; nothing is searched, downloaded or taken from a project."""
    values = [os.environ.get('OPENDIRECTOR_FFMPEG_DIR')]
    if binary := os.environ.get('OPENDIRECTOR_FFMPEG_BIN'):
        values.append(str(Path(binary).parent))
    if executable := os.environ.get('OPENDIRECTOR_DESKTOP_EXECUTABLE'):
        values.append(str(Path(executable).parent / 'resources' / 'runtime' / 'bin'))
    if os.name == 'nt':
        for base, tail in (('ProgramFiles', 'ffmpeg/bin'), ('SystemDrive', '/ffmpeg/bin'),
                           ('LOCALAPPDATA', 'Microsoft/WinGet/Links'), ('USERPROFILE', 'scoop/shims')):
            if root := os.environ.get(base):
                values.append(root + '/' + tail.lstrip('/'))
    else:
        values += ['/usr/local/bin', '/opt/homebrew/bin', '/usr/bin']
    return [Path(value) for value in values if value]


class ErrorLog(logging.Handler):
    """The last distinct unknown errors: type, code, source line and version. Never the message."""

    def __init__(self, path, version):
        super().__init__(level=logging.ERROR)
        self.file, self.version = Path(path), version
        self.guard = threading.Lock()

    def emit(self, record):
        try:
            error = record.exc_info[1] if record.exc_info else None
            if error is not None:
                self.add(error)
        except Exception:
            pass  # Recording a fault must never cause another one.

    @staticmethod
    def location(error) -> str:
        for frame in reversed(traceback.extract_tb(error.__traceback__)):
            parts = Path(frame.filename).parts
            for package in ('opendirector', 'opendirector_api'):
                if package in parts:
                    start = len(parts) - 1 - parts[::-1].index(package)
                    return '/'.join(parts[start:]) + f':{frame.lineno}'
        return 'outside-opendirector'

    def add(self, error) -> None:
        key = dict(type=type(error).__name__, code=str(getattr(error, 'code', '') or '')[:80],
                   location=self.location(error), version=self.version)
        with self.guard:
            items = self.read()
            found = next((item for item in items if all(item.get(name) == value for name, value in key.items())), None)
            if found:
                items.remove(found)
                found.update(count=found['count'] + 1, lastAt=_now())
            else:
                found = {'id': uuid4().hex, **key, 'count': 1, 'firstAt': _now(), 'lastAt': _now()}
            self.file.parent.mkdir(parents=True, exist_ok=True)
            gateway().write_json(self.file, [*items, found][-ERROR_LIMIT:])

    def read(self) -> list[dict]:
        try:
            value = gateway().read_json(self.file)
            return [item for item in value if isinstance(item, dict) and 'id' in item and 'count' in item]
        except (OSError, ValueError, TypeError, ProjectError):
            return []


class Repair:
    def __init__(self, state_dir, *, projects, generation, configs, hold, version):
        self.directory = Path(state_dir) / 'repair'
        self.projects, self.generation, self.configs, self.hold = projects, generation, configs, hold
        self.version = version
        self.errors = ErrorLog(self.directory / 'errors.json', version)
        self.lock = asyncio.Lock()
        self.fixes = {'pending_commit': self._fix_commit, 'uncollected_result': self._fix_collect,
                      'media_restorable': self._fix_media, 'media_tools_path': self._fix_tools}
        self.undos = {'media_restorable': self._undo_media, 'media_tools_path': self._undo_tools}

    # -- detection ---------------------------------------------------------

    def scan(self, *, deep=False) -> list[dict]:
        """``deep`` also hashes every media file; the ordinary scan compares presence and size."""
        issues = [*self._check_tools(), *self._check_disk(), *self._check_stop()]
        catalog = self.projects.list_projects()
        issues += self._check_catalog(catalog)
        snapshots = []
        for project in catalog['projects']:
            try:
                snapshots.append(self.projects.snapshot(project['id']))
            except (ProjectError, OSError, ValueError):
                issues.append(_issue(GUARD, 'project_unreadable', project['id'], project_id=project['id'], title=project.get('name')))
        for snapshot in snapshots:
            issues += self._check_jobs(snapshot)
            issues += self._check_timelines(snapshot)
            issues += self._check_text(snapshot)
        issues += self._check_media(snapshots, deep)
        issues += self._check_services()
        issues += [_issue(UNKNOWN, 'unknown_error', item['id'], title=item['type'],
                          errorCode=item['code'], **{key: item[key] for key in ('type', 'location', 'count', 'lastAt')})
                   for item in self.errors.read() if item['version'] == self.version]
        seen = set()
        return [item for item in issues if not (item['id'] in seen or seen.add(item['id']))]

    def _check_tools(self):
        if all(shutil.which(name) for name in MEDIA_TOOLS):
            return []
        folder = next((folder for folder in known_media_folders()
                       if all(_tool(folder, name).is_file() for name in MEDIA_TOOLS)), None)
        if folder is None:
            return [_issue(GUARD, 'media_tools_missing', 'local', missing=[n for n in MEDIA_TOOLS if not shutil.which(n)])]
        return [_issue(SAFE, 'media_tools_path', 'local', folder=str(folder))]

    def _check_disk(self):
        # A new workspace has no projects folder until the first work is made.
        folder = next(path for path in (self.projects.root, *self.projects.root.parents) if path.exists())
        free = shutil.disk_usage(folder).free
        return [_issue(GUARD, 'disk_low', 'workspace', freeBytes=free)] if free < LOW_DISK_BYTES else []

    def _check_stop(self):
        value = self.hold.read()
        if value['unreadable']:
            return [_issue(GUARD, 'owner_stop_unreadable', 'all')]
        targets = ['all'] if value['all'] is not None else list(value['projects'])
        return [_issue(GUARD, 'owner_stopped', target, project_id=None if target == 'all' else target) for target in targets]

    def _check_catalog(self, catalog):
        issues, pending = [], set()
        for path in self.projects.pending_commits():
            pending.add(path)
            issues.append(_issue(SAFE, 'pending_commit', path, project_id=path))
        for index, warning in enumerate(catalog.get('warnings', ())):
            if not any(project_id in warning for project_id in pending):
                issues.append(_issue(GUARD, 'catalog_warning', index, warning=warning))
        return issues

    def _check_jobs(self, snapshot):
        issues, specs = [], {spec.id: spec for spec in snapshot.generationSpecs}
        project = snapshot.project
        held = self.hold.held(project.id)
        for job in snapshot.jobs:
            if job.submission_unconfirmed and not job.cancelRequested:
                issues.append(_issue(UNKNOWN, 'submission_unknown', job.id, project_id=project.id, title=project.name,
                                     mediaKind=job.execution.kind, phase=job.phase))
                continue
            worker = self.generation.jobs.get(str(job.id))
            if (held or job.cancelRequested or job.status == 'succeeded' or worker and not worker.future.done()
                    or job.recovery not in EXACT_RECOVERY or not (job.resumeAllowed or job.status == 'running')):
                continue
            spec = specs.get(job.inputSnapshot.spec.id)
            # Collecting may switch the shot to the new result. That choice is the owner's.
            replaces = spec is not None and spec.currentResultId is not None and job.adoptionPolicy == 'if_current'
            issues.append(_issue(GUARD if replaces else SAFE, 'uncollected_replaces_current' if replaces else 'uncollected_result',
                                 job.id, project_id=project.id, title=project.name, mediaKind=job.execution.kind, recovery=job.recovery))
        return issues

    def _check_timelines(self, snapshot):
        durations = {asset.id: asset.metadata.durationSeconds for asset in snapshot.assets}
        issues = []
        for document in snapshot.editorDocuments:
            if document.kind != 'timeline':
                continue
            for track in document.data.tracks:
                for clip in track.clips:
                    known = durations.get(clip.resource.asset.assetId)
                    if clip.resource.asset.kind == 'image' or not known:
                        continue
                    over = round((clip.outPoint - known) * 1000)
                    if over > 40:
                        issues.append(_issue(GUARD, 'clip_exceeds_source', f'{document.id}:{clip.id}', project_id=snapshot.project.id,
                                             title=snapshot.project.name, track=track.id, overMs=over))
        return issues

    def _check_text(self, snapshot):
        places = [('project', snapshot.project.id, snapshot.project.name)]
        places += [('asset', asset.id, asset.name) for asset in snapshot.assets]
        places += [('canvas', item.id, item.title) for item in snapshot.canvasItems]
        places += [('prompt', spec.id, spec.prompt) for spec in snapshot.generationSpecs]
        places += [('subtitle', overlay.id, overlay.text) for document in snapshot.editorDocuments if document.kind == 'timeline'
                   for overlay in document.data.overlays]
        return [_issue(GUARD, 'broken_text', f'{snapshot.project.id}:{place}:{target}', project_id=snapshot.project.id,
                       title=snapshot.project.name, place=place, count=text.count('\ufffd'))
                for place, target, text in places if text and '\ufffd' in text]

    def _check_media(self, snapshots, deep):
        damaged, copies = [], self._copies(snapshots)
        for snapshot in snapshots:
            folder, linked = self.projects.media_location(snapshot.project.id)
            for asset in snapshot.assets:
                if asset.id in linked:
                    continue  # The original lives outside the workspace and has its own relink flow.
                state = self._file_state(folder / str(asset.id), asset, deep)
                if state != 'ok':
                    damaged.append((snapshot, asset, state))
        issues = []
        for snapshot, asset, state in damaged:
            copy = self._find_copy(asset, copies)
            issues.append(_issue(SAFE if copy else GUARD, 'media_restorable' if copy else 'media_no_copy',
                                 f'{snapshot.project.id}:{asset.id}', project_id=snapshot.project.id, title=snapshot.project.name,
                                 mediaKind=asset.kind, state=state, fingerprint=asset.fingerprint))
        return issues

    def _copies(self, snapshots):
        copies = {}
        for snapshot in snapshots:
            folder, linked = self.projects.media_location(snapshot.project.id)
            for asset in snapshot.assets:
                if asset.id not in linked:
                    copies.setdefault(asset.fingerprint, []).append(folder / str(asset.id))
        return copies

    @staticmethod
    def _file_state(path, asset, deep):
        try:
            if path.is_symlink() or not path.is_file():
                return 'missing'
            if path.stat().st_size != asset.metadata.size:
                return 'damaged'
            if deep and tuple(gateway().file_identity(path)) != (asset.fingerprint, asset.metadata.size):
                return 'damaged'
        except (OSError, ProjectError):
            return 'unreadable'
        return 'ok'

    def _find_copy(self, asset, copies):
        library = gateway().library(self.projects.library_state_dir).blob_path(asset.fingerprint.removeprefix('sha256:'))
        for path in (*copies.get(asset.fingerprint, ()), library):
            # Only a file whose bytes hash to the recorded fingerprint counts as a copy.
            if self._file_state(path, asset, True) == 'ok':
                return path
        return None

    def _check_services(self):
        """Loopback model services only. A remote provider is never contacted from here."""
        targets = {}
        for config in self.configs.list():
            url = urlsplit(config.get('url') or '')
            if url.hostname in LOOPBACK and (url.port or url.scheme == 'http'):
                targets.setdefault((url.hostname, url.port or 80), []).append(config)

        def closed(address):
            try:
                with socket.create_connection(address, timeout=.5):
                    return False
            except OSError:
                return True
        if not targets:
            return []
        with ThreadPoolExecutor(max_workers=8) as pool:
            states = dict(zip(targets, pool.map(closed, targets)))
        return [_issue(GUARD, 'local_service_offline', f'{host}:{port}', address=f'{host}:{port}', models=len(targets[host, port]))
                for (host, port), offline in states.items() if offline]

    # -- repair ------------------------------------------------------------

    async def run(self, issue_ids=None) -> list[dict]:
        """Repair the named issues, or every safe one. Each is detected again first."""
        async with self.lock:
            deep = issue_ids is not None and any(item.startswith('media_restorable:') for item in issue_ids)
            issues = {item['id']: item for item in await asyncio.to_thread(self.scan, deep=deep)}
            wanted = [item['id'] for item in issues.values() if item['kind'] == SAFE] if issue_ids is None else issue_ids
            return [await self._run_one(issue_id, issues.get(issue_id)) for issue_id in dict.fromkeys(wanted)]

    async def _run_one(self, issue_id, issue):
        receipt = dict(id=uuid4().hex, issueId=issue_id, code=issue_id.split(':', 1)[0], at=_now(), version=self.version,
                       projectId=issue and issue['projectId'], undoable=False, backup=None)
        if issue is None:
            receipt.update(status='no_change', before='not_found', after='not_found')
        elif issue['kind'] != SAFE:
            receipt.update(status='blocked', before='found', after='found')
        else:
            receipt['before'] = 'found'
            try:
                receipt.update(await self.fixes[issue['code']](issue, receipt['id']))
                receipt.update(status='verified_fixed', after='verified')
            except Exception as error:  # One failed repair must not keep the others from running.
                receipt.update(status='failed', after='found', errorType=type(error).__name__,
                               errorCode=getattr(error, 'code', None))
        await asyncio.to_thread(self._append, receipt)
        return receipt

    async def _fix_commit(self, issue, receipt_id):
        backup = self._backup_folder(receipt_id)
        await asyncio.to_thread(self.projects.recover_commit, issue['projectId'], backup)
        return {'backup': backup.name}

    async def _fix_collect(self, issue, receipt_id):
        job_id = issue['id'].split(':', 1)[1]
        # allow_submit=False: only the original task's result is fetched, never a new one.
        await self.generation.recover(issue['projectId'], job_id, explicit=True, allow_submit=False)
        worker = self.generation.jobs.get(job_id)
        if worker is not None:
            await asyncio.wait((worker.future,), timeout=COLLECT_TIMEOUT)
        job = await asyncio.to_thread(self.generation.get_job, issue['projectId'], job_id)
        if job is None or job.status != 'succeeded':
            raise ProjectError('原任务的结果尚未取回。', 409, code='uncollected_result')
        return {}

    async def restore_native(self, asset, source, session):
        """One explicit receipt recovery. The private source stays in memory only."""
        issue = _issue(SAFE, 'media_restorable', f'{asset.projectId}:{asset.id}', project_id=asset.projectId)
        issue['native'] = (asset, source, session)
        async with self.lock:
            receipt = await self._run_one(issue['id'], issue)
        if receipt['status'] != 'verified_fixed':
            raise ProjectError('Could not restore the missing original.', 409, code='native_conflict')

    async def _fix_media(self, issue, receipt_id):
        return await asyncio.to_thread(self._restore_media, issue, receipt_id)

    def _media_target(self, issue):
        project_id, asset_id = issue['id'].split(':')[1:]
        snapshots = [self.projects.snapshot(project['id']) for project in self.projects.list_projects()['projects']]
        snapshot = next(item for item in snapshots if str(item.project.id) == project_id)
        asset = next(item for item in snapshot.assets if str(item.id) == asset_id)
        folder, _ = self.projects.media_location(project_id)
        return asset, folder / str(asset.id), self._find_copy(asset, self._copies(snapshots))

    def _restore_media(self, issue, receipt_id):
        native = issue.get('native')
        if native:
            asset, source, session = native
            folder, linked = self.projects.media_location(asset.projectId)
            target = gateway().child(folder, str(asset.id))
            if asset.id in linked or source.is_symlink() or not source.is_file():
                raise ProjectError('Original unavailable.', 409, code='native_conflict')
        else:
            asset, target, source = self._media_target(issue)
        if source is None:
            raise ProjectError('找不到内容相同的副本。', 409, code='media_no_copy')
        existed = target.exists()
        if target.is_symlink() or (native and existed):
            raise ProjectError('File changed during repair.', 409, code='repair_changed')
        backup = self._backup_folder(receipt_id)
        if existed:
            shutil.copy2(target, backup / 'original')
            if tuple(gateway().file_identity(backup / 'original')) != tuple(gateway().file_identity(target)):
                raise ProjectError('修复期间文件有变化，原文件未改动。', 409, code='repair_changed')
        gateway().write_json(backup / 'restore.json', dict(projectId=issue['projectId'], assetId=str(asset.id), existed=existed,
                                                           fingerprint=asset.fingerprint, size=asset.metadata.size,
                                                           native=bool(native)))
        temporary = target.with_name(f'.{asset.id}.{receipt_id}.tmp')
        try:
            shutil.copyfile(source, temporary)
            if tuple(gateway().file_identity(temporary)) != (asset.fingerprint, asset.metadata.size):
                raise ProjectError('修复期间文件有变化，原文件未改动。', 409, code='repair_changed')
            if native:
                self.projects.verify_session(asset.projectId, session, browser_only=True)
                if (self.projects.editing_state(asset.projectId, session)['mode'] != 'edit'
                        or self.projects.media_location(asset.projectId) != (folder, linked)
                        or asset not in self.projects.snapshot(asset.projectId).assets):
                    raise ProjectError('Project changed during repair.', 409, code='repair_changed')
            if existed:
                os.replace(temporary, target)
            else:
                gateway().rename_path(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        gateway().sync_directory(target.parent)
        stream, _ = self.generation.assets.open_media(issue['projectId'], asset.id)
        stream.close()
        return {'undoable': True, 'backup': backup.name}

    def _undo_media(self, receipt):
        backup = self._backup_folder(receipt['backup'], create=False)
        value = gateway().read_json(backup / 'restore.json')
        folder, _ = self.projects.media_location(value['projectId'])
        target = folder / str(UUID(value['assetId']))
        if tuple(gateway().file_identity(target)) != (value['fingerprint'], value['size']):
            raise ProjectError('文件在修复后又有变化，未还原。', 409, code='repair_undo_changed')
        if value['existed']:
            temporary = target.with_name(f".{target.name}.{receipt['id']}.undo")
            shutil.copy2(backup / 'original', temporary)
            os.replace(temporary, target)
        elif value.get('native'):
            # The external original can go offline. Keep the verified bytes on undo.
            gateway().rename_path(target, backup / 'recovered')
            gateway().sync_directory(backup)
        else:
            target.unlink()
        gateway().sync_directory(target.parent)

    async def _fix_tools(self, issue, receipt_id):
        folder = Path(issue['facts']['folder'])

        def apply():
            for name in MEDIA_TOOLS:
                subprocess.run([str(_tool(folder, name)), '-version'], check=True, capture_output=True, timeout=15)
            self.directory.mkdir(parents=True, exist_ok=True)
            gateway().write_json(self.directory / 'media-tools.json', {'folder': str(folder)})
            self._add_path(folder)
            if not all(shutil.which(name) for name in MEDIA_TOOLS):
                raise ProjectError('仍找不到 FFmpeg。', 409, code='media_tools_path')
        await asyncio.to_thread(apply)
        return {'undoable': True}

    def _undo_tools(self, receipt):
        saved = self.directory / 'media-tools.json'
        folder = gateway().read_json(saved)['folder']
        os.environ['PATH'] = os.pathsep.join(item for item in os.environ.get('PATH', '').split(os.pathsep) if item != folder)
        saved.unlink()

    @staticmethod
    def _add_path(folder):
        entries = os.environ.get('PATH', '').split(os.pathsep)
        if str(folder) not in entries:
            # Appended, so a working installation on PATH always wins.
            os.environ['PATH'] = os.pathsep.join([*filter(None, entries), str(folder)])

    def apply_saved(self) -> None:
        """Re-apply the one setting-like repair, for this process only."""
        try:
            folder = Path(gateway().read_json(self.directory / 'media-tools.json')['folder'])
        except (OSError, ValueError, KeyError, TypeError, ProjectError):
            return
        if not all(shutil.which(name) for name in MEDIA_TOOLS) and all(_tool(folder, name).is_file() for name in MEDIA_TOOLS):
            self._add_path(folder)

    # -- receipts and evidence ---------------------------------------------

    def _backup_folder(self, name, *, create=True):
        folder = self.directory / 'backups' / Path(name).name
        if create:
            folder.mkdir(parents=True)
        return folder

    def _append(self, receipt) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        with FileLock(self.directory / 'receipts.lock', timeout=5):
            with (self.directory / 'receipts.jsonl').open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(receipt, ensure_ascii=False) + '\n')
                stream.flush()
                os.fsync(stream.fileno())

    def receipts(self, limit=50) -> list[dict]:
        try:
            lines = (self.directory / 'receipts.jsonl').read_text(encoding='utf-8').splitlines()
        except FileNotFoundError:
            return []
        items = {}
        for line in lines:
            try:
                value = json.loads(line)
                if undone := value.get('undoOf'):
                    items[undone] = {**items[undone], 'undone': True, 'undoneAt': value['at'], 'undoable': False}
                else:
                    items[value['id']] = {**value, 'undone': False}
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # A torn last line never hides the readable receipts.
        return list(items.values())[-limit:][::-1]

    async def undo(self, receipt_id) -> dict:
        async with self.lock:
            receipt = next((item for item in await asyncio.to_thread(self.receipts, 10_000) if item['id'] == receipt_id), None)
            if receipt is None:
                raise ProjectError('找不到此修复记录。', 404, code='care_not_found')
            if not receipt['undoable'] or receipt['code'] not in self.undos:
                raise ProjectError('此修复不能还原。', 409, code='repair_undo_unavailable')
            await asyncio.to_thread(self.undos[receipt['code']], receipt)
            await asyncio.to_thread(self._append, dict(id=uuid4().hex, undoOf=receipt_id, at=_now()))
            return {**receipt, 'undone': True, 'undoable': False}

    def evidence(self, issue_id) -> dict:
        issue = next((item for item in self.scan() if item['id'] == issue_id), None)
        if issue is None:
            raise ProjectError('找不到此项目，可能已经解决。', 404, code='care_not_found')
        facts = {key: value for key, value in issue['facts'].items() if key not in {'folder', 'warning'}}
        return dict(app='XiaoGu Studio', base=f'OpenDirector {UPSTREAM}', version=self.version, platform=platform.platform(),
                    python=platform.python_version(), issue=dict(id=issue['id'], kind=issue['kind'], code=issue['code'], facts=facts),
                    ownerStopped=self.hold.held(issue['projectId']),
                    receipts=[{key: item.get(key) for key in ('at', 'status', 'errorType', 'errorCode', 'undone')}
                              for item in self.receipts() if item['issueId'] == issue_id][:5])

