"""Explicit local sharing and recovery. Never sends files to another person/service."""
import csv
import hashlib
import io
import os
import shutil
import stat
import sys
import zipfile
from pathlib import PurePosixPath

from storage import StorageError, atomic_write, csv_text, digest, new_id, plain, read_text, valid_id


def approve(message, confirmed):
    print(message)
    if confirmed:
        return True
    if not sys.stdin.isatty():
        print('Preview only. Use --confirm to approve this action.')
        return False
    return input('Approve? Say/type yes, or Enter to stop: ').strip().lower() in {'y', 'yes'}


def source_snapshot(store, entry_id, include_reflections):
    row = store.load(entry_id)
    if row['kind'] != 'entry' or row['state'] in {'capturing', 'draft'}:
        raise StorageError('Choose finished original entries; drafts must be explicitly processed or saved first.')
    raw = read_text(store.raw(entry_id), 20000)
    if digest(raw) != row['raw_hash']:
        raise StorageError('Original changed; resolve it before building a brief.')
    notes = [read_text(path, 12000) for path in sorted((store.root / 'data/corrections').glob(entry_id + '_*.md'))]
    reflection = ''
    if include_reflections:
        if row['review'] != 'accepted':
            raise StorageError('Only reflections you explicitly accepted can be included.')
        reflection = store.verified_output(row)
    fingerprint = digest(csv_text(('raw', 'notes', 'reflection', 'review'), [{
        'raw': raw, 'notes': '\n'.join(notes), 'reflection': reflection, 'review': row['review']}]))
    return row, raw, notes, reflection, fingerprint


def brief(store, ids, include_reflections=False):
    ids = list(dict.fromkeys(ids))
    if not 1 <= len(ids) <= 10:
        raise StorageError('Choose 1–10 entries for a brief.')
    with store.lock():
        parts = ['# My session brief\n\nSelected by me for discussion. This is not a clinical assessment.\n'
                 '\n## What I want to discuss\n[Optional: replace this with my priorities.]\n']
        fingerprints = []
        for entry_id in ids:
            row, raw, notes, reflection, fingerprint = source_snapshot(store, entry_id, include_reflections)
            parts.append(f'\n## My words — {entry_id}\nRecorded: {row["created_at"]}; energy: {row["spoons"]}\n\n'
                         + '\n'.join('> ' + line for line in plain(raw).splitlines()) + '\n')
            for note in notes:
                parts.append('\n### My correction\n' + plain(note) + '\n')
            if reflection:
                parts.append('\n### AI reflection I accepted for discussion\n' + plain(reflection) + '\n')
            fingerprints.append(fingerprint)
        text = ''.join(parts)
        if len(text) > 30000:
            raise StorageError('Brief is too long. Choose fewer entries; nothing was truncated.')
        brief_id = new_id()
        atomic_write(store.path(f'data/exports/draft_{brief_id}.md'), text)
        receipt = dict(id=brief_id, sources=';'.join(ids), fingerprints=';'.join(fingerprints),
                       reflections=str(include_reflections), approved_hash='')
        atomic_write(store.path(f'data/exports/{brief_id}.csv'), csv_text(tuple(receipt), [receipt]))
    print(text)
    print(f'Local draft: {brief_id}. Use sm x to preview and approve. Nothing shared.')


def receipt(store, brief_id):
    valid_id(brief_id)
    try:
        rows = list(csv.DictReader(io.StringIO(read_text(store.path(f'data/exports/{brief_id}.csv'), 16000))))
        row = rows[0]
        if len(rows) != 1 or row.get('id') != brief_id or any(row.get(k) is None for k in ('sources', 'fingerprints', 'reflections', 'approved_hash')):
            raise ValueError
        if row['reflections'] not in {'True', 'False'}:
            raise ValueError
        return row
    except (ValueError, IndexError, csv.Error) as exc:
        raise StorageError('Brief receipt needs repair; export stopped.') from exc


def export_snapshot(store, brief_id):
    manifest = receipt(store, brief_id)
    ids, hashes = manifest['sources'].split(';'), manifest['fingerprints'].split(';')
    if not ids or len(ids) != len(hashes):
        raise StorageError('Brief provenance is incomplete.')
    for entry_id, expected in zip(ids, hashes):
        if source_snapshot(store, entry_id, manifest['reflections'] == 'True')[-1] != expected:
            raise StorageError('An entry or correction changed. Rebuild the brief before exporting.')
    text = read_text(store.path(f'data/exports/draft_{brief_id}.md'), 30000)
    if not text.strip() or plain(text) != text:
        raise StorageError('Draft is empty or contains terminal control characters.')
    return manifest, text


def export(store, brief_id, confirmed=False):
    with store.lock():
        manifest, text = export_snapshot(store, brief_id)
    print(text)
    if not approve('Save this exact preview as an approved local export? No transmission occurs.', confirmed):
        return
    with store.lock():
        current, current_text = export_snapshot(store, brief_id)
        if current != manifest or current_text != text:
            raise StorageError('Draft or sources changed during preview. Preview it again.')
        target = store.path(f'data/exports/approved_{brief_id}.md')
        if target.exists():
            if digest(read_text(target, 30000)) == digest(text):
                print('Already approved: ' + str(target))
                return
            raise StorageError('An approved copy already exists. Build a new brief to revise it.')
        atomic_write(target, text)
        manifest['approved_hash'] = digest(text)
        atomic_write(store.path(f'data/exports/{brief_id}.csv'), csv_text(tuple(manifest), [manifest]))
        print('Approved local file: ' + str(target))


def backup(store):
    # Take worker first, matching the worker's lock order. Never wait on a provider call.
    with store.lock('worker', blocking=False), store.lock():
        store.import_legacy()
        rows, damaged = store.reconcile()
        if damaged or any(row['state'] == 'capturing' for row in rows):
            raise StorageError('Finish capture and repair damaged metadata before backup.')
        backup_id = new_id()
        target = store.path(f'data/backups/{backup_id}.zip')
        if target.exists():
            raise StorageError('Backup ID collision; existing backup preserved.')
        temporary = store.path(f'data/backups/.pending-{backup_id}')
        manifest = []
        total = 0
        try:
            with zipfile.ZipFile(temporary, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
                for directory in ('raw', 'synthesis', 'data/records', 'data/prompts', 'data/corrections', 'data/revisions', 'data/exports'):
                    for path in sorted((store.root / directory).iterdir()):
                        if not path.is_file() or path.name.startswith('.'):
                            continue
                        if path.is_symlink():
                            raise StorageError('Remove archive symbolic links before backup.')
                        if path.stat().st_size + total > 128_000_000:
                            raise StorageError('Backup exceeds the supported snapshot limit.')
                        data = path.read_bytes()
                        total += len(data)
                        if total > 128_000_000 or len(manifest) >= 10000:
                            raise StorageError('Backup exceeds the supported snapshot limit.')
                        name = path.relative_to(store.root).as_posix()
                        archive.writestr(name, data)
                        manifest.append(dict(path=name, sha256=hashlib.sha256(data).hexdigest()))
                archive.writestr('manifest.csv', csv_text(('path', 'sha256'), manifest))
            with temporary.open('rb') as handle:
                os.fsync(handle.fileno())
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    print(f'Backup: {target}\nPrivate plaintext snapshot; not encrypted. Credentials and processing consent excluded. Keep on protected storage.')


def restore(store, backup_id):
    """Restore beside the active archive. No overwrite, implicit merge, or extraction links."""
    valid_id(backup_id)
    source = store.path(f'data/backups/{backup_id}.zip')
    recovery = store.path(f'data/restores/{new_id()}')
    destination = recovery / 'shadow_mirror'
    allowed = {'raw', 'synthesis', 'data/records', 'data/prompts', 'data/corrections', 'data/revisions', 'data/exports'}
    with store.lock('worker', blocking=False), store.lock():
        recovery.mkdir(mode=0o700, exist_ok=False)
        try:
            with zipfile.ZipFile(source) as archive:
                infos = archive.infolist()
                names = [info.filename for info in infos]
                if len(names) != len(set(names)) or len(names) > 10001 or sum(i.file_size for i in infos) > 128_000_000:
                    raise StorageError('Invalid or oversized backup.')
                if archive.getinfo('manifest.csv').file_size > 2_000_000:
                    raise StorageError('Backup manifest exceeds its supported limit.')
                manifest_bytes = archive.read('manifest.csv')
                rows = list(csv.DictReader(io.StringIO(manifest_bytes.decode('utf-8'))))
                expected = {row['path']: row['sha256'] for row in rows}
                if len(expected) != len(rows) or set(names) != set(expected) | {'manifest.csv'}:
                    raise StorageError('Backup manifest does not match its contents.')
                for info in infos:
                    if info.filename == 'manifest.csv':
                        continue
                    path = PurePosixPath(info.filename)
                    if (path.is_absolute() or '..' in path.parts or str(path.parent) not in allowed
                            or path.name.startswith('.') or '\\' in info.filename
                            or stat.S_ISLNK(info.external_attr >> 16)):
                        raise StorageError('Unsafe backup path; restore stopped.')
                    data = archive.read(info)
                    if hashlib.sha256(data).hexdigest() != expected[info.filename]:
                        raise StorageError('Backup content failed its integrity check.')
                    target = destination.joinpath(*path.parts)
                    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                    with target.open('xb') as handle:
                        handle.write(data)
                from storage import Store
                restored = Store(destination)
                restored_rows, damaged = restored.records()
                if damaged:
                    raise StorageError('Backup metadata failed validation.')
                for row in restored_rows:
                    if row['kind'] == 'entry' and row['raw_hash'] and digest(read_text(restored.raw(row['id']))) != row['raw_hash']:
                        raise StorageError('Backup original failed its integrity check.')
                    if row['state'] == 'complete':
                        restored.verified_output(row)
                    elif row['state'] in {'queued', 'running', 'capturing'}:
                        row.update(state='draft' if row['state'] == 'capturing' else 'saved', error='')
                        restored.save(row)
        except Exception as exc:
            if recovery.exists():
                shutil.rmtree(recovery)  # Only the freshly created isolated recovery directory.
            if isinstance(exc, StorageError):
                raise
            raise StorageError('Backup could not be restored; active archive unchanged.') from None
    print(f'Restored separately: {destination}\nActive archive unchanged. AI is off in the restored copy.\n'
          f'To review it: XDG_CONFIG_HOME="{recovery}" shadow-mirror --review')


def deletion_plan(store, entry_id):
    store.import_legacy()
    rows, damaged = store.reconcile()
    if damaged:
        raise StorageError('Repair damaged metadata before deletion so dependent files can be found.')
    target_row = store.load(entry_id)
    if target_row['state'] == 'capturing':
        raise StorageError('Finish capture before deletion.')
    ids = {entry_id}
    for row in rows:
        if entry_id in row['sources'].split(';'):
            ids.add(row['id'])
    files = set()
    for item in ids:
        files.update([store.raw(item), store.output(item), store.record_path(item), store.path('logs/failed_' + item)])
        for directory in ('data/corrections', 'data/revisions'):
            files.update((store.root / directory).glob(item + '_*.md'))
    for manifest_file in (store.root / 'data/exports').glob('*.csv'):
        manifest = receipt(store, manifest_file.stem)
        if ids.intersection(manifest['sources'].split(';')):
            files.update([manifest_file, store.path(f'data/exports/draft_{manifest_file.stem}.md'),
                          store.path(f'data/exports/approved_{manifest_file.stem}.md')])
    old_index = store.path('data/entries.csv')
    replacement = None
    if old_index.exists():
        reader = csv.DictReader(io.StringIO(read_text(old_index)))
        old_rows = list(reader)
        if not reader.fieldnames or 'timestamp' not in reader.fieldnames or any(None in row or any(v is None for v in row.values()) for row in old_rows):
            raise StorageError('Legacy history is malformed. Repair it before deletion.')
        replacement = csv_text(reader.fieldnames, [row for row in old_rows if row['timestamp'] not in ids])
    files.update([store.path('logs/process.log'), store.path('logs/telemetry.csv')])
    existing = [path for path in files if path.exists()]
    fingerprints = {str(path): digest(read_text(path)) for path in existing}
    if old_index.exists():
        fingerprints[str(old_index)] = digest(read_text(old_index))
    return ids, existing, fingerprints, replacement


def delete(store, entry_id, confirmed=False):
    valid_id(entry_id)
    with store.lock('worker', blocking=False), store.lock():
        ids, existing, fingerprints, replacement = deletion_plan(store, entry_id)
    print('Entries and dependent pattern records: ' + ', '.join(sorted(ids)))
    print(f'{len(existing)} local files, related briefs/corrections, and shared legacy logs are in scope.')
    if not approve('Delete these local records? Backups and copies outside this archive remain; deletion is not secure erasure.', confirmed):
        return
    with store.lock('worker', blocking=False), store.lock():
        current_ids, current_files, current_hashes, current_replacement = deletion_plan(store, entry_id)
        if current_ids != ids or current_hashes != fingerprints or current_replacement != replacement:
            raise StorageError('Archive changed during preview. Preview deletion again.')
        if replacement is not None:
            atomic_write(store.path('data/entries.csv'), replacement)
        for path in sorted(current_files, key=lambda p: p.parent == store.root / 'data/records'):
            if path.is_symlink():
                raise StorageError('Symbolic link encountered; deletion stopped.')
            path.unlink(missing_ok=True)
        store.rebuild_index()
        print('Local deletion complete. Existing backups and external copies were not changed.')
