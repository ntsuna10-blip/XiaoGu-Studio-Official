# Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / 'scripts/accept_upgrade.py'


@pytest.fixture
def accept():
    spec = importlib.util.spec_from_file_location('accept_upgrade', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def workspace(tmp_path):
    folder = tmp_path / 'workspace'
    for name in ('projects/p/project.json', 'projects/p/memory/records.jsonl', 'projects/p/.opendirector/skills/voice/SKILL.md',
                 '.opendirector/library/index.json', '.opendirector/settings.json', '.opendirector/creation-commits/open.json',
                 '.opendirector/from-a-later-version.json', '.opendirector/locks/a.lock', '.opendirector/server.json',
                 '.opendirector/catalog.sqlite3', '.opendirector/local-inference/env/python'):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(name, encoding='utf-8')
    return folder


def test_kept_data_is_everything_but_the_named_rebuilt_state(accept, workspace):
    kept = accept.tree(workspace)
    assert set(kept) == {'projects/p/project.json', 'projects/p/memory/records.jsonl', 'projects/p/.opendirector/skills/voice/SKILL.md',
                         '.opendirector/library/index.json', '.opendirector/settings.json', '.opendirector/creation-commits/open.json',
                         '.opendirector/from-a-later-version.json'}
    (workspace / '.opendirector/library/index.json').write_text('changed', encoding='utf-8')
    assert accept.tree(workspace) != kept


def test_backup_is_complete_checked_and_never_replaces(accept, workspace, tmp_path, monkeypatch):
    target = tmp_path / 'backup'
    assert accept.back_up(workspace, target)['verified']
    assert accept.tree(target, skip=()) == accept.tree(workspace, skip=())
    assert (target / '.opendirector/local-inference/env/python').is_file()
    for wrong in (target, workspace / 'inside'):
        with pytest.raises(SystemExit):
            accept.back_up(workspace, wrong)
    copy = accept.shutil.copytree

    def written_meanwhile(source, destination, *rest, **options):
        copy(source, destination, *rest, **options)
        if source == workspace:
            (workspace / 'projects/p/project.json').write_text('saved by the running app', encoding='utf-8')
    monkeypatch.setattr(accept.shutil, 'copytree', written_meanwhile)
    with pytest.raises(SystemExit):
        accept.back_up(workspace, tmp_path / 'second')
    assert not list(tmp_path.glob('second*'))


def test_model_entries_are_compared_without_showing_a_key(accept, workspace):
    models = workspace / '.opendirector/models.json'
    models.write_text(json.dumps({'version': 1, 'models': [{'id': 'm', 'apiKey': 'acceptance-only'}], 'services': {'s': {'apiKey': 'other'}}}))
    state = accept.owned_state(workspace)
    assert list(state['models']) == ['m'] and 'acceptance-only' not in str(state)
    models.write_text(models.read_text().replace('acceptance-only', 'lost'))
    assert accept.owned_state(workspace) != state
