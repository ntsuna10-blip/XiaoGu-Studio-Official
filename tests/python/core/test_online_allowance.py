"""Online work is sent only while the owner's allowance lasts; work on this computer never needs one.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
import asyncio
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from opendirector.application import online_allowance
from opendirector.application.creation.creation_generation import CreationGeneration
from opendirector.application.online_allowance import OnlineAllowance, is_online
from opendirector.domain.creation.harness_sources import HARNESS_PROTOCOL
from opendirector.domain.projects import ProjectError
from opendirector.infrastructure.creation_projects import CreationProjects
from opendirector.infrastructure.local_projects import LocalProjects
from opendirector.infrastructure.model_configs import ModelConfigs
from opendirector_api.main import create_app
from generation_helpers import command, new_project, prepared, settled
from test_pipeline import StubProvider

pytestmark = pytest.mark.cpu
HEADERS = {'X-OpenDirector-Request': '1'}


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.fixture(autouse=True)
def as_shipped(online_allowed, monkeypatch):
    monkeypatch.setattr(online_allowance, 'START', 0)


def config(projects, url='https://api.example.com/v1', connection='self_hosted'):
    return ModelConfigs(projects.local.repository).save('agent', url, 'test-agent', '',
        connection_type=connection, protocol='openai', auth_mode='none')


@pytest.mark.parametrize('url,connection,online', [
    ('http://127.0.0.1:8188/v1', 'self_hosted', False),
    ('http://localhost:8188/v1', 'self_hosted', False),
    ('http://[::1]:8188/v1', 'self_hosted', False),
    ('https://some-name.trycloudflare.com', 'self_hosted', True),
    ('http://192.168.1.20:8188', 'self_hosted', True),
    ('http://127.0.0.1.example.com/v1', 'self_hosted', True),
    ('http://localhost@example.com/v1', 'self_hosted', True),
    ('http://127.0.0.1:3000/v1', 'official', True),
    ('http://[broken', 'self_hosted', True),
    ('', 'self_hosted', True),
])
def test_the_address_decides_and_doubt_counts_as_online(url, connection, online):
    assert is_online({'url': url, 'connectionType': connection}) is online


def test_the_signed_in_assistant_is_not_counted():
    assert not is_online({'protocol': HARNESS_PROTOCOL, 'connectionType': 'official', 'url': ''})


def test_a_missing_record_allows_nothing_and_a_damaged_one_is_kept_and_allows_nothing(tmp_path):
    online = OnlineAllowance(tmp_path)
    assert online.read()['remaining'] == 0
    online.allow(3)
    assert online.read()['remaining'] == 3
    for damaged in ('{"version": 1, "rema', '[]', '{"version": 1, "remaining": 500, "used": []}',
                    '{"version": 1, "remaining": true, "used": []}'):
        online.path.write_text(damaged, encoding='utf-8')
        assert online.read()['remaining'] == 0
        with pytest.raises(ProjectError):
            online.spend([{'url': 'https://api.example.com', 'connectionType': 'official'}], 'job')
        assert online.path.read_text(encoding='utf-8') == damaged
    for count in (-1, 101, True, 2.0):
        with pytest.raises(ProjectError):
            online.allow(count)


@pytest.mark.anyio
async def test_nothing_online_is_recorded_or_sent_by_default_and_this_computer_still_works(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    provider = StubProvider()
    generation = CreationGeneration(projects, ModelConfigs(tmp_path), provider)
    with pytest.raises(ProjectError) as refused:
        await generation.execute(command(project, config(projects)), session=session)
    assert (refused.value.code, refused.value.status) == ('online_not_allowed', 409)
    assert not projects.snapshot(pid).jobs and provider.calls == []
    await generation.execute(command(project, config(projects, 'http://127.0.0.1:9/v1'), prompt='本机'), session=session)
    await settled(generation)
    assert provider.calls == ['本机'] and generation.online.read()['remaining'] == 0
    await generation.close()


@pytest.mark.anyio
async def test_work_stops_when_the_allowance_is_used_up(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    provider, online = StubProvider(), config(projects)
    generation = CreationGeneration(projects, ModelConfigs(tmp_path), provider)
    generation.online.allow(2)
    for prompt in ('一', '二'):
        await generation.execute(command(project, online, prompt=prompt), session=session)
        await settled(generation)
    with pytest.raises(ProjectError):
        await generation.execute(command(project, online, prompt='三'), session=session)
    assert provider.calls == ['一', '二'] and generation.online.read()['remaining'] == 0
    await generation.close()


@pytest.mark.anyio
async def test_queued_work_without_an_allowance_waits_for_the_owner_even_after_restarts(tmp_path):
    project = projects, pid, session = new_project(tmp_path)
    generation = CreationGeneration(projects, ModelConfigs(tmp_path), StubProvider())
    generation.online.allow(1)
    task, _, _ = prepared(generation, project, config(projects))  # Admitted, then the process died before sending it.
    generation.online.allow(0)
    for _ in range(2):
        provider = StubProvider()
        reopened = CreationGeneration(CreationProjects(LocalProjects(tmp_path)), ModelConfigs(tmp_path), provider)
        await reopened.start()
        await settled(reopened)
        job = reopened.get_job(pid, task['id'])
        assert provider.calls == [] and job.status == 'interrupted'
        assert job.errorDetails.providerCode == 'online_not_allowed'
        await reopened.close()
        reopened.online.allow(5)  # Allowing more later does not send old work by itself either.
    assert reopened.online.read()['remaining'] == 5


def test_only_an_open_editing_window_can_raise_the_allowance(tmp_path):
    projects, pid, session = new_project(tmp_path)
    with TestClient(create_app(LocalProjects(tmp_path)), headers=HEADERS) as client:
        assert client.get('/api/care').json()['online'] == {'remaining': 0}
        body = {'projectId': str(pid), 'count': 4}
        assert client.post('/api/care/online', json=body).status_code == 403
        assert not client.post('/api/care/online', json=body, headers={'X-OpenDirector-Session': str(uuid4())}).is_success
        assert client.get('/api/care').json()['online'] == {'remaining': 0}
        opened = client.put(f'/api/creation/sessions/{session}', json={'projectId': str(pid)})
        assert opened.is_success, opened.text
        owned = {'X-OpenDirector-Session': session}
        assert client.post('/api/care/online', json=body, headers=owned).json() == {'remaining': 4}
        for count in (101, -1, '4', 1.5):
            assert client.post('/api/care/online', json={**body, 'count': count}, headers=owned).status_code == 422
        assert client.get('/api/care').json()['online'] == {'remaining': 4}


def test_making_a_voice_online_needs_the_allowance(tmp_path):
    from test_voice_library import config as voice_config, library, wav
    value, sent = voice_config('moss-tts-1.5-flash'), []
    value.update(url='https://api.mosi.cn/v1', connectionType='api')

    def handle(request):
        sent.append(request.url.path)
        return httpx.Response(200, json={'id': 'cloud-id', 'name': 'Alice', 'object': 'audio.voice'})
    voices = library(value, handle)
    voices.online = OnlineAllowance(tmp_path)

    def create():
        return voices.create(value['id'], wav(), filename='sample.wav', name='Alice')
    with pytest.raises(ProjectError) as refused:
        create()
    assert refused.value.code == 'online_not_allowed' and sent == []
    voices.online.allow(1)
    assert create()['voiceId'] == 'cloud-id' and voices.online.read()['remaining'] == 0


def test_a_media_tool_that_needs_an_online_model_uses_one(tmp_path, monkeypatch):
    from dataclasses import replace
    from opendirector.application.media_tools.tool_operations import TOOLS
    from test_creation_canvas_service import make_project_case
    from test_creation_tool_drafts import make_prepared_case
    store, pid, session, service, value, *_ = make_prepared_case(make_project_case(tmp_path), monkeypatch)
    service.configs.save('image', 'http://fixture.invalid/v1', 'Qwen/Qwen-Image-2.1', '',
                         connection_type='self_hosted', protocol='openai')
    monkeypatch.setitem(TOOLS, 'outpaint', replace(TOOLS['outpaint'], requires=lambda _: ('image.edit',)))
    online = OnlineAllowance(store.state_dir)
    with pytest.raises(ProjectError) as refused:
        service._prepare(str(pid), value, session)
    assert refused.value.code == 'online_not_allowed' and service.list(str(pid)) == []
    online.allow(2)
    service._prepare(str(pid), value, session)
    assert online.read()['remaining'] == 1


def test_the_refusal_is_written_in_the_interface_language(tmp_path):
    from opendirector_api.localization import NATIVE_MESSAGES
    assert len(set(NATIVE_MESSAGES['online_not_allowed'])) == 5
