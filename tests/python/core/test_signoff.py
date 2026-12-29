"""The app may show the owner's sign-off page and nothing more: no approval, no sending.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from opendirector.domain.projects import ProjectError
from opendirector.integrations import native_receipts
from opendirector_api.care import care_routes
from opendirector_api.main import create_app
from opendirector.infrastructure.local_projects import LocalProjects

PROJECT, REQUEST = str(uuid4()), 'a' * 64
ROW = dict(id=REQUEST, stage='A10', about='shot', state='PENDING', ready=True, at=1)


def test_the_list_accepts_only_the_known_shape(monkeypatch):
    answer = {}
    monkeypatch.setattr(native_receipts, '_local_request', lambda request, timeout: answer)
    answer['requests'] = [{**ROW, 'extra': 'dropped'}]
    assert native_receipts.signoffs(PROJECT) == [ROW]
    for bad in (None, [None], [{**ROW, 'state': 'SENT'}], [{**ROW, 'id': 5}], [{'id': REQUEST}]):
        answer['requests'] = bad
        with pytest.raises(ProjectError):
            native_receipts.signoffs(PROJECT)


def test_the_page_must_show_the_item_the_owner_chose(monkeypatch):
    sent, answer = [], {}
    monkeypatch.setattr(native_receipts, '_local_request', lambda request, timeout: sent.append(request) or answer)
    for state, shown, ok in (('opened', REQUEST, True), ('reused', REQUEST, True), ('other_open', 'b' * 64, True),
                             ('opened', 'b' * 64, False), ('reused', None, False), ('other_open', REQUEST, False),
                             ('approved', REQUEST, False)):
        answer.update(state=state, requestId=shown)
        if ok:
            assert native_receipts.open_signoff(PROJECT, REQUEST, 'zh-TW') == state
        else:
            with pytest.raises(ProjectError):
                native_receipts.open_signoff(PROJECT, REQUEST, 'zh-TW')
    assert all(item == dict(action='signoff', projectId=PROJECT, requestId=REQUEST, lang='zh-TW') for item in sent)
    count = len(sent)
    for request, language in (('../x', 'en'), (REQUEST, 'fr')):
        with pytest.raises(ProjectError):
            native_receipts.open_signoff(PROJECT, request, language)
    assert len(sent) == count


@pytest.mark.parametrize('mode', ['edit', 'read', 'assistant', 'unlinked'])
def test_only_an_open_editing_window_can_show_the_page(monkeypatch, mode):
    def verify(project_id, session, *, browser_only):
        assert browser_only
        if mode == 'assistant':
            raise ProjectError('no', 403, code='native_read_only')

    projects = SimpleNamespace(verify_session=verify, editing_state=lambda *_: {'mode': 'edit' if mode == 'edit' else 'read'})
    stop = SimpleNamespace(projects=projects, native_job=None if mode == 'unlinked' else object())
    opened = []
    monkeypatch.setattr(native_receipts, 'signoffs', lambda project: [ROW])
    monkeypatch.setattr(native_receipts, 'open_signoff', lambda *value: opened.append(value) or 'opened')
    app = FastAPI()

    @app.exception_handler(ProjectError)
    async def refused(_request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'code': error.code}, error.status)

    routes = care_routes(stop, None, None)
    routes.lifespan_context = None
    app.router.routes.extend(routes.routes)
    client = TestClient(app)
    body, owned = dict(projectId=PROJECT, requestId=REQUEST, language='zh-TW'), {'X-OpenDirector-Session': str(uuid4())}
    assert client.get('/api/care/signoff', params={'project_id': PROJECT}).json() == (
        {'linked': False, 'requests': []} if mode == 'unlinked' else {'linked': True, 'requests': [ROW]})
    assert client.post('/api/care/signoff', json=body).status_code == 403
    reply = client.post('/api/care/signoff', json=body, headers=owned)
    assert (reply.status_code, len(opened)) == ((200, 1) if mode == 'edit' else (403, 0))
    assert client.post('/api/care/signoff', json={**body, 'approve': True}, headers=owned).status_code == 422


def test_without_the_desktop_link_the_app_says_so(tmp_path):
    from opendirector_api.localization import native_message
    with TestClient(create_app(LocalProjects(tmp_path)), headers={'X-OpenDirector-Request': '1'}) as client:
        assert client.get('/api/care/signoff', params={'project_id': PROJECT}).json() == {'linked': False, 'requests': []}
    assert '47824' in native_message('zh-TW', 'signoff_port_taken')
