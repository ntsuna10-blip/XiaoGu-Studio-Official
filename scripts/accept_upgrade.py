# Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""Prove that a workspace survives an upgrade and a rollback. Runs on copies only.

    python scripts/accept_upgrade.py --old <0.1.10 source> --new <this source> [--workspace <existing workspace>] [--report out.json]
    python scripts/accept_upgrade.py --workspace <folder> --backup <new folder>

Without --workspace a small sample is made with the old version. With --workspace that folder is only
read and copied; the original is hashed before and after to prove it. Nothing is generated or sent.
The report holds names, counts and hashes, never the content of a settings file or a key.

--backup makes a complete copy, checks every file in it, and never replaces an existing folder. Close
the app first. Make one before opening the work in an older version, which may drop workshop history.
Run it the other way round to restore into a new folder.

Steps: old reads the copy -> new reads it, then edits it -> from the backup, new adds, replaces, disables and restores a model, writes a new
project, stops and continues -> old reads the result -> new edits every old project -> old reads them again ->
the backup is restored and compared.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

# scripts/opendirector.py must not shadow the installed package.
sys.path[:] = [item for item in sys.path if Path(item or '.').resolve() != Path(__file__).resolve().parent]

HEADERS = {'X-OpenDirector-Request': '1'}
MODEL = dict(kind='agent', url='http://127.0.0.1:9/v1', modelId='acceptance-model', apiKey='', connectionType='self_hosted',
             protocol='openai', authMode='none')


def digest(path):
    value = hashlib.sha256()
    with open(path, 'rb') as stream:
        while block := stream.read(1024 * 1024):
            value.update(block)
    return value.hexdigest()


# In the workspace's own .opendirector folder. Everything not named here is kept data, so a file that
# a later version adds is covered without a change to this script.
REBUILT = {'catalog.sqlite3', 'catalog.sqlite3-wal', 'catalog.sqlite3-shm', 'server.json', 'locks', 'creation-job-locks',
           'creation-publication-locks', 'tool-workers', 'previews', 'updates-web', 'local-inference'}
# Running the app writes these as part of this check, or trims them by age. Compared by meaning, not by bytes.
WRITTEN = {'models.json', 'owner-stop.json', 'agent-work', 'repair'}


def tree(folder, skip=REBUILT):
    """Projects, media, conversations, memory, the library, settings, skills and recoverable work."""
    found = {}
    for path in sorted(folder.rglob('*')):
        parts = path.relative_to(folder).parts
        if path.is_file() and path.suffix != '.lock' and not (parts[0] == '.opendirector' and parts[1] in skip):
            found['/'.join(parts)] = digest(path)
    return found


def back_up(source, target):
    if target.exists():
        raise SystemExit(f'{target} already exists. Name a new folder.')
    if not source.is_dir() or target.resolve().is_relative_to(source.resolve()):
        raise SystemExit('Name an existing folder, and a backup folder outside it.')
    partial = target.with_name(target.name + '.partial')
    before = tree(source, skip=())
    shutil.copytree(source, partial)
    if not tree(partial, skip=()) == before == tree(source, skip=()):
        shutil.rmtree(partial)
        raise SystemExit('The folder changed while it was copied. Close XiaoGu Studio and try again.')
    partial.rename(target)
    return dict(backup=str(target), files=len(before), verified=True)


# -- these run inside the version under test ------------------------------------------

def open_projects(workspace):
    from opendirector.wiring import configure_runtime
    from opendirector.infrastructure.creation_projects import CreationProjects
    from opendirector.infrastructure.local_projects import LocalProjects
    configure_runtime()
    return CreationProjects(LocalProjects(Path(workspace)))


def owned_state(workspace):
    """What the owner set, read from the files so that both versions are judged the same way."""
    folder, load = Path(workspace) / '.opendirector', lambda path: json.loads(path.read_text(encoding='utf-8'))
    mark = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    models, stop = folder / 'models.json', folder / 'owner-stop.json'
    stopped = load(stop) if stop.is_file() else {}
    saved = load(models) if models.is_file() else {}
    return dict(models={item['id']: mark(item) for item in saved.get('models', ())},
                services={name: mark(item) for name, item in saved.get('services', {}).items()},
                stopped=mark([stopped.get('all'), stopped.get('projects') or {}]))


def read(workspace):
    from opendirector.application.library.creation_assets import CreationAssets
    from opendirector.domain.projects import ProjectError
    from opendirector.agent.conversations import ConversationIndex
    from opendirector.application.library.library import Library
    from opendirector.infrastructure.memory_store import MemoryStore
    projects, facts = open_projects(workspace), {}
    catalog = projects.list_projects()
    mark = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    for project in catalog['projects']:
        snapshot = projects.snapshot(project['id'])
        assets, media = CreationAssets(projects), {}
        for asset in snapshot.assets:
            try:
                stream, _ = assets.open_media(project['id'], asset.id)  # Verifies the recorded SHA-256.
                stream.close()
                media[str(asset.id)] = asset.fingerprint
            except (ProjectError, OSError) as error:
                media[str(asset.id)] = f'unreadable: {getattr(error, "code", type(error).__name__)}'
        directory = projects.root / str(project['id'])
        talk = ConversationIndex(directory, project['id']) if (directory / 'agent-runs/conversations').is_dir() else None
        documents = [document.model_dump(mode='json') for document in snapshot.editorDocuments]
        timelines = [document['data'] for document in documents if document['kind'] == 'timeline']
        facts[str(project['id'])] = dict(
            soundTracks=sum(track['kind'] == 'audio' for data in timelines for track in data['tracks']),
            subtitles=sum(len(data.get('overlays') or ()) for data in timelines),
            workshopRuns=sum(len(document['data'].get('runs') or ()) for document in documents),
            conversations=mark([talk.get(item) for item in sorted(talk.data['items'])]) if talk else None,
            memory=mark([record.model_dump(mode='json') for record in MemoryStore(directory).read_versions()[0]])
            if (directory / 'memory').is_dir() else None,
            name=snapshot.project.name, revision=snapshot.project.revision, media=media,
            language=getattr(snapshot.project, 'sourceCreativeLanguage', None),
            canvas=len(snapshot.canvasItems), jobs=len(snapshot.jobs), adopted=sorted(str(spec.currentResultId) for spec in snapshot.generationSpecs if spec.currentResultId),
            documents=hashlib.sha256(json.dumps([document.model_dump(mode='json') for document in snapshot.editorDocuments], sort_keys=True).encode()).hexdigest())
    library = {str(item.id): mark(item.model_dump(mode='json')) for item in Library(projects).list()}
    return dict(projects=facts, library=library, owned=owned_state(workspace), warnings=catalog['warnings'], unreadable=[str(item) for item in catalog.get('unreadable', ())])


def sample(workspace):
    import io
    import wave
    from fastapi.testclient import TestClient
    from PIL import Image
    from opendirector.application.character_workshop import CharacterWorkshop
    from opendirector.application.library.library import Library
    from opendirector.domain.creation.commands import parse_command
    from opendirector.infrastructure.local_projects import LocalProjects
    from opendirector_api.main import create_app
    from opendirector.infrastructure.creation_uploads import CreationUploads
    from opendirector.media.character_workshop import ffmpeg
    projects = open_projects(workspace)
    for name in ('驗收樣本甲', 'Acceptance Sample B'):
        pid, session = uuid4(), str(uuid4())

        def send(kind, **payload):
            receipt = projects.execute(parse_command(dict(commandId=uuid4(), projectId=pid, type=kind, expectedVersions=[], payload=payload)), session=session)
            assert receipt.status == 'applied', receipt
        send('project.create', name=name)
        projects.open(pid, session)
        picture, sound = io.BytesIO(), io.BytesIO()
        Image.effect_noise((320, 180), 60).convert('RGB').save(picture, 'PNG')
        with wave.open(sound, 'wb') as stream:
            stream.setnchannels(2), stream.setsampwidth(2), stream.setframerate(48000), stream.writeframes(os.urandom(48000 * 4))
        clip = Path(workspace) / 'sample.mp4'
        ffmpeg('-f', 'lavfi', '-i', 'testsrc2=size=160x96:rate=24:duration=1', '-pix_fmt', 'yuv420p', clip)
        face = (Path(__file__).resolve().parent.parent / 'apps/web/public/fonts/NotoSansCJKsc-Regular.otf').read_bytes()
        for file, data, kind in (('首圖.png', picture.getvalue(), 'image'), ('對白.wav', sound.getvalue(), 'audio'),
                                 ('鏡 3.mp4', clip.read_bytes(), 'video'), ('Noto.otf', face, 'file')):
            writer = CreationUploads(projects).begin(pid, uuid4(), session, file)
            writer.write(data)
            info = writer.finish()
            send('asset.import', uploadHandle=info.id, name=file, expectedKind=kind)
        clip.unlink()
        image, audio, video, face = projects.snapshot(pid).assets
        ref = lambda asset: dict(assetId=asset.id, revision=asset.revision, fingerprint=asset.fingerprint, kind=asset.kind)
        line = lambda name, start, end, text: dict(id=name, start=start, end=end, text=text, x=.1, y=.8, maxWidth=.8, fontId='f1',
                                                   style=dict(fontSize=32, color='#FFFFFF', align='center', lineHeight=1.2))
        editor, workshop, segment = uuid4(), uuid4(), dict(id=str(uuid4()), start=0, end=.8, intent='replace')
        # More candidates and prompt drafts than an older version keeps.
        attempt = lambda kind, number: dict(id=uuid4(), segmentId=segment['id'], kind=kind, source=ref(video), segment=segment,
                                            status='succeeded', generationSeconds=4, characters=[], modelConfigId=uuid4(), analysisModelId=uuid4(), prompt=f'{kind} {number}', **({'candidateNumber': number} if kind == 'video' else {}))
        send('creation.batch', operations=[
            dict(type='editor.create', payload=dict(document=dict(id=editor, projectId=pid, kind='timeline', data=dict(width=1280, height=720, fps=24, fonts=[dict(id='f1', title='Noto', asset=ref(face))], overlays=[line('s1', 0, 1, '今天誰顧店？'), line('s2', 1, 2, 'Who is minding the shop?')], tracks=[
                dict(id='v1', kind='visual', title='Picture', clips=[dict(id='c1', resource=dict(asset=ref(image), title='首圖'), inPoint=0, outPoint=2)]),
                dict(id='a1', kind='audio', title='Dialogue｜zh-TW', clips=[dict(id='c2', resource=dict(asset=ref(audio), title='對白', durationSeconds=1), start=0, inPoint=0, outPoint=1)])])))),
            dict(type='canvas.show', payload=dict(item=dict(id=uuid4(), projectId=pid, kind='timeline', title='Timeline',
                                                             binding=dict(role='editor', objectRef=dict(id=editor, kind='timeline')))))])
        send('editor.create', document=dict(id=workshop, projectId=pid, kind='character_workshop', data={}))
        service = CharacterWorkshop(projects, None)
        service.save(service.get(pid, workshop), dict(source=ref(video), duration=.8, segments=[segment], runs=[
            attempt(kind, number) for kind in ('video', 'prompt') for number in range(1, 8)]), session=session)
        remember(projects.root / str(pid), pid)
        (projects.root / str(pid) / '.opendirector/skills/voice').mkdir(parents=True)
        (projects.root / str(pid) / '.opendirector/skills/voice/SKILL.md').write_text('---\nname: voice\ndescription: Voice notes\n---\n', encoding='utf-8')
        projects.local.release(session)
    Library(projects).upload(picture.getvalue(), '道具：紙箱', 'image/png')
    state = Path(workspace) / '.opendirector'
    (state / 'skills/house-style').mkdir(parents=True)
    (state / 'skills/house-style/SKILL.md').write_text('---\nname: house-style\ndescription: House style\n---\n', encoding='utf-8')
    (state / 'video-gateway.yaml').write_text('# acceptance sample\n', encoding='utf-8')
    with TestClient(create_app(LocalProjects(Path(workspace))), headers=HEADERS) as client:
        assert client.post('/api/model-configs', json={**MODEL, 'modelId': 'owner-model', 'authMode': 'bearer', 'apiKey': 'acceptance-only'}).is_success
        assert client.patch('/api/settings', json={'removeWatermark': False}).is_success
        root, headers = f'/api/creation/projects/{pid}', {**HEADERS, 'X-OpenDirector-Session': str(uuid4())}
        assert client.post(root + '/open', headers=headers).is_success
        talk = client.get(root + '/assistant', headers=headers).json()['conversationId']
        saved = client.put(root + '/assistant/draft', headers=headers, json={'conversationId': talk, 'draft': '第 3 鏡先不要動'})
        assert saved.is_success, saved.text
    projects.local.release(headers['X-OpenDirector-Session'])
    return {}


def remember(directory, project_id):
    from opendirector.domain.memory import MemoryEvidence, MemoryRecord
    from opendirector.infrastructure.memory_store import MemoryStore
    evidence = MemoryEvidence(turnId=uuid4(), conversationId=uuid4(), configFingerprint='sha256:' + 'a' * 64, source='remember')
    MemoryStore(directory).append_record(MemoryRecord(
        seq=1, id=uuid4(), projectId=project_id, kind='decision', status='active', subject='ending', text='結尾留白', summary='結尾留白',
        evidence=(evidence,), confidence=1, source='acceptance', createdAt='2026-01-01T00:00:00Z', updatedAt='2026-01-01T00:00:00Z'))


def edit(workspace):
    """Add a text and a canvas node to it, in the new version."""
    from opendirector.application.creation.creation_canvas import asset_ref
    from opendirector.domain.creation.commands import parse_command
    projects, edited = open_projects(workspace), {}
    for project in projects.list_projects()['projects']:
        pid, session = project['id'], str(uuid4())
        projects.open(pid, session)

        def send(kind, **payload):
            receipt = projects.execute(parse_command(dict(commandId=uuid4(), projectId=pid, type=kind, expectedVersions=[], payload=payload)), session=session)
            assert receipt.status == 'applied', receipt
        known = {asset.id for asset in projects.snapshot(pid).assets}
        send('asset.writeText', name='acceptance.md', text='edited by the new version')
        asset, = [asset for asset in projects.snapshot(pid).assets if asset.id not in known]
        send('canvas.show', item=dict(id=uuid4(), projectId=pid, kind='text', title='Acceptance',
                                      binding=dict(role='material', objectRef=asset_ref(asset))))
        projects.local.release(session)
        edited[str(pid)] = str(asset.id)
    return edited


def change(workspace):
    """Only through the running application, as the interface does it."""
    from fastapi.testclient import TestClient
    from opendirector.infrastructure.local_projects import LocalProjects
    from opendirector_api.main import create_app
    done = {}

    def ok(response):
        assert response.is_success, (response.status_code, response.text[:300])
        return response.json() if response.content else None
    with TestClient(create_app(LocalProjects(Path(workspace))), headers=HEADERS) as client:
        models = lambda: {item['id']: item['modelId'] for item in ok(client.get('/api/model-configs'))}
        before = models()
        added = ok(client.post('/api/model-configs', json=MODEL))['id']
        done['add'] = models() == {**before, added: MODEL['modelId']}
        ok(client.patch(f'/api/model-configs/{added}', json={**MODEL, 'modelId': 'acceptance-model-2'}))
        done['replace'] = models() == {**before, added: 'acceptance-model-2'}
        ok(client.patch(f'/api/model-configs/{added}', json=MODEL))
        done['restore'] = models() == {**before, added: MODEL['modelId']}
        ok(client.delete(f'/api/model-configs/{added}'))
        done['disable'] = models() == before
        ok(client.post('/api/care/stop', json={}))
        done['stop'] = ok(client.get('/api/care?scan=false'))['stop']['all']['action'] == 'stop'
    with TestClient(create_app(LocalProjects(Path(workspace))), headers=HEADERS) as client:
        state = ok(client.get('/api/care?scan=false'))['stop']
        done['stop_survives_restart'] = state['all'] is not None and not any(state['activity'].values())
        ok(client.post('/api/care/continue', json={}))
        done['continue_starts_nothing'] = not any(ok(client.get('/api/care?scan=false'))['stop']['activity'].values())
        pid = str(uuid4())
        body = dict(type='project.create', commandId=str(uuid4()), projectId=pid, expectedVersions=[], payload=dict(name='New work', sourceCreativeLanguage='en'))
        receipt = ok(client.post(f'/api/creation/projects/{pid}/commands', json=body))
        done['new_project'] = receipt['status'] == 'applied'
        done['repair_scan'] = [f"{item['code']}" for item in ok(client.get('/api/care?deep=true'))['issues']]
    return dict(done=done, newProject=pid, owned=owned_state(workspace))


# -- driver -----------------------------------------------------------------------------

def run(step, source, workspace):
    environment = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1',
                   'PYTHONPATH': os.pathsep.join([str(source / 'packages/core/src'), str(source / 'apps/api/src')])}
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--step', step, '--workspace', str(workspace)],
                            env=environment, capture_output=True, encoding='utf-8')
    if result.returncode:
        raise SystemExit(f'{step} failed with {source}:\n{result.stderr[-3000:]}')
    return json.loads(result.stdout.splitlines()[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--old', type=Path)
    parser.add_argument('--new', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--workspace', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--step', choices=['read', 'sample', 'change', 'edit'], help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.step:
        print(json.dumps({'read': read, 'sample': sample, 'change': change, 'edit': edit}[options.step](options.workspace), ensure_ascii=False))
        return
    if options.backup:
        if options.workspace is None:
            parser.error('--backup needs --workspace')
        print(json.dumps(back_up(options.workspace, options.backup), ensure_ascii=False))
        return
    if options.old is None:
        parser.error('--old is required')
    with tempfile.TemporaryDirectory(prefix='xiaogu-accept-') as folder:
        copy, backup = Path(folder) / 'workspace', Path(folder) / 'backup'
        original = tree(options.workspace) if options.workspace else None
        if options.workspace:
            back_up(options.workspace, copy)
        else:
            copy.mkdir()
            run('sample', options.old, copy)
        before = run('read', options.old, copy)
        back_up(copy, backup)
        saved = tree(backup)
        upgraded = run('read', options.new, copy)
        opened = tree(copy)
        started = run('edit', options.new, copy) and tree(copy)  # An edit moves project.json on and adds files; it changes no other.
        shutil.rmtree(copy)
        shutil.copytree(backup, copy)
        changed = run('change', options.new, copy)
        rolled_back = run('read', options.old, copy)
        same = {pid: rolled_back['projects'].get(pid) == facts for pid, facts in before['projects'].items()}
        after = tree(copy)
        kept_data = lambda now, moved='': all(now.get(name) == value for name, value in saved.items() if Path(name).name != moved
                                              and (name.split('/')[0] != '.opendirector' or name.split('/')[1] not in WRITTEN))
        edited = run('edit', options.new, copy)
        reopened = run('read', options.old, copy)
        kept = [pid in edited and reopened['projects'][pid]['media'].get(edited[pid], '').startswith('sha256:')
                and reopened['projects'][pid]['media'].items() >= facts['media'].items()
                and all(reopened['projects'][pid][name] == facts[name] for name in (
                    'name', 'documents', 'adopted', 'jobs', 'soundTracks', 'subtitles', 'workshopRuns', 'conversations', 'memory'))
                and reopened['projects'][pid]['canvas'] == facts['canvas'] + 1 for pid, facts in before['projects'].items()]
        shutil.rmtree(copy)
        back_up(backup, copy)
        restored = tree(copy, skip=()) == tree(backup, skip=()) and tree(copy) == saved and run('read', options.old, copy) == before
        checks = {
            'upgrade_reads_every_project_unchanged': {**upgraded, 'warnings': None} == {**before, 'warnings': None},
            'opening_changes_no_kept_file': opened == saved,
            'existing_files_untouched': kept_data(after) and kept_data(started, 'project.json'),
            'models_keys_and_stop_kept': changed['owned'] == before['owned'],
            'library_and_memory_kept': rolled_back['library'] == before['library'] and all(
                rolled_back['projects'][pid][name] == facts[name] for pid, facts in before['projects'].items() for name in ('memory', 'conversations')),
            'rollback_reads_every_old_project_unchanged': all(same.values()),
            'old_version_reads_projects_edited_by_the_new_one': all(kept),
            'restored_backup_is_identical': restored,
            **({'original_workspace_untouched': tree(options.workspace) == original} if original is not None else {}),
            **{name: value for name, value in changed['done'].items() if isinstance(value, bool)},
        }
        media = [value for facts in before['projects'].values() for value in facts['media'].values()]
        report = dict(checks=checks, projects=len(before['projects']), mediaVerified=sum(value.startswith('sha256:') for value in media),
                      mediaUnreadableBefore=[value for value in media if not value.startswith('sha256:')], files=len(saved),
                      keptStateFiles=sum(name.startswith('.opendirector/') for name in saved), notCompared=sorted(REBUILT),
                      **{name: sum(facts[name] for facts in before['projects'].values()) for name in ('soundTracks', 'subtitles', 'workshopRuns')},
                      newWorkReadableByOldVersion=changed['newProject'] in rolled_back['projects'], issuesFound=changed['done']['repair_scan'],
                      passed=all(checks.values()))
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if options.report:
        options.report.write_text(text + '\n', encoding='utf-8')
    print(text)
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
