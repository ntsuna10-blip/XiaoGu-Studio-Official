"""Apply the owner's stop to pipelines, jobs, tools, workshops, assistants, renders and installs.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).

Stopping reuses each service's own cancellation. Nothing is deleted, and
lifting the hold never starts anything.
"""
import asyncio
import logging
from uuid import UUID, uuid5

from opendirector.application.media_tools.tool_task_lifecycle import TERMINAL, cancellation_state
from opendirector.domain.creation.commands import parse_command
from opendirector.domain.projects import ProjectError

logger = logging.getLogger(__name__)

EXACT_RECOVERY = frozenset({'remote', 'download', 'local'})

def startable_job(job) -> bool:
    """Every job that native startup recovery would pick up again."""
    return not job.cancelRequested and (
        job.status in {'queued', 'running', 'interrupted'} or job.status == 'failed' and job.resumeAllowed)


def job_continuation(job) -> str:
    if job is None or job.status == 'succeeded':
        return 'none'
    if job.recovery in EXACT_RECOVERY and job.resumeAllowed and job.remoteCancellation != 'confirmed':
        return 'exact'
    return 'new_run'


def job_outcome(job) -> str:
    if job is None or job.status == 'succeeded':
        return 'finished'
    if job.remoteCancellation == 'confirmed':
        return 'stopped'
    if job.externalTaskId or job.submission_unconfirmed or job.status in {'queued', 'running'}:
        return 'unconfirmed'
    return 'stopped'


class StopControl:
    """Applies the owner's stop to work started in this app. It never deletes anything."""

    PASSES = 3

    def __init__(self, hold, *, projects, generation, pipelines, tools, workshop, local_models=None, engines=(), renders=None, native_job=None):
        self.hold, self.projects, self.generation = hold, projects, generation
        self.pipelines, self.tools, self.workshop = pipelines, tools, workshop
        self.local_models, self.engines, self.renders = local_models, tuple(engines), renders
        # Registered by the assistant routes, which own the running chains.
        self.stop_assistants = None
        self.count_assistants = None
        self.native_job = native_job
        self.lock = asyncio.Lock()

    def _project_ids(self, project_id=None):
        if project_id is not None:
            self.projects.snapshot(UUID(str(project_id)))
            return [str(project_id)]
        return [str(project['id']) for project in self.projects.list_projects()['projects']]

    async def stop(self, project_id=None, action='stop', *, native=None) -> dict:
        """``stop`` holds and cancels, ``cancel`` only cancels, ``halt`` only holds new work."""
        single = action in {'recheck', 'cancel_native', 'retry_native'}
        if single:
            # Never lift the hold or sweep unrelated jobs for a one-job action.
            if not (native and self.native_job and str(native[0]) == str(project_id)):
                raise ProjectError('No matching native target.', 409, code='native_conflict')
            targets, results = [str(project_id)], []
        else:
            if action not in {'stop', 'cancel', 'halt'}:
                raise ProjectError('无效的停止方式。', 422, code='invalid_input')
            targets = await asyncio.to_thread(self._project_ids, project_id)
            if action != 'cancel':
                # Written before anything else: new admissions are refused from here on.
                await asyncio.to_thread(self.hold.place, project_id, action)
            async with self.lock:
                if action == 'halt':
                    results = await self.pipelines.owner_control(targets, 'pause')
                else:
                    results = await self._sweep(targets, everything=project_id is None)
            if action == 'stop':
                await asyncio.to_thread(self.hold.record, results)
        if native and action != 'halt':
            scope, job = native
            item = dict(kind='native', projectId=str(scope), id=str(job), title=str(job),
                        outcome='unconfirmed', continuation='none')
            if self.native_job and str(scope) in targets:
                try:
                    await asyncio.to_thread(self._control_native, scope, job, action, item)
                except ProjectError:
                    if single:
                        raise
                except TimeoutError:
                    if single:
                        raise ProjectError('Stop in progress.', 409, code='native_in_flight') from None
            results.append(item)
        return {'action': action, 'projectId': str(project_id) if project_id else None, 'results': results}

    def _control_native(self, scope, job, action, item):
        # Hold only this prompt's process lock across I/O. A client disconnect
        # does not release it early, and an app exit cannot strand a busy flag.
        with self.hold.native_lock(job):
            if action in {'recheck', 'cancel_native', 'retry_native'}:
                value = self.hold.read()
                if value['unreadable'] or not (value['all'] or value['projects'].get(str(scope))):
                    raise ProjectError('No matching hold.', 409, code='native_conflict')
                saved = next((r for r in value['records'] if r.get('kind') == 'native'
                              and r.get('projectId') == str(scope) and r.get('id') == str(job)), None)
                if action == 'cancel_native':
                    if saved:
                        raise ProjectError('Stop already recorded.', 409, code='native_conflict')
                elif not saved or saved.get('outcome') != 'unconfirmed':
                    raise ProjectError('No matching unresolved stop.', 409, code='native_conflict')
                if action != 'recheck':
                    current = self.native_job(scope)  # Offline identity check, no queue access.
                    if current.get('promptId') != str(job) or current.get('projectId') != str(scope):
                        raise ProjectError('No matching native job.', 409, code='native_conflict')
            if action in {'stop', 'cancel_native'} and not self.hold.record([item], reserve_native=True):
                raise ProjectError('Stop already recorded or hold lifted.', 409, code='native_conflict')
            try:
                answer = self.native_job(scope, job, recheck=action == 'recheck')
                if answer.get('promptId') == str(job) and answer.get('projectId') == str(scope):
                    item['outcome'] = {'cancelled': 'stopped', 'finished': 'finished'}.get(answer['state'], 'unconfirmed')
            except Exception:
                logger.warning('owner_stop.native_unconfirmed')
            if action != 'cancel' and item['outcome'] != 'unconfirmed':
                self.hold.record([item])

    async def enforce(self) -> None:
        """After startup: settle whatever was still marked active under a stop."""
        value = await asyncio.to_thread(self.hold.read)
        if value['unreadable']:
            return  # Nothing relaunches while unreadable; do not cancel work on a guess.
        everything = value['all'] is not None and value['all'].get('action') == 'stop'
        known = await asyncio.to_thread(self._project_ids)
        held = known if value['all'] is not None else [pid for pid in known if pid in value['projects']]
        await self.pipelines.park(held)
        targets = known if everything else [pid for pid in known if value['projects'].get(pid, {}).get('action') == 'stop']
        if targets:
            async with self.lock:
                results = await self._sweep(targets, everything=False)
            await asyncio.to_thread(self.hold.record, results)

    async def _sweep(self, targets, *, everything) -> list[dict]:
        found = {}
        for _ in range(self.PASSES):
            batch = []
            for step in (self.pipelines.owner_control(targets, 'cancel'), self._stop_jobs(targets),
                         self._stop_tools(targets), self.workshop.stop_for_owner(targets), self._stop_chains(targets),
                         self._stop_renders(targets, everything), self._stop_installs(everything)):
                try:
                    batch.extend(await step)
                except Exception as error:
                    # One failing service must not leave the others running.
                    logger.exception('owner_stop.step_failed')
                    batch.append(dict(kind='service', id=f'service-{type(error).__name__}', projectId=None,
                                      title=type(error).__name__, outcome='unconfirmed', continuation='none'))
            fresh = [item for item in batch if (item['kind'], item['id']) not in found]
            found.update({(item['kind'], item['id']): item for item in batch})
            if not fresh:
                break
        # A pipeline can only finish its record once its own jobs were cancelled above.
        stopped = [(item['projectId'], item['id']) for item in found.values() if item['kind'] == 'pipeline']
        found.update({(item['kind'], item['id']): item for item in await self.pipelines.settle(stopped)})
        return list(found.values())

    async def _stop_jobs(self, targets):
        wanted = set(targets)
        accepting = [task for key, (_, task) in list(self.generation.accepting.items()) if key[0] in wanted]
        if accepting:
            await asyncio.wait(accepting, timeout=10)
        results = []
        for pid in targets:
            snapshot = await asyncio.to_thread(self.projects.snapshot, pid)
            for job in snapshot.jobs:
                if startable_job(job):
                    results.append(await self._stop_job(pid, job))
        return results

    async def _stop_job(self, project_id, job):
        for _ in range(6):
            command = parse_command({
                'type': 'job.cancel', 'projectId': str(project_id),
                'commandId': str(uuid5(job.id, f'owner-stop:{job.revision}')),
                'expectedVersions': [{'objectType': 'job', 'id': str(job.id), 'revision': job.revision}],
                'payload': {'jobId': str(job.id)},
            })
            receipt = await self.generation.execute(command, source='background')
            current = await asyncio.to_thread(self.generation.get_job, project_id, job.id)
            if receipt.status != 'rejected' or current is None or not startable_job(current):
                break
            job = current
        return dict(kind='generation', id=str(job.id), projectId=str(project_id), title=job.inputSnapshot.spec.prompt[:80] or job.execution.kind,
                    outcome=job_outcome(current), continuation=job_continuation(current))

    async def _stop_tools(self, targets):
        results = []
        for pid in targets:
            for task in await asyncio.to_thread(self.tools.list, pid):
                if task['status'] in TERMINAL:
                    continue
                current = await self.tools.cancel(pid, task['id'], None)
                state = cancellation_state(current)
                outcome = ('finished' if current['status'] == 'succeeded' else
                           'stopped' if current['status'] in TERMINAL and state in {'confirmed', 'not_required', 'not_applicable'}
                           else 'unconfirmed')
                results.append(dict(kind='tool', id=task['id'], projectId=pid, title=task.get('tool'), outcome=outcome,
                                    continuation='none' if outcome == 'finished' else 'new_run'))
        return results

    async def _stop_chains(self, targets):
        return await self.stop_assistants(targets) if self.stop_assistants else []

    async def _stop_renders(self, targets, everything):
        if self.renders is None:
            return []
        wanted, results = set(targets), []
        for job in self.renders.running_jobs():
            if everything or job['projectId'] in wanted:
                await asyncio.to_thread(self.renders.cancel_job, job['jobId'])
                results.append(dict(kind='render', id=job['jobId'], projectId=job['projectId'], title='motion',
                                    outcome='stopped', continuation='new_run'))
        return results

    async def _stop_installs(self, everything):
        if not everything:
            return []
        results = []
        for deployment_id in list(self.local_models.tasks) if self.local_models else []:
            record = self.local_models.record(deployment_id)
            try:
                await self.local_models.stop(deployment_id)
                outcome = 'stopped'
            except ProjectError:
                outcome = 'unconfirmed'
            results.append(dict(kind='install', id=deployment_id, projectId=None, title=record['recipeId'],
                                outcome=outcome, continuation='new_run'))
        for engine in self.engines:
            if engine.installing:
                # The native installer has no cancel. Say so instead of claiming it stopped.
                results.append(dict(kind='install', id=engine.recipes()[0].id, projectId=None, title=engine.recipes()[0].id,
                                    outcome='unconfirmed', continuation='none'))
        return results

    async def resume(self, project_id=None) -> dict:
        """Lift the hold. Nothing starts; each stopped item says how it can go on."""
        targets = await asyncio.to_thread(self._project_ids, project_id)
        # Executions left without a worker must not look as if they were running.
        await self.pipelines.park(targets)
        stopped = await asyncio.to_thread(self.hold.lift, project_id)
        return {'projectId': str(project_id) if project_id else None,
                'stopped': await asyncio.to_thread(self._refresh, stopped)}

    def _refresh(self, records):
        """Saved outcomes age: a remote job may since have confirmed or finished."""
        items = []
        for item in records:
            if item['kind'] == 'generation':
                try:
                    job = self.generation.get_job(item['projectId'], item['id'])
                    item = {**item, 'outcome': job_outcome(job), 'continuation': job_continuation(job)}
                except ProjectError:
                    item = {**item, 'continuation': 'none'}
            items.append(item)
        return items

    def status(self) -> dict:
        value = self.hold.read()
        return {'all': value['all'], 'projects': value['projects'], 'unreadable': value['unreadable'],
                'stopped': self._refresh(value['records']), 'activity': self.activity()}

    def activity(self) -> dict:
        return dict(
            pipelines=sum(not task.done() for task in self.pipelines.workers.values()),
            generations=sum(not job.future.done() for job in self.generation.jobs.values()),
            tools=sum(not job.done() for job in self.tools.jobs.values()),
            workshops=sum(not task.done() for task in self.workshop.workers.values()),
            assistants=self.count_assistants() if self.count_assistants else 0,
            renders=self.renders.active_job_count() if self.renders else 0,
            installs=(len(self.local_models.tasks) if self.local_models else 0) + sum(bool(e.installing) for e in self.engines))
