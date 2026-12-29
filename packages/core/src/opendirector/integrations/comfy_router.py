"""Send one image to Comfy Router's queue, then collect that same request.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).

The request number is saved before waiting, so a restart asks for the same
picture again instead of paying for another one.
"""
import asyncio
import json
import re

import httpx

from opendirector.domain.projects import ProjectError
from opendirector.domain.providers.comfy_router import (BASE, FLUX_IMAGE_MODEL, IMAGE_OUTPUTS, IMAGE_PROFILE,
                                                        validate_model, validate_prompt)
from opendirector.domain.references import project_content
from opendirector.integrations.generation_errors import (checked, protocol_failure, provider_failure,
                                                         transport_failure)
from opendirector.integrations.http_settings import MODEL_HTTP_HOOKS, auth_headers, trust_environment
from opendirector.integrations.openrouter import _image_suffix
from opendirector.integrations.reference_inputs import reference_text, references
from opendirector.integrations.volcengine import VolcengineGeneration, bounded

MODEL_URL = f'{BASE}/v2/models/{FLUX_IMAGE_MODEL}'
# Comfy may still deliver after reporting this one, so the request stays open.
LATE_RESULT = 'deadline_exceeded'


def _image_body(prompt, size):
    if size not in {item for _, item in IMAGE_OUTPUTS}:
        raise ProjectError('当前图片适配器不支持所选比例或尺寸，请重新选择。', 422)
    width, height = map(int, size.split('x'))
    return {'prompt': prompt, 'width': width, 'height': height, 'output_format': 'png', 'disable_pup': True}


def _client(config, transport, timeout=60):
    return httpx.AsyncClient(event_hooks=MODEL_HTTP_HOOKS, transport=transport,
                             trust_env=trust_environment(config['url'], config=config),
                             timeout=httpx.Timeout(timeout, connect=15), follow_redirects=False)


async def _call(client, config, method, url, stage, *, headers=None, **kwargs):
    secrets = (config.get('apiKey', ''),)
    try:
        async with client.stream(method, url, headers={**auth_headers(config), **(headers or {})}, **kwargs) as response:
            await checked(response, stage=stage, secrets=secrets)
            value = json.loads(await bounded(response, stage=stage, secrets=secrets, limit=1024 * 1024))
            if not isinstance(value, dict):
                raise protocol_failure(stage)
            return value, response.headers
    except httpx.TimeoutException as error:
        raise transport_failure(stage, timeout=True, kind=type(error).__name__) from None
    except httpx.HTTPError as error:
        raise transport_failure(stage, kind=type(error).__name__) from None
    except (ValueError, TypeError):
        raise protocol_failure(stage) from None


async def check_connection(config, transport=None):
    """Ask Comfy for a price. This proves the key works; nothing is generated or charged."""
    validate_model({**config, 'modelId': FLUX_IMAGE_MODEL})
    async with _client(config, transport, 15) as client:
        await _call(client, config, 'POST', f'{MODEL_URL}/estimate', 'check',
                    json=_image_body('A plain grey wall', IMAGE_OUTPUTS[0][1]))
    return [{'id': FLUX_IMAGE_MODEL}]


class ComfyRouterGeneration(VolcengineGeneration):
    def validate(self, kind, config):
        validate_model({**config, 'kind': kind})

    def prepare_inputs(self, project_id, task, config, *, complete=True):
        self.validate(task['kind'], config)
        texts, manifest = [], []
        for blob, meta, kind in references(self.store, project_id, task['referenceIds']):
            if kind != 'text':
                raise ProjectError('Comfy 线上图片目前只接受文字，请移除参考素材；素材不会送出。',
                                   422, code='comfy_router_reference')
            texts.append(reference_text(blob))
            manifest.append({'assetId': str(meta['id']), 'fingerprint': meta['fingerprint'], 'kind': kind,
                             'role': 'text', 'transmission': 'content'})
        prompt = project_content(task['promptContent'])[0] if task.get('promptContent') is not None else task['prompt']
        prompt = '\n'.join(text for text in (prompt, *texts) if text.strip())
        if complete:
            validate_prompt(prompt)
        return {'profile': IMAGE_PROFILE, 'prompt': prompt, 'images': [], 'references': manifest}

    @staticmethod
    def _request_url(external_id, config, stage):
        if (not isinstance(external_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,199}', external_id)
                or config.get('apiKey') and config['apiKey'] in external_id):
            raise protocol_failure(stage)
        return f'{MODEL_URL}/requests/{external_id}'

    async def _wait(self, client, config, url):
        while True:
            value, headers = await self._retry_read(lambda: _call(client, config, 'GET', f'{url}/status', 'poll'))
            status, problem = value.get('status'), value.get('error_type')
            if status == 'COMPLETED' and not problem:
                return
            if status == 'COMPLETED' and problem == LATE_RESULT:
                raise transport_failure('poll', timeout=True)
            if status == 'COMPLETED':
                raise provider_failure({'status': 'cancelled' if problem == 'cancelled' else 'failed', 'code': problem},
                                       stage='poll', http_status=200, secrets=(config.get('apiKey', ''),))
            if status not in {'IN_QUEUE', 'IN_PROGRESS'}:
                raise protocol_failure('poll')
            wait = headers.get('retry-after', '')
            await asyncio.sleep(min(int(wait), 30) if wait.isdigit() and self.poll_interval else self.poll_interval)

    async def generate(self, config, task, submitted, *, result_ready=None, recovery_cache=None):
        self.validate(task['kind'], config)
        external_id = task.get('externalTaskId')
        async with _client(config, self.transport) as client:
            if not external_id:
                prepared = await asyncio.to_thread(self.prepare_inputs, task['projectId'], task, config)
                # The same job always carries the same key, so Comfy cannot charge it twice.
                value, _ = await _call(client, config, 'POST', f'{MODEL_URL}/requests', 'submit',
                                       headers={'Idempotency-Key': str(task['id'])},
                                       json=_image_body(prepared['prompt'], task['parameters']['size']))
                external_id = value.get('request_id')
                self._request_url(external_id, config, 'submit')
                await submitted(external_id)
            url = self._request_url(external_id, config, 'poll')
            await self._wait(client, config, url)
            value, _ = await self._retry_read(lambda: _call(client, config, 'GET', url, 'poll'))
        result = value.get('result')
        sample = result.get('sample') if isinstance(result, dict) else None
        if not isinstance(sample, str) or not sample.startswith('https://') or len(sample) > 16384:
            raise protocol_failure('poll')
        if result_ready:
            await result_ready('png', sample)
        return await self.resume_result(config, 'png', sample)

    async def resume_result(self, config, suffix, url):
        # The picture is on a public signed address. It never receives the key.
        suffix, data = await super().resume_result(config, suffix, url, public_only=True)
        return _image_suffix(data, 'download'), data

    async def cancel(self, config, external_id):
        self.validate('image', config)
        async with _client(config, self.transport, 15) as client:
            await _call(client, config, 'PUT', self._request_url(external_id, config, 'cancel') + '/cancel', 'cancel')
