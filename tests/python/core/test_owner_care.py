"""Owner stop and known-fault repair: a stop survives restarts, a repair never resubmits, an undo restores the bytes.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
import asyncio
import json
import logging
import os
from pathlib import Path
import socket
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from opendirector.application.creation.creation_generation import CreationGeneration
from opendirector.application.creation.creation_pipeline import PipelineExecutor
from opendirector.application.owner_hold import OwnerHold
from opendirector.application.repair import ERROR_LIMIT, Repair
from opendirector.application.stop_control import StopControl
from opendirector.domain.projects import ProjectError
from opendirector.infrastructure.creation_projects import CreationProjects
from opendirector.infrastructure.creation_uploads import CreationUploads
from opendirector.infrastructure.local_projects import LocalProjects
from opendirector.infrastructure.model_configs import ModelConfigs
from opendirector.integrations.volcengine import VolcengineGeneration
from opendirector_api.main import create_app
from generation_helpers import command as generation_command, new_project, prepared, settled
from test_creation_assets import command, png, project_dir
from test_creation_canvas_service import send
from test_pipeline import StubProvider, _link, _make_text_node, parse_command

pytestmark = pytest.mark.cpu
HEADERS = {'X-OpenDirector-Request': '1'}


@pytest.fixture
def anyio_backend():
    return 'asyncio'


class NoWork:
    """A service with nothing running: the tests here exercise generation and pipelines."""
    def __init__(self):
        self.jobs, self.workers = {}, {}

    def list(self, project_id):
        return []

    async def stop_for_owner(self, project_ids):
        return []


class Studio:
    def __init__(self, projects, provider, configs=None):
        self.projects, self.configs = projects, configs or ModelConfigs(projects.local.repository)
        self.generation = CreationGeneration(projects, self.configs, provider)
        self.pipelines = PipelineExecutor(projects, self.generation, self.configs)
        self.generation.pipelines = self.pipelines
        self.hold = OwnerHold(projects.state_dir)
        self.stop = StopControl(self.hold, projects=projects, generation=self.generation, pipelines=self.pipelines,
                                tools=NoWork(), workshop=NoWork())
        self.repair = Repair(projects.state_dir, projects=projects, generation=self.generation, configs=self.configs,
                             hold=self.hold, version='test')

    async def __aenter__(self):
        await self.generation.start()
        await self.pipelines.start()
        await self.stop.enforce()
        return self

    async def __aexit__(self, *error):
        await self.pipelines.close()
        await self.generation.close()


def agent_config(projects):
    return ModelConfigs(projects.local.repository).save('agent', 'http://127.0.0.1:12345/v1', 'test-agent', '',
        connection_type='self_hosted', protocol='openai', auth_mode='none')


async def until(condition):
    for _ in range(300):
        if condition():
            return
        await asyncio.sleep(.01)
    raise AssertionError('Condition was not reached')


# -- owner stop ----------------------------------------------------------------

@pytest.mark.anyio
async def test_stopped_job_is_not_relaunched_after_restart_and_continue_starts_nothing(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    config, provider = agent_config(projects), StubProvider(gate=asyncio.Event())
    async with Studio(projects, provider) as studio:
        receipt = await studio.generation.execute(generation_command(project, config), session=session)
        await until(lambda: provider.calls)
        result = await studio.stop.stop()
        assert [item['kind'] for item in result['results']] == ['generation']
        job = studio.generation.get_job(pid, receipt.jobIds[0])
        assert job.cancelRequested and not studio.stop.activity()['generations']
        with pytest.raises(ProjectError) as refused:
            await studio.generation.execute(generation_command(project, config, prompt='另一个'), session=session)
        assert refused.value.code == 'owner_stopped'

    reopened, second = CreationProjects(LocalProjects(tmp_path)), StubProvider()
    async with Studio(reopened, second) as studio:
        await asyncio.sleep(.1)
        assert second.calls == [] and studio.stop.status()['all']['action'] == 'stop'
        lifted = await studio.stop.resume()
        await asyncio.sleep(.1)
        assert second.calls == [] and not studio.hold.held(pid)
        assert [item['id'] for item in lifted['stopped']] == [str(receipt.jobIds[0])]
        assert lifted['stopped'][0]['continuation'] == 'new_run'
        await studio.generation.execute(generation_command((reopened, pid, session), config, prompt='新的'), session=session)
        await settled(studio.generation)
        assert second.calls == ['新的']


@pytest.mark.anyio
async def test_queued_work_from_a_crash_stays_put_while_stopped(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    config = agent_config(projects)
    generation = CreationGeneration(projects, ModelConfigs(tmp_path), StubProvider())
    task, _, _ = prepared(generation, project, config)  # Admitted, then the process died before launching it.
    OwnerHold(projects.state_dir).place()
    provider = StubProvider()
    async with Studio(CreationProjects(LocalProjects(tmp_path)), provider) as studio:
        await asyncio.sleep(.1)
        assert provider.calls == []
        assert studio.generation.get_job(pid, task['id']).cancelRequested
        assert [item['id'] for item in studio.stop.status()['stopped']] == [task['id']]


@pytest.mark.anyio
async def test_running_pipeline_stops_and_cannot_be_resumed_retried_or_started_while_held(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    config, provider = agent_config(projects), StubProvider(gate=asyncio.Event())
    first, _ = _make_text_node(project, config, 'first')
    second, spec = _make_text_node(project, config, 'second')
    _link(project, first, second, spec)

    def request(kind, **payload):
        return parse_command(dict(type=kind, projectId=str(pid), commandId=str(uuid4()), payload=payload))
    scope = {'kind': 'from_node', 'itemId': str(first.id)}
    async with Studio(projects, provider) as studio:
        receipt = await studio.generation.execute(request('pipeline.start', scope=scope), session=session)
        execution = str(receipt.pipelineExecutionId)
        await until(lambda: provider.calls)
        result = await studio.stop.stop(pid)
        assert 'pipeline' in {item['kind'] for item in result['results']}
        assert (await studio.pipelines.status(pid, execution))['status'] == 'cancelled'
        for refused in (request('pipeline.start', scope=scope), request('pipeline.resume', executionId=execution),
                        request('pipeline.retry', executionId=execution)):
            with pytest.raises(ProjectError) as error:
                await studio.generation.execute(refused, session=session)
            assert error.value.code == 'owner_stopped'
        assert provider.calls == ['first']
    restarted = StubProvider()
    async with Studio(CreationProjects(LocalProjects(tmp_path)), restarted) as studio:
        await asyncio.sleep(.1)
        assert restarted.calls == []
        await studio.stop.resume(pid)
        await asyncio.sleep(.1)
        assert restarted.calls == []


@pytest.mark.anyio
async def test_cancel_and_halt_are_different_from_stop(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    config, gate = agent_config(projects), asyncio.Event()
    provider = StubProvider(gate=gate)
    async with Studio(projects, provider) as studio:
        # Cancel: running work ends, new work is welcome.
        cancelled = await studio.generation.execute(generation_command(project, config, prompt='取消'), session=session)
        await until(lambda: provider.calls)
        await studio.stop.stop(pid, 'cancel')
        assert studio.generation.get_job(pid, cancelled.jobIds[0]).cancelRequested and not studio.hold.held(pid)
        # Halt: running work finishes, new work is refused.
        running = await studio.generation.execute(generation_command(project, config, prompt='完成'), session=session)
        await until(lambda: len(provider.calls) == 2)
        await studio.stop.stop(pid, 'halt')
        with pytest.raises(ProjectError):
            await studio.generation.execute(generation_command(project, config, prompt='拒绝'), session=session)
        gate.set()
        await settled(studio.generation)
        assert studio.generation.get_job(pid, running.jobIds[0]).status == 'succeeded'
        assert provider.calls == ['取消', '完成']
    with pytest.raises(ProjectError):
        await studio.stop.stop(pid, 'pretend')


@pytest.mark.anyio
async def test_stop_of_one_project_leaves_the_other_alone(tmp_path):
    projects, pid, session = new_project(tmp_path)
    other = uuid4()
    assert send(projects, other, 'project.create', name='另一个').status == 'applied'
    hold = OwnerHold(projects.state_dir)
    hold.place(pid)
    assert hold.held(pid) and not hold.held(other) and not hold.held()
    hold.place()
    with pytest.raises(ProjectError) as error:
        hold.lift(pid)
    assert error.value.code == 'owner_stop_all_active' and hold.held(other)


@pytest.mark.anyio
async def test_unreadable_stop_file_counts_as_stopped_and_is_kept(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    hold = OwnerHold(projects.state_dir)
    hold.path.write_text('{"version": 1, "all"', encoding='utf-8')
    provider = StubProvider()
    async with Studio(projects, provider) as studio:
        with pytest.raises(ProjectError) as error:
            await studio.generation.execute(generation_command(project, agent_config(projects)), session=session)
        assert error.value.code == 'owner_stopped' and studio.stop.status()['unreadable']
        await studio.stop.resume()
        assert not hold.held(pid)
    kept, = projects.state_dir.glob('owner-stop.unreadable-*.json')
    assert kept.read_text(encoding='utf-8') == '{"version": 1, "all"'


@pytest.fixture
def remote(tmp_path):
    """A provider whose task is known but whose status endpoint is down until ``healthy``."""
    project = projects, pid, session = new_project(tmp_path)
    configs = ModelConfigs(tmp_path)
    config = configs.save('image', 'https://ark.test', 'image', 'private')
    state = dict(posts=0, healthy=True)

    def handle(request):
        if request.method == 'POST':
            state['posts'] += 1
            return httpx.Response(200, json={'data': [{'url': 'https://cdn.test/result.png'}]})
        return httpx.Response(200, content=png()) if state['healthy'] else httpx.Response(503)
    return project, configs, config, state, lambda: VolcengineGeneration(
        projects, httpx.MockTransport(handle), poll_interval=0, retry_delays=(0, 0))


async def interrupted(remote):
    """Generated remotely and paid for, but the result was never downloaded."""
    project, configs, config, state, provider = remote
    state['healthy'] = False
    generation = CreationGeneration(project[0], configs, provider())
    task, pinned, private = prepared(generation, project, config)
    generation._launch(task, pinned, private)
    await settled(generation)
    await generation.close()
    state['healthy'] = True
    job, = project[0].snapshot(project[1]).jobs
    assert state['posts'] == 1 and job.resumeAllowed and job.recovery in {'remote', 'download'}
    return task['id']


@pytest.mark.anyio
async def test_uncollected_result_is_fetched_once_without_submitting_again(remote, public_cdn):
    task_id = await interrupted(remote)
    (projects, pid, _), configs, _, state, provider = remote
    studio = Studio(projects, provider(), configs)
    issue, = [item for item in studio.repair.scan() if item['code'] == 'uncollected_result']
    assert issue['id'] == f'uncollected_result:{task_id}' and issue['kind'] == 'known_safe_reversible'
    receipt, = [item for item in await studio.repair.run() if item['issueId'] == issue['id']]
    assert receipt['status'] == 'verified_fixed' and state['posts'] == 1
    assert len(projects.snapshot(pid).assets) == 1
    assert (await studio.repair.run([issue['id']]))[0]['status'] == 'no_change'
    assert state['posts'] == 1
    await studio.generation.close()


@pytest.mark.anyio
async def test_repair_does_not_collect_under_an_owner_stop(remote, public_cdn):
    task_id = await interrupted(remote)
    (projects, pid, _), configs, _, state, provider = remote
    studio = Studio(projects, provider(), configs)
    studio.hold.place(pid)
    issues = studio.repair.scan()
    assert not [item for item in issues if item['code'] == 'uncollected_result']
    assert [item['kind'] for item in issues if item['code'] == 'owner_stopped'] == ['blocked_human_or_guard']
    await studio.repair.run()
    await studio.repair.run([f'uncollected_result:{task_id}', f'owner_stopped:{pid}'])
    assert studio.hold.held(pid) and projects.snapshot(pid).assets == () and state['posts'] == 1
    await studio.generation.close()


@pytest.mark.anyio
async def test_unknown_submission_is_reported_and_never_repaired(tmp_path):
    project = projects, pid, _ = new_project(tmp_path)
    configs = ModelConfigs(tmp_path)
    config, posts = configs.save('image', 'https://ark.test', 'image', 'private'), []

    def handle(request):
        posts.append(request)
        raise httpx.ReadTimeout('lost', request=request)
    studio = Studio(projects, VolcengineGeneration(projects, httpx.MockTransport(handle), retry_delays=(0, 0)), configs)
    task, pinned, private = prepared(studio.generation, project, config)
    studio.generation._launch(task, pinned, private)
    await settled(studio.generation)
    issue, = [item for item in studio.repair.scan() if item['code'] == 'submission_unknown']
    assert issue['kind'] == 'unknown_unverified'
    assert (await studio.repair.run([issue['id']]))[0]['status'] == 'blocked'
    await studio.repair.run()
    assert len(posts) == 1
    await studio.generation.close()


# -- media, journals and undo ----------------------------------------------------

def add_picture(projects, pid, session, name='frame.png', data=None):
    writer = CreationUploads(projects).begin(pid, uuid4(), session, name)
    try:
        writer.write(data or png())
        info = writer.finish()
    finally:
        writer.abort()
    assert projects.execute(command(pid, 'asset.import', uploadHandle=info.id, name=name, expectedKind=info.kind), session=session).status == 'applied'
    return projects.snapshot(pid).assets[-1]


@pytest.fixture
def pictures(tmp_path):
    projects, pid, session = new_project(tmp_path)
    other, second = uuid4(), str(uuid4())
    assert send(projects, other, 'project.create', name='备份工程').status == 'applied'
    projects.open(other, second)
    asset, twin = add_picture(projects, pid, session), add_picture(projects, other, second)
    assert asset.fingerprint == twin.fingerprint
    studio = Studio(projects, StubProvider())
    return studio, pid, asset, project_dir(projects, pid) / 'assets' / str(asset.id), project_dir(projects, other) / 'assets' / str(twin.id)


@pytest.mark.anyio
@pytest.mark.parametrize('damage', ['missing', 'truncated', 'same_size'])
async def test_media_is_restored_from_an_identical_copy_and_undo_returns_the_original_bytes(pictures, damage):
    studio, pid, asset, path, twin = pictures
    original = path.read_bytes()
    before = None if damage == 'missing' else original[:20] if damage == 'truncated' else bytes(len(original))
    path.unlink() if before is None else path.write_bytes(before)
    issue_id, history = f'media_restorable:{pid}:{asset.id}', studio.projects.snapshot(pid).project.revision
    assert (issue_id in {item['id'] for item in studio.repair.scan()}) == (damage != 'same_size')
    assert issue_id in {item['id'] for item in studio.repair.scan(deep=True)}
    receipt, = await studio.repair.run([issue_id])
    assert receipt['status'] == 'verified_fixed' and receipt['undoable']
    assert path.read_bytes() == twin.read_bytes() == original
    assert studio.projects.snapshot(pid).project.revision == history
    undone = await studio.repair.undo(receipt['id'])
    assert undone['undone'] and (path.read_bytes() == before if before is not None else not path.exists())
    assert twin.read_bytes() == original
    with pytest.raises(ProjectError):
        await studio.repair.undo(receipt['id'])


@pytest.mark.anyio
async def test_undo_refuses_when_the_file_changed_after_the_repair(pictures):
    studio, pid, asset, path, _ = pictures
    path.unlink()
    receipt, = await studio.repair.run([f'media_restorable:{pid}:{asset.id}'])
    path.write_bytes(b'newer work')
    with pytest.raises(ProjectError) as error:
        await studio.repair.undo(receipt['id'])
    assert error.value.code == 'repair_undo_changed' and path.read_bytes() == b'newer work'


@pytest.mark.anyio
async def test_media_without_an_identical_copy_is_reported_only(pictures):
    studio, pid, asset, path, twin = pictures
    path.unlink()
    twin.write_bytes(bytes(twin.stat().st_size))  # Right name and size, wrong content: not a copy.
    issue_id = f'media_no_copy:{pid}:{asset.id}'
    assert issue_id in {item['id'] for item in studio.repair.scan()}
    await studio.repair.run()
    assert (await studio.repair.run([issue_id]))[0]['status'] == 'blocked' and not path.exists()


@pytest.mark.anyio
async def test_failed_restore_leaves_the_original_and_a_receipt(pictures, monkeypatch):
    studio, pid, asset, path, _ = pictures
    path.write_bytes(b'damaged')

    def fail(*args, **kwargs):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr('opendirector.application.repair.shutil.copyfile', fail)
    receipt, = await studio.repair.run([f'media_restorable:{pid}:{asset.id}'])
    assert receipt['status'] == 'failed' and receipt['errorType'] == 'OSError'
    assert path.read_bytes() == b'damaged' and [file.name for file in path.parent.iterdir()] == [path.name]
    assert studio.repair.receipts()[0]['id'] == receipt['id']


@pytest.mark.anyio
async def test_interrupted_commit_is_finished_from_its_own_journal(tmp_path):
    from opendirector.infrastructure.creation_records import CommitIntent
    projects, pid, session = new_project(tmp_path)

    def crash(stage):
        if stage == 'journaled':
            raise OSError('power loss')
    projects._checkpoint = crash
    with pytest.raises(OSError):
        add_picture(projects, pid, session)
    del projects._checkpoint
    studio = Studio(projects, StubProvider())
    assert projects.pending_commits() == [str(pid)]
    journal = (projects.intents / f'{pid}.json').read_bytes()
    assert CommitIntent.model_validate(json.loads(journal))
    receipts = [item for item in await studio.repair.run() if item['code'] == 'pending_commit']
    # The scan itself may already have settled it through native recovery; either way one asset exists once.
    assert all(item['status'] in {'verified_fixed', 'no_change'} for item in receipts)
    assert projects.pending_commits() == [] and len(projects.snapshot(pid).assets) == 1


@pytest.mark.anyio
async def test_media_tools_are_found_in_a_known_folder_and_the_repair_can_be_undone(tmp_path, monkeypatch):
    if os.name == 'nt':
        pytest.skip('uses a POSIX shebang')
    projects, *_ = new_project(tmp_path / 'workspace')
    tools, empty = tmp_path / 'tools', tmp_path / 'empty'
    tools.mkdir(), empty.mkdir()
    for name in ('ffmpeg', 'ffprobe'):
        (tools / name).write_text('#!/bin/sh\nexit 0\n')
        (tools / name).chmod(0o755)
    monkeypatch.setenv('PATH', str(empty))
    monkeypatch.setattr('opendirector.application.repair.known_media_folders', lambda: [tools])
    studio = Studio(projects, StubProvider())
    receipt, = [item for item in await studio.repair.run() if item['code'] == 'media_tools_path']
    assert receipt['status'] == 'verified_fixed' and os.environ['PATH'].endswith(str(tools))
    os.environ['PATH'] = str(empty)
    studio.repair.apply_saved()
    assert str(tools) in os.environ['PATH']
    await studio.repair.undo(receipt['id'])
    assert os.environ['PATH'] == str(empty)
    assert 'media_tools_path' in {item['code'] for item in studio.repair.scan()}


def test_reports_disk_service_text_and_duplicates_without_repairing(tmp_path, monkeypatch):
    projects, pid, session = new_project(tmp_path, '标题\ufffd坏字')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    ModelConfigs(tmp_path).save('agent', f'http://127.0.0.1:{port}/v1', 'local', '', connection_type='self_hosted',
                                protocol='openai', auth_mode='none')
    ModelConfigs(tmp_path).save('image', 'https://remote.invalid', 'image', 'private')
    studio = Studio(projects, StubProvider())
    monkeypatch.setattr('opendirector.application.repair.LOW_DISK_BYTES', 2 ** 80)
    issues = {item['code']: item for item in studio.repair.scan()}
    assert issues['disk_low']['kind'] == issues['local_service_offline']['kind'] == issues['broken_text']['kind'] == 'blocked_human_or_guard'
    assert issues['local_service_offline']['facts'] == {'address': f'127.0.0.1:{port}', 'models': 1}
    assert issues['broken_text']['facts'] == {'place': 'project', 'count': 1}


def test_unknown_errors_keep_no_message_and_are_deduplicated(tmp_path):
    projects, *_ = new_project(tmp_path)
    studio = Studio(projects, StubProvider())
    log = logging.getLogger('opendirector.test_owner_care')
    log.addHandler(studio.repair.errors)
    try:
        for secret in ('sk-first', 'sk-second'):
            try:
                projects.snapshot(uuid4())
            except ProjectError as error:
                error.args = (f'{secret} C:\\Users\\private\\script.txt',)
                log.exception('A prompt with %s', secret)
        for index in range(ERROR_LIMIT + 5):
            log.error('x', exc_info=(kind := type(f'Fault{index}', (Exception,), {}), kind('private'), None))
    finally:
        log.removeHandler(studio.repair.errors)
    text = studio.repair.errors.file.read_text(encoding='utf-8')
    assert 'sk-' not in text and 'private' not in text and 'prompt' not in text.lower()
    assert len(studio.repair.errors.read()) == ERROR_LIMIT
    studio.repair.errors.file.write_text('[]')
    try:
        projects.snapshot(uuid4())
    except ProjectError as error:
        studio.repair.errors.add(error)
        studio.repair.errors.add(error)
    item, = studio.repair.errors.read()
    assert item['count'] == 2 and item['location'].startswith('opendirector/') and item['type'] == 'ProjectError'
    bundle = studio.repair.evidence(f"unknown_error:{item['id']}")
    assert bundle['issue']['facts']['location'] == item['location'] and str(tmp_path) not in json.dumps(bundle)


# -- the running application -------------------------------------------------------

def test_api_and_cli_round_trip_refuses_tools_and_assistant_while_stopped(tmp_path):
    projects, pid, session = new_project(tmp_path)
    asset = add_picture(projects, pid, session)
    with TestClient(create_app(LocalProjects(tmp_path)), headers=HEADERS) as client:
        assert client.get('/api/care').json()['stop']['all'] is None
        assert client.post('/api/care/stop', json={}).status_code == 200
        base = f'/api/creation/projects/{pid}'
        opened = client.put(f'/api/creation/sessions/{session}', json={'projectId': str(pid)})
        assert opened.is_success, opened.text
        owned = {'X-OpenDirector-Session': session}
        for path, body in (
            ('/tool-tasks', dict(id=str(uuid4()), tool='image-crop', sourceAssetIds=[str(asset.id)], parameters={})),
            ('/assistant/turns', dict(id=str(uuid4()), text='继续')),
            ('/assistant/messages', dict(id=str(uuid4()), text='继续')),
        ):
            refused = client.post(base + path, headers=owned, json=body)
            assert (refused.status_code, refused.json().get('code')) == (409, 'owner_stopped'), refused.text
        status = client.get('/api/care', params={'scan': False}).json()
        assert status['stop']['all']['action'] == 'stop' and 'issues' not in status
        english = client.post('/api/care/undo', json={'receiptId': '0' * 32}, headers={'Accept-Language': 'en-US'})
        assert english.status_code == 404 and english.json()['detail'].startswith('This item was not found')
        assert client.post('/api/care/continue', json={}).json()['stopped'] == []
        assert client.get('/api/care', params={'scan': False}).json()['stop']['all'] is None
        assert client.post('/api/care/stop', json={'action': 'erase'}).status_code == 422


@pytest.mark.anyio
async def test_native_stop_keeps_exact_scope_and_resume_only_lifts_hold(tmp_path):
    projects, pid, session = new_project(tmp_path)
    studio = Studio(projects, StubProvider())
    job, calls = uuid4(), []

    def native(scope, target, *, recheck):
        calls.append((scope, target, recheck))
        return dict(projectId=str(scope), promptId=str(target), state='cancelled' if recheck else 'unconfirmed')

    studio.stop.native_job = native
    try:
        await studio.stop.stop(pid, 'halt')
        await studio.stop.resume(pid)
        assert not calls
        result = await studio.stop.stop(pid, native=(pid, job))
        assert calls == [(pid, job, False)]
        item, = result['results']
        assert (item['kind'], item['id'], item['outcome'], item['continuation']) == (
            'native', str(job), 'unconfirmed', 'none')
        assert studio.stop.status()['stopped'] == [item]
        with pytest.raises(ProjectError):
            await studio.stop.stop(pid, 'recheck', native=(pid, uuid4()))
        with pytest.raises(ProjectError):
            await studio.stop.stop(pid, 'recheck')
        previous = studio.hold.read()['projects']
        checked = await studio.stop.stop(pid, 'recheck', native=(pid, job))
        assert checked['results'] == [{**item, 'outcome': 'stopped'}]
        assert studio.hold.read()['projects'] == previous and studio.hold.held(pid)
        studio.hold.record([item])  # A late unknown must not downgrade a terminal answer.
        assert studio.stop.status()['stopped'] == checked['results']
        with pytest.raises(ProjectError):
            await studio.stop.stop(pid, 'recheck', native=(pid, job))
        await studio.stop.resume(pid)
        studio.hold.record(checked['results'])  # A late reply after Continue must not restore the hold.
        assert not studio.hold.held(pid) and not studio.stop.status()['stopped']
        assert calls == [(pid, job, False), (pid, job, True)]
    finally:
        projects.local.release(session)


@pytest.mark.anyio
async def test_receipt_recovery_restores_only_missing_bytes_and_preserves_racing_file(tmp_path, monkeypatch):
    import hashlib

    from opendirector.ports.gateway import gateway

    projects, pid, session = new_project(tmp_path)
    studio = Studio(projects, StubProvider())
    source = tmp_path / 'original.png'
    data = png()
    source.write_bytes(data)
    library = studio.generation.assets
    receipt = 'a' * 64
    prompt = str(uuid4())

    def reader(*_, choice=None):
        return source, 'image', hashlib.sha256(data).hexdigest(), prompt

    try:
        result = library.recover_take(pid, session, 'original.json', receipt, reader=reader)
        before = projects.snapshot(pid)
        asset, = before.assets
        target = project_dir(projects, pid) / 'assets' / str(result['assetId'])
        target.unlink()
        with pytest.raises(ProjectError):
            library.recover_take(pid, session, 'other.json', 'b' * 64, reader=reader,
                                 restore_missing=lambda *_: pytest.fail('different receipt'))
        assert not target.exists()
        publish = gateway().rename_path

        def raced(temporary, destination):
            assert destination == target
            target.write_bytes(b'newer work')
            publish(temporary, destination)

        with monkeypatch.context() as patch:
            patch.setattr(gateway(), 'rename_path', raced)
            with pytest.raises(ProjectError):
                await studio.repair.restore_native(asset, source, session)
        assert target.read_bytes() == b'newer work'
        assert studio.repair.receipts()[0]['status'] == 'failed'
        target.unlink()
        await studio.repair.restore_native(asset, source, session)
        repaired = studio.repair.receipts()[0]
        assert repaired['undoable'] and repaired['status'] == 'verified_fixed'
        assert target.read_bytes() == source.read_bytes() == data
        assert str(tmp_path) not in json.dumps(repaired)
        await studio.repair.undo(repaired['id'])
        assert not target.exists() and source.read_bytes() == data
        assert (studio.repair.directory / 'backups' / repaired['id'] / 'recovered').read_bytes() == data
        assert projects.snapshot(pid) == before
    finally:
        projects.local.release(session)


@pytest.mark.anyio
async def test_stop_without_attachment_then_cancel_only_the_requested_job_under_hold(tmp_path, monkeypatch):
    projects, pid, session = new_project(tmp_path)
    studio = Studio(projects, StubProvider())
    job, calls = uuid4(), []

    def native(scope, target=None, *, recheck=False):
        if target is not None:
            calls.append((scope, target, recheck))
        return dict(projectId=str(scope), promptId=str(job), state='cancelled' if recheck else 'unconfirmed')

    studio.stop.native_job = native
    try:
        await studio.stop.stop(pid)
        previous = studio.hold.read()
        assert not previous['records'] and not calls
        monkeypatch.setattr(studio.stop, '_sweep', lambda *_a, **_k: pytest.fail('second sweep'))
        with pytest.raises(ProjectError):
            await studio.stop.stop(pid, 'cancel_native', native=(pid, uuid4()))
        assert not calls and studio.hold.read() == previous
        attempts = await asyncio.gather(*(studio.stop.stop(pid, 'cancel_native', native=(pid, job))
                                          for _ in range(2)), return_exceptions=True)
        refused, = [r for r in attempts if isinstance(r, ProjectError)]
        # The other window may still be dispatching or have already recorded its attempt.
        assert refused.code in {'native_in_flight', 'native_conflict'}
        result, = [r for r in attempts if isinstance(r, dict)]
        assert calls == [(pid, job, False)]
        assert studio.hold.read()['records'] == result['results']
        assert result['results'][0]['outcome'] == 'unconfirmed'
        assert studio.hold.read()['projects'] == previous['projects']
        await studio.stop.stop(pid, 'recheck', native=(pid, job))
        assert studio.hold.read()['records'][0]['outcome'] == 'stopped'
        assert studio.hold.read()['projects'] == previous['projects']
        await studio.stop.resume(pid)
        with pytest.raises(ProjectError):
            await studio.stop.stop(pid, 'cancel_native', native=(pid, job))
        assert calls == [(pid, job, False), (pid, job, True)]
    finally:
        projects.local.release(session)


@pytest.mark.anyio
@pytest.mark.parametrize('state,expected', [('cancelled', 'stopped'), ('finished', 'finished')])
async def test_owner_can_retry_only_an_unconfirmed_native_stop_under_hold(tmp_path, state, expected):
    from threading import Event

    projects, pid, session = new_project(tmp_path)
    studio = Studio(projects, StubProvider())
    job, entered, finish = uuid4(), Event(), Event()
    calls = []

    def native(scope, target=None, *, recheck=False):
        assert scope == pid and not recheck
        if target is None:
            return dict(projectId=str(pid), promptId=str(job), state='unconfirmed')
        assert target == job
        if not calls:
            calls.append('queue timeout')
            raise TimeoutError
        calls.append('retry')
        entered.set()
        assert finish.wait(5)
        return dict(projectId=str(pid), promptId=str(job), state=state)

    studio.stop.native_job = native

    async def retry(target=job):
        return await studio.stop.stop(pid, 'retry_native', native=(pid, target))

    try:
        result = await studio.stop.stop(pid, native=(pid, job))
        assert result['results'][0]['outcome'] == 'unconfirmed'
        held = studio.hold.read()['projects']
        with pytest.raises(ProjectError):
            await retry(uuid4())
        attempt = asyncio.create_task(retry())
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            with pytest.raises(ProjectError) as racing:
                await retry()
            assert racing.value.code == 'native_in_flight'
        finally:
            finish.set()
        assert (await attempt)['results'][0]['outcome'] == expected
        with pytest.raises(ProjectError) as terminal:
            await retry()
        assert terminal.value.code == 'native_conflict' and calls == ['queue timeout', 'retry']
        assert studio.hold.read()['projects'] == held
        assert studio.hold.read()['records'][0]['outcome'] == expected
    finally:
        finish.set()
        projects.local.release(session)


def test_a_brand_new_workspace_can_be_checked_before_the_first_work(tmp_path):
    from fastapi.testclient import TestClient
    from opendirector.infrastructure.local_projects import LocalProjects
    from opendirector_api.main import create_app

    with TestClient(create_app(LocalProjects(tmp_path / 'new')), headers={'X-OpenDirector-Request': '1'}) as client:
        response = client.get('/api/care')
        assert response.status_code == 200, response.text
