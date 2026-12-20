"""Private flat-file storage. Originals are authoritative; indexes are rebuildable."""
import csv
import fcntl
import hashlib
import io
import os
import re
import stat
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ID_PATTERN = re.compile(r"\d{8}_\d{6}(?:_[a-f0-9]{12})?\Z")
DELETION_JOURNAL = 'data/deletion.json'
FIELDS = (
    'schema', 'id', 'kind', 'created_at', 'generated_at', 'spoons', 'state', 'updated_at',
    'error', 'attempts', 'raw_hash', 'output_hash', 'summary', 'review',
    'model', 'endpoint', 'prompt_version', 'prompt_hash', 'sources', 'source_hashes',
    'omitted', 'consent_hash',
)
STATES = {'capturing', 'saved', 'draft', 'queued', 'running', 'complete', 'failed', 'legacy'}
KINDS = {'entry', 'patterns'}


class StorageError(Exception):
    pass


class BusyError(StorageError):
    pass


class ReadLimitError(StorageError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def new_id():
    return datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_') + uuid.uuid4().hex[:12]


def valid_id(value):
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise StorageError('Invalid entry ID.')
    return value


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def plain(text):
    """Remove terminal control sequences from untrusted displayed text."""
    return ''.join(c for c in text if c in '\n\t' or not (ord(c) < 32 or 127 <= ord(c) <= 159))


def markdown_text(text):
    """Keep archive content literal when rendered as Markdown."""
    text = re.sub(r'([\\`*_{}\[\]<>~])', r'\\\1', plain(text))
    text = re.sub(r'^( {0,3})([#=+\-|])', r'\1\\\2', text, flags=re.MULTILINE)
    return re.sub(r'^( {0,3}\d{1,9})([.)])(?=\s)', r'\1\\\2', text, flags=re.MULTILINE)


def csv_text(fields, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def open_ordinary(path):
    if path.is_symlink():
        raise StorageError('Symbolic links are not supported inside the archive.')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise StorageError('Expected an ordinary archive file.')
        return os.fdopen(descriptor, 'rb')
    except BaseException:
        os.close(descriptor)
        raise


def read_text(path, limit=4_100_000):
    with open_ordinary(path) as source, io.TextIOWrapper(source, encoding='utf-8') as handle:
        value = handle.read(limit + 1)
    if len(value) > limit:
        raise ReadLimitError('File exceeds the supported read limit; original preserved.')
    return value


def atomic_write(path, text):
    if path.is_symlink():
        raise StorageError('Refusing to replace a symbolic link.')
    descriptor, temporary = tempfile.mkstemp(prefix=f'.pending-{path.name}-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='') as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class Store:
    def __init__(self, root=None):
        os.umask(0o077)
        base = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
        self.root = Path(root) if root else Path(base) / 'shadow_mirror'
        if not self.root.is_absolute():
            raise StorageError('XDG_CONFIG_HOME must be absolute.')
        # Reject redirects before creating/chmodding anything through them.
        if self.root.is_symlink():
            raise StorageError(f'Archive root must be an ordinary directory. Check {plain(str(self.root))}.')
        self.root = self.root.parent.resolve() / self.root.name
        for name in ('', 'raw', 'synthesis', 'logs', 'data', 'data/records',
                     'data/locks', 'data/prompts', 'data/corrections', 'data/revisions', 'data/exports',
                     'data/backups', 'data/restores'):
            path = self.root / name
            if path.is_symlink():
                raise StorageError(f'Archive directory must be an ordinary directory. Check {plain(str(path))}.')
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.chmod(0o700)

    def path(self, relative):
        path = self.root / relative
        if path.is_symlink():
            raise StorageError('Symbolic links are not supported inside the archive.')
        return path

    def raw(self, entry_id):
        return self.path(f'raw/entry_{valid_id(entry_id)}.txt')

    def output(self, entry_id):
        return self.path(f'synthesis/entry_{valid_id(entry_id)}.md')

    def record_path(self, entry_id):
        return self.path(f'data/records/{valid_id(entry_id)}.csv')

    @contextmanager
    def lock(self, name='archive', blocking=True):
        path = self.path(f'data/locks/{name}.lock')
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            except BlockingIOError as exc:
                raise BusyError('Another operation is active. Try again shortly.') from exc
            yield fd
        finally:
            os.close(fd)

    def worker_active(self):
        try:
            with self.lock('worker', blocking=False):
                return False
        except BusyError:
            return True

    def deletion_pending(self):
        path = self.root / DELETION_JOURNAL
        return path.is_symlink() or path.exists()

    def load(self, entry_id):
        try:
            rows = list(csv.DictReader(io.StringIO(read_text(self.record_path(entry_id), 32000))))
            if len(rows) != 1 or any(rows[0].get(k) is None for k in FIELDS):
                raise ValueError
            row = rows[0]
            if set(row) != set(FIELDS):
                raise ValueError
            if (row['schema'] != '2' or row['id'] != entry_id or row['state'] not in STATES
                    or row['kind'] not in KINDS or row['spoons'] not in {'Red', 'Yellow', 'Green', 'Unknown'}
                    or row['review'] not in {'unreviewed', 'accepted', 'rejected'}):
                raise ValueError
            if datetime.fromisoformat(row['updated_at']).tzinfo is None:
                raise ValueError
            if not 0 <= int(row['attempts']) <= 100000:
                raise ValueError
            if len(row['summary']) > 350 or plain(row['summary']) != row['summary']:
                raise ValueError
            for key in ('raw_hash', 'output_hash', 'prompt_hash', 'consent_hash'):
                if row[key] and not re.fullmatch(r'[a-f0-9]{64}', row[key]):
                    raise ValueError
            return {key: row[key] for key in FIELDS}
        except (OSError, ValueError, csv.Error, UnicodeError) as exc:
            raise StorageError(f'Record {entry_id} needs repair; original preserved.') from exc

    def save(self, row):
        row['updated_at'] = now()
        atomic_write(self.record_path(row['id']), csv_text(FIELDS, [row]))

    def new_record(self, entry_id, kind='entry', spoons='Unknown', state='saved'):
        row = dict.fromkeys(FIELDS, '')
        row.update(schema='2', id=valid_id(entry_id), kind=kind, created_at=now(),
                   spoons=spoons, state=state, attempts='0', review='unreviewed')
        return row

    def records(self):
        rows, damaged = [], []
        for path in sorted((self.root / 'data/records').glob('*.csv')):
            try:
                rows.append(self.load(path.stem))
            except StorageError:
                damaged.append(plain(path.stem).replace('\n', '?').replace('\t', '?'))
        return sorted(rows, key=lambda row: (row['created_at'], row['id'])), damaged

    def original_ids(self):
        return sorted(path.stem[6:] for path in (self.root / 'raw').glob('entry_*.txt')
                      if ID_PATTERN.fullmatch(path.stem[6:]) and not path.is_symlink() and path.is_file())

    def verified_output(self, row):
        if row['state'] != 'complete':
            raise StorageError('No validated reflection is available.')
        if row['kind'] == 'entry':
            if not row['raw_hash'] or digest(read_text(self.raw(row['id']))) != row['raw_hash']:
                raise StorageError('Original changed or is missing; reflection provenance needs repair.')
        else:
            ids, hashes = row['sources'].split(';'), row['source_hashes'].split(';')
            if len(ids) != len(hashes) or not row['sources']:
                raise StorageError('Pattern source provenance is incomplete.')
            for source_id, expected in zip(ids, hashes):
                if digest(read_text(self.raw(source_id))) != expected:
                    raise StorageError('A pattern source changed or is missing.')
        text = read_text(self.output(row['id']), 20000)
        if not text.strip() or digest(text) != row['output_hash']:
            raise StorageError('Reflection changed or is incomplete; original preserved.')
        return text

    def import_legacy(self):
        """Metadata only: no original rewriting and no automatic model requests."""
        present = {path.stem for path in (self.root / 'data/records').glob('*.csv')}
        ids = {p.stem[6:] for directory, suffix in [('raw', '.txt'), ('synthesis', '.md')]
               for p in (self.root / directory).glob('entry_*' + suffix)
               if ID_PATTERN.fullmatch(p.stem[6:]) and p.stem[6:] not in present}
        legacy = sorted(entry_id for entry_id in ids if len(entry_id) == 15)
        unresolved = sorted(ids - set(legacy))
        if not legacy:
            return unresolved
        energy = {}
        try:
            for row in csv.DictReader(io.StringIO(read_text(self.path('data/entries.csv')))):
                if row.get('spoons') in {'Red', 'Yellow', 'Green'}:
                    energy[row.get('timestamp', '')] = row['spoons']
        except FileNotFoundError:
            pass
        except (OSError, UnicodeError, csv.Error, StorageError):
            unresolved.append('data/entries.csv')
        for entry_id in legacy:
            row = self.new_record(entry_id, spoons=energy.get(entry_id, 'Unknown'))
            row['created_at'] = (f'{entry_id[:4]}-{entry_id[4:6]}-{entry_id[6:8]}T'
                                 f'{entry_id[9:11]}:{entry_id[11:13]}:{entry_id[13:15]}'
                                 ' (legacy local time; timezone unknown)')
            try:
                raw = self.raw(entry_id)
                if raw.exists():
                    row['raw_hash'] = digest(read_text(raw))
                if self.output(entry_id).exists():
                    row['state'] = 'legacy'
                elif self.path(f'logs/failed_{entry_id}').exists():
                    row.update(state='failed', error='legacy_failure')
            except (OSError, StorageError, UnicodeError):
                unresolved.append(entry_id)
                continue
            self.save(row)
        return unresolved

    def reconcile_jobs(self, rows, worker_active, *, as_of=None):
        if worker_active:
            return
        timestamp = as_of if as_of is not None else datetime.now(timezone.utc)
        for row in rows:
            if row['state'] not in {'running', 'queued'}:
                continue
            age = (timestamp - datetime.fromisoformat(row['updated_at'])).total_seconds()
            if row['state'] == 'running' or age > 15:
                row.update(state='failed', error='worker_interrupted')
                self.save(row)

    def reconcile(self, verify=True):
        """Call under archive lock. Never overwrite corrupt records or restart drafts."""
        rows, damaged = self.records()
        if any(row['state'] in {'queued', 'running'} for row in rows):
            self.reconcile_jobs(rows, self.worker_active())
        for row in rows:
            if row['state'] == 'capturing':
                try:
                    with self.lock('capture-' + row['id'], blocking=False):
                        row.update(state='draft', error='capture_interrupted')
                        try:
                            row['raw_hash'] = digest(read_text(self.raw(row['id'])))
                        except (OSError, StorageError, UnicodeError):
                            row.update(raw_hash='', error='capture_read_failed')
                        self.save(row)
                except BusyError:
                    pass
            if verify and row['state'] == 'complete':
                try:
                    self.verified_output(row)
                except (StorageError, OSError, UnicodeError):
                    row.update(state='failed', error='output_integrity')
                    self.save(row)
        return rows, damaged

    def rebuild_index(self):
        rows, damaged = self.records()
        atomic_write(self.path('data/index.csv'), csv_text(
            ('id', 'created_at', 'spoons', 'state', 'review', 'summary'), rows))
        return damaged

    def permissions(self, repair=False):
        issues = []
        for directory, dirs, files in os.walk(self.root, followlinks=False):
            for name in dirs + files:
                path = Path(directory) / name
                label = plain(str(path.relative_to(self.root))).replace('\n', '?').replace('\t', '?')
                mode = path.lstat().st_mode
                if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                    issues.append(f'{label} (symbolic link or special file)')
                    continue
                expected = 0o700 if stat.S_ISDIR(mode) else 0o600
                if stat.S_IMODE(mode) != expected:
                    issues.append(label)
                    if repair:
                        path.chmod(expected)
        return issues
