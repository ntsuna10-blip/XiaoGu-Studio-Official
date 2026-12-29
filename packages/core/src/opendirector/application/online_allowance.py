"""How many online generations the owner has allowed. Nothing online starts without it.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).

The app cannot know what a provider or a rented GPU will charge, so it never
guesses a price. It limits what it does control: how many jobs it sends.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from filelock import FileLock

from opendirector.domain.creation.harness_sources import HARNESS_PROTOCOL
from opendirector.domain.projects import ProjectError
from opendirector.ports.gateway import gateway

START = 0  # Without a record, nothing online is allowed.
MAX_ALLOWED = 100
LOOPBACK = frozenset({'127.0.0.1', 'localhost', '::1'})


def online_not_allowed() -> ProjectError:
    return ProjectError('这会送到线上服务，费用未知，目前没有剩余的允许次数。请由本人在「状态与修复」设定次数，或改用本机模型。',
                        409, code='online_not_allowed')


def is_online(config) -> bool:
    """Everything except a self-hosted server on this computer and the signed-in assistant.

    A tunnel to a rented GPU is also "self-hosted", so its address decides. A
    hosted service behind a local proxy stays online.
    """
    if config.get('protocol') == HARNESS_PROTOCOL:
        return False
    try:
        host = urlsplit(config.get('url') or config.get('baseURL') or '').hostname
    except ValueError:
        host = None
    return config.get('connectionType') != 'self_hosted' or host not in LOOPBACK


class OnlineAllowance:
    def __init__(self, state_dir):
        self.directory = Path(state_dir)

    @property
    def path(self):
        return gateway().child(self.directory, 'online-allowance.json')

    def read(self) -> dict:
        try:
            value = gateway().read_json(self.path)
            if (not isinstance(value, dict) or value.get('version') != 1
                    or type(value['remaining']) is not int or not 0 <= value['remaining'] <= MAX_ALLOWED
                    or not isinstance(value['used'], list)):
                raise ValueError('Unexpected online allowance file')
            return value
        except FileNotFoundError:
            return {'version': 1, 'remaining': START, 'used': []}
        except (OSError, ValueError, KeyError, ProjectError):
            return {'version': 1, 'remaining': 0, 'used': []}

    def _edit(self, change):
        self.directory.mkdir(parents=True, exist_ok=True)
        with FileLock(gateway().child(self.directory, 'online-allowance.lock'), timeout=5):
            value = change(self.read())
            if value is not None:
                gateway().write_json(self.path, value)
                gateway().sync_directory(self.directory)

    def allow(self, count: int) -> None:
        """Replace the allowance. Only the owner's own screen calls this."""
        if type(count) is not int or not 0 <= count <= MAX_ALLOWED:
            raise ProjectError('无效的允许次数。', 422, code='invalid_input')
        self._edit(lambda _: {'version': 1, 'remaining': count, 'used': [],
                              'at': datetime.now(timezone.utc).isoformat()})

    def require(self, configs, count=1) -> None:
        """Refuse early, before a job is recorded. This does not use up anything."""
        if any(map(is_online, configs)) and self.read()['remaining'] < count:
            raise online_not_allowed()

    def spend(self, configs, key=None) -> None:
        """Use one before sending. Repeating the same unsent job does not use another."""
        if not any(map(is_online, configs)):
            return
        key = str(key or uuid4())

        def change(value):
            if key in value['used']:
                return None
            if value['remaining'] < 1:
                raise online_not_allowed()
            return {**value, 'remaining': value['remaining'] - 1, 'used': [*value['used'], key]}
        self._edit(change)
