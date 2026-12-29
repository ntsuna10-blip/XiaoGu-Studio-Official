"""The owner's persistent stop, read by every service before it accepts or relaunches work.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).

The hold is one small file in the workspace state directory, so it survives
restarts and is shared by every process that uses the same workspace.
"""
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from filelock import FileLock

from opendirector.domain.projects import ProjectError
from opendirector.ports.gateway import gateway

RECORD_LIMIT = 500


def owner_stopped() -> ProjectError:
    return ProjectError('你已停止这部分工作。请先在「状态与修复」按「继续」，再重新开始。', 409, code='owner_stopped')


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class OwnerHold:
    """The persisted stop. An unreadable file counts as a stop of everything."""

    def __init__(self, state_dir):
        self.directory = Path(state_dir)

    @property
    def path(self):
        return gateway().child(self.directory, 'owner-stop.json')

    def read(self) -> dict:
        try:
            value = gateway().read_json(self.path)
            if (not isinstance(value, dict) or value.get('version') != 1
                    or not (value['all'] is None or isinstance(value['all'], dict))
                    or not isinstance(value['projects'], dict) or not isinstance(value['records'], list)
                    or not all(isinstance(entry, dict) for entry in (*value['projects'].values(), *value['records']))):
                raise ValueError('Unexpected owner stop file')
            return {**value, 'unreadable': False}
        except FileNotFoundError:
            return {'version': 1, 'all': None, 'projects': {}, 'records': [], 'unreadable': False}
        except (OSError, ValueError, KeyError, ProjectError):
            return {'version': 1, 'all': {'action': 'stop', 'at': None}, 'projects': {}, 'records': [], 'unreadable': True}

    def held(self, project_id=None) -> bool:
        value = self.read()
        return value['all'] is not None or project_id is not None and str(project_id) in value['projects']

    def require(self, project_id=None) -> None:
        if self.held(project_id):
            raise owner_stopped()

    def _edit(self, change):
        self.directory.mkdir(parents=True, exist_ok=True)
        with FileLock(gateway().child(self.directory, 'owner-stop.lock'), timeout=5):
            value = self.read()
            if value['unreadable'] and self.path.exists():
                # Keep the evidence; replacing it is always an owner action.
                self.path.replace(gateway().child(self.directory, f'owner-stop.unreadable-{uuid4().hex}.json'))
            result = change(value)
            value.pop('unreadable')
            gateway().write_json(self.path, value)
            gateway().sync_directory(self.directory)
            return result

    def place(self, project_id=None, action='stop') -> None:
        entry = {'action': action, 'at': _now()}

        def change(value):
            if project_id is None:
                # A later "hold new work" must not soften an existing full stop.
                if value['all'] is None or action == 'stop':
                    value['all'] = entry
            elif str(project_id) not in value['projects'] or action == 'stop':
                value['projects'][str(project_id)] = entry
        self._edit(change)

    def native_lock(self, job):
        return FileLock(gateway().child(self.directory, f'native-stop-{UUID(str(job))}.lock'), timeout=0)

    def record(self, items, *, reserve_native=False):
        def change(value):
            known = {(item['kind'], item['id']): item for item in value['records']}
            for item in items:
                key = item['kind'], item['id']
                if item['kind'] == 'native':
                    # Persist the unresolved ID under the existing cross-process
                    # lock before dispatch. Concurrent clicks cannot dispatch twice.
                    if reserve_native and (key in known or not (
                            value['all'] or value['projects'].get(item['projectId']))):
                        return False
                    # A late reply cannot recreate a lifted stop or undo a terminal result.
                    if value['all'] is None and item['projectId'] not in value['projects']:
                        continue
                    if key in known and known[key].get('outcome') != 'unconfirmed':
                        continue
                known[key] = item
            value['records'] = list(known.values())[-RECORD_LIMIT:]
            return True
        if items:
            return self._edit(change)

    def lift(self, project_id=None) -> list[dict]:
        """Remove the hold and return what had been stopped under it."""
        def change(value):
            if project_id is None:
                stopped, value['all'], value['projects'], value['records'] = value['records'], None, {}, []
                return stopped
            if value['all'] is not None:
                raise ProjectError('目前是全部停止。請選擇「全部繼續」。', 409, code='owner_stop_all_active')
            value['projects'].pop(str(project_id), None)
            stopped = [item for item in value['records'] if item.get('projectId') == str(project_id)]
            value['records'] = [item for item in value['records'] if item.get('projectId') != str(project_id)]
            return stopped
        return self._edit(change)
