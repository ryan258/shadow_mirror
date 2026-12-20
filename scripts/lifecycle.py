"""Explicit local sharing and recovery. Never sends files to another person/service."""
import csv
import hashlib
import io
import json
import os
import re
import shlex
import stat
import sys
import tempfile
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path, PurePosixPath

from storage import (DELETION_JOURNAL, ID_PATTERN, StorageError, Store, atomic_write, csv_text, digest, markdown_text,
                     new_id, now, open_ordinary, plain, read_text, sync_directory, valid_id)

BRIEF_FIELDS = ('id', 'sources', 'fingerprints', 'reflections', 'approved_hash')
DATED_BRIEF_FIELDS = (*BRIEF_FIELDS, 'created_at')
SNAPSHOT_DIRS = ('raw', 'synthesis', 'data/records', 'data/prompts', 'data/corrections',
                 'data/revisions', 'data/exports')
LEGACY_FILES = ('prompt.md', 'data/entries.csv')
MAX_SNAPSHOT_BYTES = 128_000_000
MAX_SNAPSHOT_FILES = 10_000
MAX_MANIFEST_BYTES = 2_000_000
SHA256 = re.compile(r'[a-f0-9]{64}\Z')


def approve(message, confirmed):
    print(message)
    if confirmed:
        return True
    if not sys.stdin.isatty() or not sys.stdout.isatty():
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
    notes, note_chars = [], 0
    for path in sorted((store.root / 'data/corrections').glob(entry_id + '_*.md')):
        note = read_text(path, 12000)
        note_chars += len(note)
        if note_chars > 30000:
            raise StorageError('Corrections exceed the brief limit. The notes remain in the archive.')
        notes.append(note)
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
            recorded = markdown_text(' '.join(row['created_at'].split()))
            parts.append(f'\n## My words — {entry_id}\nRecorded: {recorded}; energy: {row["spoons"]}\n\n'
                         + '\n'.join('> ' + line for line in markdown_text(raw).splitlines()) + '\n')
            for note in notes:
                parts.append('\n### My correction\n' + markdown_text(note) + '\n')
            if reflection:
                longest = max((len(run) for run in re.findall(r'`+', reflection)), default=0)
                fence = '`' * max(3, longest + 1)
                parts.append(f'\n### AI reflection I accepted for discussion\n{fence}\n'
                             + plain(reflection) + f'\n{fence}\n')
            fingerprints.append(fingerprint)
        text = ''.join(parts)
        if len(text) > 30000:
            raise StorageError('Brief is too long. Choose fewer entries; nothing was truncated.')
        brief_id = new_id()
        manifest = dict(id=brief_id, sources=';'.join(ids), fingerprints=';'.join(fingerprints),
                        reflections=str(include_reflections), approved_hash='', created_at=now())
        # Publish the source receipt first so deletion can find every committed draft.
        atomic_write(store.path(f'data/exports/{brief_id}.csv'), csv_text(DATED_BRIEF_FIELDS, [manifest]))
        atomic_write(store.path(f'data/exports/draft_{brief_id}.md'), text)
    print(text)
    print(f'Local draft: {brief_id}. Use sm x to preview and approve. Nothing shared.')


def receipt(store, brief_id):
    valid_id(brief_id)
    try:
        rows = list(csv.DictReader(io.StringIO(read_text(store.path(f'data/exports/{brief_id}.csv'), 16000)),
                                   strict=True))
        row = rows[0]
        if (len(rows) != 1 or row.get('id') != brief_id
                or set(row) not in (set(BRIEF_FIELDS), set(DATED_BRIEF_FIELDS))):
            raise ValueError
        if any(value is None for value in row.values()) or row['reflections'] not in {'True', 'False'}:
            raise ValueError
        if 'created_at' in row and datetime.fromisoformat(row['created_at']).tzinfo is None:
            raise ValueError
        ids, hashes = row['sources'].split(';'), row['fingerprints'].split(';')
        if (not 1 <= len(ids) <= 10 or len(ids) != len(set(ids)) or len(ids) != len(hashes)
                or any(not ID_PATTERN.fullmatch(item) for item in ids)
                or any(not SHA256.fullmatch(item) for item in hashes)
                or (row['approved_hash'] and not SHA256.fullmatch(row['approved_hash']))):
            raise ValueError
        return row
    except (ValueError, IndexError, OSError, UnicodeError, csv.Error) as exc:
        raise StorageError('Brief receipt needs repair; export stopped.') from exc


def latest_brief(store):
    skipped = 0
    candidates = []
    with store.lock():
        for path in (store.root / 'data/exports').glob('draft_*.md'):
            try:
                if path.is_symlink() or not path.is_file():
                    raise StorageError('Brief draft is not an ordinary file.')
                manifest = receipt(store, path.stem[6:])
            except StorageError:
                skipped += 1
                continue
            brief_id = manifest['id']
            candidates.append((brief_id[:15], manifest.get('created_at', ''), brief_id))
    if not candidates:
        raise StorageError('No usable brief yet. Use sm b to make a new one or sm doctor to check recovery.')
    if skipped:
        print(f'Skipped {skipped} unusable brief drafts. See sm doctor for their paths.', file=sys.stderr)
    return max(candidates)[-1]


def export_snapshot(store, brief_id):
    manifest = receipt(store, brief_id)
    ids, hashes = manifest['sources'].split(';'), manifest['fingerprints'].split(';')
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
        expected = digest(text)
        if manifest['approved_hash'] and manifest['approved_hash'] != expected:
            raise StorageError('This brief was already approved. Build a new brief to revise it.')
        if target.exists():
            if digest(read_text(target, 30000)) != expected:
                raise StorageError('An approved copy already exists. Build a new brief to revise it.')
        else:
            atomic_write(target, text)
        if not manifest['approved_hash']:
            manifest['approved_hash'] = expected
            fields = DATED_BRIEF_FIELDS if 'created_at' in manifest else BRIEF_FIELDS
            atomic_write(store.path(f'data/exports/{brief_id}.csv'), csv_text(fields, [manifest]))
        print('Approved local file: ' + str(target))


def snapshot_members(archive):
    infos = archive.infolist()
    names = {info.filename for info in infos}
    if (len(infos) != len(names) or len(infos) > MAX_SNAPSHOT_FILES + 1
            or sum(info.file_size for info in infos) > MAX_SNAPSHOT_BYTES
            or 'manifest.csv' not in names):
        raise StorageError('Invalid or oversized backup.')
    for info in infos:
        name = info.filename
        path = PurePosixPath(name)
        if (info.is_dir() or stat.S_IFMT(info.external_attr >> 16) not in {0, stat.S_IFREG}
                or info.orig_filename != name or path.is_absolute() or path.as_posix() != name or '..' in path.parts
                or path.name.startswith('.') or '\\' in name or plain(name) != name
                or '\n' in name or '\t' in name):
            raise StorageError('Unsafe backup path.')
        if name not in ('manifest.csv', *LEGACY_FILES) and str(path.parent) not in SNAPSHOT_DIRS:
            raise StorageError('Unexpected backup path.')
    manifest = archive.getinfo('manifest.csv')
    if manifest.file_size > MAX_MANIFEST_BYTES:
        raise StorageError('Backup manifest exceeds its supported limit.')
    reader = csv.DictReader(io.StringIO(archive.read(manifest).decode('utf-8')), strict=True)
    if reader.fieldnames != ['path', 'sha256']:
        raise StorageError('Invalid backup manifest.')
    expected = {}
    for row in reader:
        name, sha = row['path'], row['sha256']
        if None in row or name in expected or not sha or not SHA256.fullmatch(sha):
            raise StorageError('Invalid backup manifest.')
        expected[name] = sha
    if set(expected) != names - {'manifest.csv'}:
        raise StorageError('Backup manifest does not match its contents.')
    return [(info, expected[info.filename]) for info in infos if info.filename != 'manifest.csv']


def copy_snapshot_bytes(source, destination, limit):
    sha = hashlib.sha256()
    total = 0
    for chunk in iter(lambda: source.read(65536), b''):
        total += len(chunk)
        if total > limit:
            raise StorageError('Backup exceeds the supported snapshot limit.')
        destination.write(chunk)
        sha.update(chunk)
    return sha.hexdigest(), total


def backup(store):
    # The worker publishes under this lock. A provider request can continue independently.
    with store.lock():
        pending = pending_deletion(store)
        if pending:
            raise StorageError(f'Finish the approved deletion with sm delete {pending} before backup.')
        unresolved = store.import_legacy()
        rows, damaged = store.reconcile(verify=False)
        if any(row['state'] == 'capturing' for row in rows):
            raise StorageError('Finish capture before backup.')
        backup_id = new_id()
        target = store.path(f'data/backups/{backup_id}.zip')
        if target.exists():
            raise StorageError('Backup ID collision; existing backup preserved.')
        temporary = store.path(f'data/backups/.pending-{backup_id}')
        paths = [store.root / name for name in LEGACY_FILES]
        for directory in SNAPSHOT_DIRS:
            paths.extend(sorted((store.root / directory).iterdir()))
        manifest, total = [], 0
        try:
            with zipfile.ZipFile(temporary, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
                for path in paths:
                    if path.name.startswith('.') or (not path.is_symlink() and not path.exists()):
                        continue
                    if path.is_symlink():
                        raise StorageError('Remove archive symbolic links before backup.')
                    if path.is_dir():
                        continue
                    if len(manifest) >= MAX_SNAPSHOT_FILES:
                        raise StorageError('Backup exceeds the supported snapshot limit.')
                    name = path.relative_to(store.root).as_posix()
                    with open_ordinary(path) as handle, archive.open(name, 'w') as member:
                        sha, size = copy_snapshot_bytes(handle, member, MAX_SNAPSHOT_BYTES - total)
                    total += size
                    manifest.append(dict(path=name, sha256=sha))
                archive.writestr('manifest.csv', csv_text(('path', 'sha256'), manifest))
            with temporary.open('rb') as handle, zipfile.ZipFile(handle) as archive:
                snapshot_members(archive)
                os.fsync(handle.fileno())
            os.replace(temporary, target)
            sync_directory(target.parent)
        finally:
            temporary.unlink(missing_ok=True)
    print(f'Backup: {target}\nPrivate plaintext snapshot. Credentials and processing consent excluded.')
    if unresolved or damaged:
        print('The backup includes original files with unresolved metadata. Restore can recover the original bytes.')


def normalize_restored_records(store):
    unresolved = store.import_legacy()
    rows, damaged = store.records()
    for row in rows:
        changed = False
        try:
            if row['state'] == 'complete':
                store.verified_output(row)
            elif row['kind'] == 'entry' and row['raw_hash']:
                if digest(read_text(store.raw(row['id']))) != row['raw_hash']:
                    raise StorageError('Original differs from its recorded hash.')
        except (StorageError, OSError, UnicodeError):
            unresolved.append(row['id'])
            row.update(state='failed', error='output_integrity' if row['state'] == 'complete' else 'source_integrity')
            changed = True
        if row['state'] == 'capturing':
            row.update(state='draft', error='capture_interrupted')
            try:
                row['raw_hash'] = digest(read_text(store.raw(row['id'])))
            except (StorageError, OSError, UnicodeError):
                row.update(raw_hash='', error='capture_read_failed')
                unresolved.append(row['id'])
            changed = True
        elif row['state'] in {'queued', 'running'}:
            row.update(state='saved', error='')
            changed = True
        if changed:
            store.save(row)
    return len(set(unresolved + damaged))


def restore(store, backup_id):
    """Verify ZIP bytes, then publish a private recovery copy without merging it."""
    valid_id(backup_id)
    source = store.path(f'data/backups/{backup_id}.zip')
    recovery = store.path(f'data/restores/{new_id()}')
    destination = recovery / 'shadow_mirror'
    if recovery.exists():
        raise StorageError('Restore ID collision; existing recovery preserved.')
    try:
        with tempfile.TemporaryDirectory(prefix='.pending-', dir=recovery.parent) as stage:
            restored = Store(Path(stage) / 'recovered' / 'shadow_mirror')
            with open_ordinary(source) as handle, zipfile.ZipFile(handle) as archive:
                for info, expected in snapshot_members(archive):
                    target = restored.path(info.filename)
                    with archive.open(info) as member, target.open('xb') as output:
                        sha, size = copy_snapshot_bytes(member, output, info.file_size)
                        if sha != expected or size != info.file_size:
                            raise StorageError('Backup content failed its integrity check.')
                        output.flush()
                        os.fsync(output.fileno())
            issues = normalize_restored_records(restored)
            for directory, _, _ in os.walk(restored.root.parent, topdown=False):
                sync_directory(directory)
            with store.lock():
                if recovery.exists():
                    raise StorageError('Restore ID collision; existing recovery preserved.')
                os.rename(restored.root.parent, recovery)
                sync_directory(recovery.parent)
    except (OSError, ValueError, csv.Error, zipfile.BadZipFile, RuntimeError) as exc:
        raise StorageError('Backup could not be restored; the active archive is safe.') from exc
    launcher = Path(__file__).resolve().parent.parent / 'bin/shadow-mirror'
    prefix = f'XDG_CONFIG_HOME={shlex.quote(str(recovery))} {shlex.quote(str(launcher))}'
    print(f'Restored separately: {destination}\nAI is off in the recovered copy.\nTo review: {prefix} --review')
    if issues:
        print(f'{issues} entries or metadata files need attention. Original bytes were preserved.\n'
              f'To inspect: {prefix} --doctor')


def brief_issues(store):
    issues = []
    directory = store.root / 'data/exports'
    for path in sorted(directory.glob('*.csv')):
        try:
            manifest = receipt(store, path.stem)
        except StorageError:
            issues.append(f'data/exports/{plain(path.name)} (invalid receipt)')
            continue
        if not (directory / f'draft_{path.stem}.md').is_file():
            issues.append(f'data/exports/{path.name} (draft missing)')
        approved = directory / f'approved_{path.stem}.md'
        if bool(manifest['approved_hash']) != approved.is_file():
            issues.append(f'data/exports/{path.name} (approval receipt or snapshot incomplete)')
    for path in sorted(directory.glob('*.md')):
        prefix, _, brief_id = path.stem.partition('_')
        if prefix in {'draft', 'approved'} and not (directory / f'{brief_id}.csv').is_file():
            issues.append(f'data/exports/{plain(path.name)} (source receipt missing)')
    for path in sorted(directory.glob('.pending-*')):
        issues.append(f'data/exports/{plain(path.name)} (interrupted write)')
    return issues


def file_hash(path):
    with open_ordinary(path) as handle:
        value = hashlib.sha256()
        for chunk in iter(lambda: handle.read(65536), b''):
            value.update(chunk)
        return value.hexdigest()


def read_deletion(store):
    try:
        plan = json.loads(read_text(store.path(DELETION_JOURNAL), MAX_MANIFEST_BYTES))
    except FileNotFoundError:
        return None
    except (ValueError, OSError, UnicodeError) as exc:
        raise StorageError('Pending deletion journal needs repair. Use sm doctor to locate it.') from exc
    if (not isinstance(plan, dict) or set(plan) != {'entry', 'ids', 'files', 'legacy_before', 'legacy_after'}
            or not isinstance(plan['ids'], list) or not isinstance(plan['files'], dict)
            or plan['entry'] not in plan['ids']):
        raise StorageError('Pending deletion journal needs repair. See data/deletion.json.')
    valid_id(plan['entry'])
    for entry_id in plan['ids']:
        valid_id(entry_id)
    for name, value in plan['files'].items():
        path = PurePosixPath(name)
        allowed_dir = str(path.parent) in {'raw', 'synthesis', 'data/records', 'data/corrections',
                                           'data/revisions', 'data/exports', 'logs'}
        legacy_temporary = str(path.parent) == 'data' and path.name.startswith(('.pending-index.csv-',
                                                                              '.pending-entries.csv-'))
        if (path.as_posix() != name or path.is_absolute() or '..' in path.parts
                or (path.name.startswith('.') and not path.name.startswith('.pending-'))
                or not (allowed_dir or legacy_temporary)
                or not isinstance(value, str) or not SHA256.fullmatch(value)):
            raise StorageError('Unsafe path in data/deletion.json.')
    for value in (plan['legacy_before'], plan['legacy_after']):
        if not isinstance(value, str) or (value and not SHA256.fullmatch(value)):
            raise StorageError('Invalid legacy hash in data/deletion.json.')
    return plan


def pending_deletion(store):
    plan = read_deletion(store)
    return plan['entry'] if plan else None


def deletion_plan(store, entry_id, previous=None):
    store.import_legacy()
    rows, damaged = store.reconcile(verify=False)
    if damaged:
        raise StorageError('Repair damaged metadata before deletion so dependent files can be found. Use sm doctor.')
    target = next((row for row in rows if row['id'] == entry_id), None)
    if target and target['state'] == 'capturing':
        raise StorageError('Finish capture before deletion.')
    if not target and not previous and not (store.raw(entry_id).exists() or store.output(entry_id).exists()):
        raise StorageError('Entry was not found. Use sm doctor to locate unresolved originals.')
    prior_ids = set(previous['ids']) if previous else {entry_id}
    ids = prior_ids | {row['id'] for row in rows if prior_ids.intersection(row['sources'].split(';'))}
    files = {store.path(name) for name in previous['files']} if previous else set()
    for item in ids:
        files.update([store.raw(item), store.output(item), store.record_path(item), store.path('logs/failed_' + item)])
        for directory in ('data/corrections', 'data/revisions'):
            files.update((store.root / directory).glob(item + '_*.md'))
            files.update((store.root / directory).glob('.pending-' + item + '_*.md-*'))
    for manifest_file in (store.root / 'data/exports').glob('*.csv'):
        manifest = receipt(store, manifest_file.stem)
        if ids.intersection(manifest['sources'].split(';')):
            files.update([manifest_file, store.path(f'data/exports/draft_{manifest_file.stem}.md'),
                          store.path(f'data/exports/approved_{manifest_file.stem}.md')])
    old_index = store.path('data/entries.csv')
    replacement = None
    legacy_before = ''
    if old_index.exists():
        legacy_before = file_hash(old_index)
        try:
            reader = csv.DictReader(io.StringIO(read_text(old_index)), strict=True)
            old_rows = list(reader)
            if (not reader.fieldnames or 'timestamp' not in reader.fieldnames
                    or any(None in row or any(v is None for v in row.values()) for row in old_rows)):
                raise ValueError
        except (ValueError, UnicodeError, csv.Error) as exc:
            raise StorageError('Legacy history in data/entries.csv needs repair before deletion.') from exc
        retained = [row for row in old_rows if row['timestamp'] not in ids]
        if len(retained) != len(old_rows):
            replacement = csv_text(reader.fieldnames, retained)
    files.update([store.path('logs/process.log'), store.path('logs/telemetry.csv')])
    for path in tuple(files) + (old_index, store.path('data/index.csv')):
        if not path.name.startswith('.pending-'):
            files.update(path.parent.glob(f'.pending-{path.name}-*'))
    fingerprints = {path.relative_to(store.root).as_posix(): file_hash(path)
                    for path in files if path.is_symlink() or path.exists()}
    plan = dict(entry=entry_id, ids=sorted(ids), files=fingerprints, legacy_before=legacy_before,
                legacy_after=digest(replacement) if replacement is not None else legacy_before)
    return plan, replacement


def unchanged_deletion(approved, current):
    return (current['ids'] == approved['ids'] and current['legacy_after'] == approved['legacy_after']
            and current['legacy_before'] in {approved['legacy_before'], approved['legacy_after']}
            and all(approved['files'].get(name) == value for name, value in current['files'].items()))


def deletion_order(name):
    directory = str(PurePosixPath(name).parent)
    if directory == 'raw':
        return 0, name
    if directory == 'data/records':
        return 3, name
    if directory == 'data/exports' and name.endswith('.csv'):
        return 2, name
    return 1, name


def finish_deletion(store, plan, replacement):
    if replacement is not None:
        atomic_write(store.path('data/entries.csv'), replacement)
    for name in sorted(plan['files'], key=deletion_order):
        path = store.path(name)
        path.unlink(missing_ok=True)
        sync_directory(path.parent)
    store.rebuild_index()
    journal = store.path(DELETION_JOURNAL)
    journal.unlink()
    sync_directory(journal.parent)


def delete(store, entry_id, confirmed=False):
    valid_id(entry_id)
    with store.lock(), store.lock('worker', blocking=False):
        previous = read_deletion(store)
        if previous and previous['entry'] != entry_id:
            raise StorageError(f'Finish the approved deletion with sm delete {previous["entry"]} first.')
        plan, replacement = deletion_plan(store, entry_id, previous)
        if previous and unchanged_deletion(previous, plan):
            finish_deletion(store, plan, replacement)
            print('Approved local deletion completed.')
            return
        issues = brief_issues(store)
    print('Entries and dependent pattern records: ' + ', '.join(plan['ids']))
    categories = {'raw': 'originals', 'synthesis': 'reflections', 'data/records': 'records',
                  'data/corrections': 'corrections', 'data/revisions': 'prior reflections',
                  'data/exports': 'brief files', 'logs': 'logs', 'data': 'interrupted index writes'}
    counts = Counter(str(PurePosixPath(name).parent) for name in plan['files'])
    breakdown = ', '.join(f'{counts[directory]} {label}' for directory, label in categories.items() if counts[directory])
    print(f'{len(plan["files"])} local files in scope' + (f' ({breakdown}).' if breakdown else '.'))
    if plan['legacy_before'] != plan['legacy_after']:
        print('The matching entry will also be removed from legacy history.')
    for issue in issues:
        if issue.endswith('(source receipt missing)'):
            print(f'Unlinked brief with unknown sources remains: {issue}')
    if not approve('Delete these local records? Backups and copies outside this archive remain.', confirmed):
        return
    with store.lock(), store.lock('worker', blocking=False):
        if (read_deletion(store) != previous or deletion_plan(store, entry_id, previous)[0] != plan
                or brief_issues(store) != issues):
            raise StorageError('Archive changed during preview. Preview deletion again.')
        journal = json.dumps(plan, sort_keys=True)
        if len(journal) > MAX_MANIFEST_BYTES:
            raise StorageError('Deletion scope exceeds the recovery journal limit.')
        atomic_write(store.path(DELETION_JOURNAL), journal)
        finish_deletion(store, plan, replacement)
    print('Local deletion complete. Backups and external copies remain.')
