"""Comfy Router images: one paid request per job, and the key never leaves Comfy's address.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
import json

import httpx
import pytest

from generation_helpers import new_project, prepared, settled
from opendirector.application.creation.creation_generation import CreationGeneration
from opendirector.application.online_allowance import is_online
from opendirector.domain.projects import ProjectError
from opendirector.infrastructure.model_configs import ModelConfigs
from opendirector.integrations.model_capabilities import read_service_models
from opendirector.integrations.providers import GenerationProviders
from opendirector_api.localization import ENGLISH_BY_CODE
from test_openrouter import make_image_bytes

pytestmark = [pytest.mark.cpu, pytest.mark.anyio]
SECRET = 'comfyui-synthetic-secret'
BASE = 'https://api.comfy.org'
MODEL = f'{BASE}/v2/models/bfl/flux-2-pro'
PICTURE = 'https://cdn.test/result?sig=signed'
SIZE = dict(size='1920x1088', aspectRatio='16:9')


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.fixture(autouse=True)
def cdn(public_cdn):
    pass


class Comfy:
    """A stand-in for Comfy. Nothing here reaches the network."""

    def __init__(self, *states, submit=None, lose_submit=False):
        self.states, self.submit, self.lose_submit = list(states), submit, lose_submit
        self.posts, self.polls, self.cancelled = [], 0, 0
        self.picture = make_image_bytes('gold', 'PNG', (1920, 1088))

    def __call__(self, request):
        if request.headers['host'] == 'cdn.test':
            assert 'authorization' not in request.headers
            return httpx.Response(200, content=self.picture)
        assert request.headers['authorization'] == f'Bearer {SECRET}'
        url = str(request.url)
        if request.method == 'POST' and url == f'{MODEL}/requests':
            self.posts.append(request)
            if self.lose_submit:
                raise httpx.ReadTimeout('lost', request=request)
            return self.submit or httpx.Response(201, json={'request_id': 'req-1', 'status': 'IN_QUEUE'})
        if request.method == 'PUT' and url == f'{MODEL}/requests/req-1/cancel':
            self.cancelled += 1
            return httpx.Response(202, json={'status': 'CANCELLATION_REQUESTED'})
        if url == f'{MODEL}/requests/req-1/status':
            self.polls += 1
            state = self.states.pop(0) if self.states else {'status': 'COMPLETED'}
            return httpx.Response(200, json=state)
        assert url == f'{MODEL}/requests/req-1'
        return httpx.Response(200, json={'id': 'x', 'status': 'Ready', 'result': {'sample': PICTURE}})


def start(tmp_path, comfy):
    project = new_project(tmp_path)
    configs = ModelConfigs(tmp_path)
    model = configs.save('image', BASE, 'bfl/flux-2-pro', SECRET, protocol='comfy_router')
    return project, configs, model, runner_for(project[0], configs, comfy)


def runner_for(projects, configs, comfy):
    runner = CreationGeneration(projects, configs)
    runner.provider = GenerationProviders(runner.store, httpx.MockTransport(comfy), 0, ())
    return runner


async def run(tmp_path, comfy):
    project, _, model, runner = start(tmp_path, comfy)
    projects, pid, _ = project
    value, _, _ = prepared(runner, project, model, kind='image', parameters=SIZE)
    try:
        await runner.start()
        await runner.recover(pid, value['id'])
        await settled(runner)
    finally:
        await runner.close()
    return value, projects.snapshot(pid)


async def test_a_picture_is_sent_once_and_saved_in_the_work(tmp_path):
    comfy = Comfy({'status': 'IN_QUEUE', 'queue_position': 0}, {'status': 'IN_PROGRESS'})
    value, snapshot = await run(tmp_path, comfy)
    job = snapshot.jobs[-1]
    assert job.status == 'succeeded' and job.adopted and job.externalTaskId == 'req-1'
    assert (snapshot.assets[0].metadata.width, snapshot.assets[0].metadata.height) == (1920, 1088)
    request, = comfy.posts
    assert request.headers['idempotency-key'] == str(value['id'])
    body = json.loads(request.content)
    assert body.pop('prompt')
    # The owner's words are sent as written; Comfy's rewriting is turned off.
    assert body == {'width': 1920, 'height': 1088, 'output_format': 'png', 'disable_pup': True}


async def test_a_late_result_is_collected_without_paying_again(tmp_path):
    comfy = Comfy({'status': 'COMPLETED', 'error_type': 'deadline_exceeded'})
    project, configs, model, runner = start(tmp_path, comfy)
    projects, pid, _ = project
    value, _, _ = prepared(runner, project, model, kind='image', parameters=SIZE)
    await runner.start()
    await runner.recover(pid, value['id'])
    await settled(runner)
    await runner.close()
    job = projects.snapshot(pid).jobs[-1]
    assert job.status != 'succeeded' and job.recovery == 'remote'
    again = runner_for(projects, configs, comfy)
    try:
        await again.recover(pid, value['id'], explicit=True)
        await settled(again)
    finally:
        await again.close()
    assert projects.snapshot(pid).jobs[-1].status == 'succeeded'
    assert len(comfy.posts) == 1


async def test_no_credit_and_refusals_are_reported_and_never_resent(tmp_path):
    empty = Comfy(submit=httpx.Response(402, json={'detail': 'no credits', 'error_type': 'insufficient_credits'}))
    _, snapshot = await run(tmp_path / 'empty', empty)
    assert snapshot.jobs[-1].status == 'failed' and snapshot.jobs[-1].errorDetails.category == 'quota'
    refused = Comfy({'status': 'COMPLETED', 'error_type': 'content_policy_violation'})
    _, snapshot = await run(tmp_path / 'refused', refused)
    assert snapshot.jobs[-1].errorDetails.providerStatus == 'failed'
    assert snapshot.jobs[-1].errorDetails.category == 'input'
    lost = Comfy(lose_submit=True)
    _, snapshot = await run(tmp_path / 'lost', lost)
    assert snapshot.jobs[-1].errorDetails.category == 'submission_unknown'
    assert snapshot.jobs[-1].recovery == 'review'
    assert len(empty.posts) == len(refused.posts) == len(lost.posts) == 1


async def test_only_comfys_own_address_and_the_known_model_are_accepted(tmp_path):
    configs = ModelConfigs(tmp_path)
    saved = configs.save('image', BASE, 'bfl/flux-2-pro', SECRET, protocol='comfy_router')
    assert 'apiKey' not in saved and is_online(saved)
    assert saved['inputRules']['allowedKinds'] == ['text'] and saved['inputRules']['maxImages'] == 0
    for url, model in (('https://api.comfy.example', 'bfl/flux-2-pro'), ('http://api.comfy.org', 'bfl/flux-2-pro'),
                       (BASE, 'bfl/flux-2-max')):
        with pytest.raises(ProjectError) as refused:
            configs.save('image', url, model, SECRET, protocol='comfy_router')
        assert refused.value.code == 'comfy_router_model'
    with pytest.raises(ProjectError):
        configs.save('video', BASE, 'bfl/flux-2-pro', SECRET, protocol='comfy_router')
    assert all(ENGLISH_BY_CODE[f'comfy_router_{name}'] for name in ('model', 'prompt', 'reference'))


async def test_checking_the_connection_only_asks_for_a_price():
    seen = []

    def handle(request):
        seen.append((request.method, str(request.url)))
        return httpx.Response(200, json={'source': 'estimated', 'min_amount': 0.045, 'max_amount': 0.045})

    config = dict(kind='image', modelId='discovery', protocol='comfy_router', url=BASE, apiKey=SECRET,
                  authMode='bearer', connectionType='api')
    assert await read_service_models(config, httpx.MockTransport(handle)) == [{'id': 'bfl/flux-2-pro'}]
    assert seen == [('POST', f'{MODEL}/estimate')]
    with pytest.raises(ProjectError):
        await read_service_models(config, httpx.MockTransport(lambda _: httpx.Response(401, json={'error_type': 'unauthorized'})))


async def test_stopping_asks_comfy_to_cancel(tmp_path):
    comfy = Comfy()
    _, configs, model, runner = start(tmp_path, comfy)
    await runner.provider.cancel(configs.resolve(model['id'], 'image'), 'req-1')
    assert comfy.cancelled == 1 and not comfy.posts
    with pytest.raises(ProjectError):
        await runner.provider.cancel(configs.resolve(model['id'], 'image'), '../../other')
    await runner.close()
