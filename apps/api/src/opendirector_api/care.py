"""Owner stop, known-fault repair and evidence over the local HTTP boundary.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
import asyncio
from contextlib import asynccontextmanager
import logging
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header
from opendirector.application.online_allowance import MAX_ALLOWED
from opendirector.domain.projects import ProjectError
from opendirector.integrations import native_receipts
from opendirector.product import VERSION as RELEASE
from pydantic import BaseModel, ConfigDict, Field

ERROR_LOGGERS = ('opendirector', 'opendirector_api', 'uvicorn.error')


class Scope(BaseModel):
    model_config = ConfigDict(extra='forbid')
    projectId: UUID | None = None


class NativeTarget(BaseModel, extra='forbid'):
    projectId: UUID
    promptId: UUID


class StopRequest(Scope):
    native: NativeTarget | None = None
    action: Literal['stop', 'cancel', 'halt', 'recheck', 'cancel_native', 'retry_native'] = 'stop'


class RepairRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    issueIds: list[Annotated[str, Field(min_length=1, max_length=400)]] | None = Field(default=None, max_length=1000)


class UndoRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    receiptId: str = Field(pattern='^[0-9a-f]{32}$')


class OnlineRequest(BaseModel, extra='forbid'):
    projectId: UUID
    count: int = Field(ge=0, le=MAX_ALLOWED, strict=True)


class SignoffRequest(BaseModel, extra='forbid'):
    projectId: UUID
    requestId: str = Field(pattern='^[0-9a-f]{64}$')
    language: Literal['en', 'zh-TW', 'zh-CN'] = 'en'


def care_routes(stop_control, repair, online) -> APIRouter:
    @asynccontextmanager
    async def lifespan(app):
        await asyncio.to_thread(repair.apply_saved)
        loggers = [logging.getLogger(name) for name in ERROR_LOGGERS]
        for logger in loggers:
            logger.addHandler(repair.errors)
        try:
            yield
        finally:
            for logger in loggers:
                logger.removeHandler(repair.errors)

    router = APIRouter(prefix='/api/care', lifespan=lifespan)

    async def editing(project_id, session):
        if not session or not stop_control.native_job:
            raise ProjectError('Not a local editing session.', 403, code='native_read_only')
        await asyncio.to_thread(stop_control.projects.verify_session, project_id, str(session), browser_only=True)
        if (await asyncio.to_thread(stop_control.projects.editing_state, project_id, str(session)))['mode'] != 'edit':
            raise ProjectError('Editing session required.', 403, code='native_read_only')

    @router.get('')
    async def status(scan: bool = True, deep: bool = False, project_id: UUID | None = None):
        stop = await asyncio.to_thread(stop_control.status)
        if not scan:
            return {'stop': stop}
        issues, receipts = await asyncio.gather(asyncio.to_thread(repair.scan, deep=deep), asyncio.to_thread(repair.receipts))
        result = {'stop': stop, 'issues': issues, 'receipts': receipts, 'deep': deep, 'version': repair.version,
                  'online': {'remaining': (await asyncio.to_thread(online.read))['remaining']}}
        if project_id and stop_control.native_job:
            result['native'] = await asyncio.to_thread(stop_control.native_job, project_id)
        return result

    @router.post('/stop')
    async def stop(value: StopRequest, x_opendirector_session: UUID | None = Header(default=None)):
        if value.native:
            if value.action == 'halt' or value.projectId not in (None, value.native.projectId):
                raise ProjectError('Not a local editing session.', 403, code='native_read_only')
            await editing(value.native.projectId, x_opendirector_session)
            return await stop_control.stop(value.projectId, value.action, native=(value.native.projectId, value.native.promptId))
        return await stop_control.stop(value.projectId, value.action)

    @router.post('/continue')
    async def lift(value: Scope):
        return await stop_control.resume(value.projectId)

    @router.post('/online')
    async def allow_online(value: OnlineRequest, x_opendirector_session: UUID | None = Header(default=None)):
        # Only an open editing window can raise this, never an assistant session.
        if not x_opendirector_session:
            raise ProjectError('Not a local editing session.', 403, code='care_owner_only')
        await asyncio.to_thread(stop_control.projects.verify_session, value.projectId, str(x_opendirector_session), browser_only=True)
        await asyncio.to_thread(online.allow, value.count)
        return {'remaining': value.count}

    @router.get('/signoff')
    async def signoffs(project_id: UUID):
        try:
            if stop_control.native_job:
                return {'linked': True, 'requests': await asyncio.to_thread(native_receipts.signoffs, project_id)}
        except ProjectError as error:
            if error.code not in {'native_unavailable', 'native_scope'}:
                raise
        return {'linked': False, 'requests': []}

    @router.post('/signoff')
    async def open_signoff(value: SignoffRequest, x_opendirector_session: UUID | None = Header(default=None)):
        # Shows the owner's own sign-off page. It cannot approve, and it sends nothing.
        await editing(value.projectId, x_opendirector_session)
        return {'state': await asyncio.to_thread(native_receipts.open_signoff, value.projectId, value.requestId, value.language)}

    @router.post('/repair')
    async def run(value: RepairRequest):
        return {'receipts': await repair.run(value.issueIds)}

    @router.post('/undo')
    async def undo(value: UndoRequest):
        return await repair.undo(value.receiptId)

    @router.get('/evidence/{issue_id:path}')
    async def evidence(issue_id: str):
        return await asyncio.to_thread(repair.evidence, issue_id)

    return router
