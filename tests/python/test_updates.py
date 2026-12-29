# XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
"""XiaoGu Studio has no upstream release channel: nothing is checked, downloaded or installed."""
import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from opendirector import updates
from opendirector.infrastructure.local_projects import LocalProjects
from opendirector_api.main import create_app


pytestmark = pytest.mark.cpu


@pytest.fixture
def offline(monkeypatch):
    """Record every attempt to reach another host; none may happen."""
    attempts = []

    def refuse(*args, **kwargs):
        target = args[-1].url.host if hasattr(args[-1], 'url') else args[0][0]
        if target in {'127.0.0.1', 'localhost'}:
            raise httpx.ConnectError('Local model runtimes are not running here')
        attempts.append(target)
        raise AssertionError('No update request may leave this computer')
    monkeypatch.setattr(httpx.AsyncHTTPTransport, 'handle_async_request', refuse)
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', refuse)
    return attempts


@pytest.mark.parametrize('desktop', [False, True])
def test_no_check_is_ever_sent_whatever_starts_it(tmp_path, offline, desktop):
    async def run():
        service = updates.Updates(tmp_path, desktop=desktop)
        states = [service.snapshot(), await service.check(), await service.check(automatic=True),
                  await service.set_automatic(True), await service.skip('9.9.9')]
        await asyncio.wait_for(service.schedule(), 1)
        return states

    for state in asyncio.run(run()):
        assert (state['status'], state['badge'], state['checking']) == ('idle', False, False)
        assert not state['automatic'] and not state['canAutomate']
        assert (state['latest'], state['compatible'], state['downloadUrl'], state['releaseUrl']) == (None, None, None, '')
        assert state['upgradeMethod'] == 'manual'
    assert offline == [] and list(tmp_path.iterdir()) == []


def test_an_offer_or_preference_saved_by_the_original_app_is_ignored(tmp_path, offline):
    (tmp_path / 'update-cache.json').write_text(json.dumps({'data': {'pages': []}, 'digest': 'x'}))
    (tmp_path / 'update-preferences.json').write_text(json.dumps({'data': {'automatic': True}, 'digest': 'x'}))
    state = asyncio.run(updates.Updates(tmp_path).check())
    assert state['status'] == 'idle' and not state['automatic'] and offline == []


def test_the_running_service_reports_updates_off(tmp_path, offline):
    with TestClient(create_app(LocalProjects(tmp_path)), headers={'X-OpenDirector-Request': '1'}) as client:
        for response in (client.get('/api/updates'), client.post('/api/updates/check'),
                         client.post('/api/updates/automatic', json={'enabled': True})):
            assert response.status_code == 200
            assert not response.json()['automatic'] and response.json()['downloadUrl'] is None
    assert offline == []


def test_installation_metadata_and_desktop_precedence(tmp_path_factory):
    for installer, editable, kind, method in [
        ('pip', False, 'pip', 'manual'), ('uv', False, 'uv', 'manual'),
        ('pip', True, 'editable', 'manual'), ('custom', False, 'unknown', 'manual'),
    ]:
        with pytest.MonkeyPatch.context() as monkeypatch:
            tmp_path = tmp_path_factory.mktemp('case')
            check_installation_metadata_and_desktop_precedence(tmp_path, monkeypatch, installer, editable, kind, method)


def check_installation_metadata_and_desktop_precedence(tmp_path, monkeypatch, installer, editable, kind, method):
    class Package:
        version = '0.1.6'

        def read_text(self, name):
            return {'INSTALLER': installer, 'direct_url.json': json.dumps({'dir_info': {'editable': editable}})}[name]

    monkeypatch.delenv('OPENDIRECTOR_DESKTOP_EXECUTABLE', raising=False)
    monkeypatch.setattr(updates, '__file__', str(tmp_path / 'site-packages/opendirector/updates.py'))
    monkeypatch.setattr(updates.metadata, 'distribution', lambda name: Package())
    snapshot = updates.Updates(tmp_path).snapshot()
    assert (snapshot['current'], snapshot['installation'], snapshot['upgradeMethod']) == ('0.1.6', kind, method)
    monkeypatch.setenv('OPENDIRECTOR_DESKTOP_EXECUTABLE', 'OpenDirector')
    assert updates.Updates(tmp_path).snapshot()['installation'] == 'desktop'


def test_checkout_without_metadata(tmp_path, monkeypatch):
    def missing(name):
        raise updates.metadata.PackageNotFoundError(name)

    (tmp_path / 'pyproject.toml').write_text('[project]\nversion = "0.1.4"\n')
    monkeypatch.delenv('OPENDIRECTOR_DESKTOP_EXECUTABLE', raising=False)
    monkeypatch.setattr(updates, '__file__', str(tmp_path / 'packages/core/src/opendirector/updates.py'))
    monkeypatch.setattr(updates.metadata, 'distribution', missing)
    state = updates.Updates(tmp_path).snapshot()
    assert (state['installation'], state['current'], state['upgradeMethod']) == ('source', '0.1.4', 'manual')


def test_the_command_line_the_api_and_the_receipts_name_one_version(tmp_path):
    from opendirector import product
    from opendirector_api.care import RELEASE
    from opendirector_api.main import APP_VERSION
    assert updates.Updates(tmp_path).current == APP_VERSION == RELEASE == product.VERSION
    assert product.python_version('1.0.0-rc.1') == '1.0.0rc1' and product.python_version('1.0.0') == '1.0.0'
