#!/usr/bin/env python3
"""Single detached queue drainer. No journal content or provider errors are logged."""
import fcntl
import os
import signal
import subprocess
import sys
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path

import model
from storage import BusyError, ReadLimitError, StorageError, Store, atomic_write, digest, markdown_text, new_id, now, read_text

RETRYABLE_ERRORS = {'worker_launch_failed', 'worker_interrupted', 'network_unavailable',
                    'provider_busy', 'time_limit', 'deletion_pending'}


def launch(store, *, queue_started_at=None):
    """Reserve the worker lock until the detached child inherits it. Archive lock is held."""
    try:
        with store.lock('worker', blocking=False) as worker_fd:
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(worker_fd), queue_started_at or now()],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True, pass_fds=(worker_fd,))
    except BusyError:
        # The current drainer will see this work or has released its lock under archive.
        return
    except OSError as exc:
        raise model.ModelError('worker_launch_failed') from exc


def queue(store, entry_id, start_worker=True):
    """Called with archive lock held. Repeated requests are idempotent."""
    row = store.load(entry_id)
    if row['review'] == 'rejected':
        raise model.ModelError('review_rejected')
    if row['state'] in {'queued', 'running', 'complete'}:
        return False
    if row['state'] == 'capturing':
        raise StorageError('Capture is still active.')
    if store.deletion_pending():
        raise model.ModelError('deletion_pending')
    cfg = model.connection(store)
    if row['kind'] == 'entry' and not store.raw(entry_id).exists():
        raise StorageError('Original is missing; this entry cannot be processed.')
    queue_started_at = now()
    row.update(state='queued', error='', consent_hash=cfg['consent_hash'])
    store.save(row)
    try:
        if start_worker:
            launch(store, queue_started_at=queue_started_at)
    except model.ModelError as exc:
        row.update(state='failed', error=exc.code)
        store.save(row)
        raise
    return True


def retryable(row):
    return row['state'] == 'failed' and row['review'] != 'rejected' and row['error'] in RETRYABLE_ERRORS


def authorize_job(store, row):
    """Caller holds the archive lock. Authorization is the dispatch boundary."""
    if store.deletion_pending():
        raise model.ModelError('deletion_pending')
    current = store.load(row['id'])
    if current['review'] == 'rejected':
        raise model.ModelError('review_rejected')
    if current['state'] != 'running' or any(current[key] != row[key] for key in (
            'consent_hash', 'kind', 'spoons', 'raw_hash', 'sources', 'source_hashes', 'omitted')):
        raise model.ModelError('source_changed')
    cfg = model.connection(store)
    if cfg['consent_hash'] != row['consent_hash']:
        raise model.ModelError('destination_changed')
    return cfg


def read_input(path, limit):
    try:
        return read_text(path, limit)
    except ReadLimitError as exc:
        raise model.ModelError('input_too_large') from exc


def job_sources(store, row):
    if row['kind'] == 'patterns':
        ids = row['sources'].split(';') if row['sources'] else []
        hashes = row['source_hashes'].split(';') if row['source_hashes'] else []
        if not 2 <= len(ids) <= 20 or len(ids) != len(hashes) or len(set(ids)) != len(ids):
            raise model.ModelError('invalid_sources')
        sources = {}
        total = 0
        for entry_id, expected in zip(ids, hashes):
            source_row = store.load(entry_id)
            if (source_row['review'] == 'rejected' or source_row['state'] in {'capturing', 'draft'}
                    or source_row['kind'] != 'entry' or source_row['raw_hash'] != expected):
                raise model.ModelError('source_changed')
            raw = read_input(store.raw(entry_id), model.MAX_INPUT - total)
            if not raw.strip() or digest(raw) != expected:
                raise model.ModelError('source_changed')
            total += len(raw)
            sources[entry_id] = raw
        return sources
    raw = read_input(store.raw(row['id']), model.MAX_INPUT)
    if not raw.strip():
        raise model.ModelError('empty_input')
    if digest(raw) != row['raw_hash']:
        raise model.ModelError('source_changed')
    return {row['id']: raw}


def perform(store, row):
    # Prepare a bounded payload and recheck it under the archive lock before every
    # attempt. The lock is released before network I/O.
    sources = job_sources(store, row)

    def authorize():
        with store.lock():
            cfg = authorize_job(store, row)
            job_sources(store, row)
            return cfg

    cfg = authorize()
    request_cfg = dict(cfg, authorize=authorize)
    if row['kind'] == 'patterns':
        instructions = model.PATTERN_PROMPT
        prompt_hash = model.snapshot_prompt(store, instructions)
        result = model.request(request_cfg, instructions, {'original_entries': sources})
        text, summary = model.patterns(result, sources)
        text += f'\nArchive entries outside this bounded selection: {markdown_text(row["omitted"])}.\n'
    else:
        instructions, prompt_hash = model.prompt(store)
        raw = sources[row['id']]
        result = model.request(request_cfg, instructions, {'entry_id': row['id'],
                               'energy': row['spoons'], 'original_entry': raw})
        text, summary = model.reflection(result, raw)
    row.update(model=cfg['model'], endpoint=cfg['endpoint'], prompt_version=model.PROMPT_VERSION,
               prompt_hash=prompt_hash, summary=summary, generated_at=now())
    text += (f'\n---\nEntry: {row["id"]}\nGenerated: {row["generated_at"]}\nModel: {markdown_text(row["model"])}\n'
             f'Endpoint: {markdown_text(row["endpoint"])}\nPrompt: {row["prompt_version"]} / {prompt_hash}\n'
             f'{model.RENDERING_RECEIPT}\n'
             '\nAI interpretation; not a clinical assessment. No person is monitoring this archive.\n')
    return text


def deadline(signum, frame):
    raise model.ModelError('time_limit')


def run(store, worker_fd=None, launched_at=None):
    try:
        with ExitStack() as worker:
            if worker_fd is not None:
                worker.callback(os.close, worker_fd)
            with store.lock():
                if worker_fd is None:
                    worker.enter_context(store.lock('worker', blocking=False))
                else:
                    # Direct invocations must not bypass the single-worker lock.
                    lock_file = store.path('data/locks/worker.lock')
                    if not os.path.samestat(os.fstat(worker_fd), lock_file.stat()):
                        raise StorageError('Invalid worker lock descriptor.')
                    fcntl.flock(worker_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                rows, _ = store.records()
                store.reconcile_jobs(rows, worker_active=False, as_of=launched_at)
            while True:
                with store.lock():
                    rows, _ = store.records()
                    queued = [row for row in rows if row['state'] == 'queued']
                    if not queued:
                        # Release inside archive lock to close the enqueue/exit race.
                        worker.close()
                        return
                    row = queued[0]
                    row.update(state='running', attempts=str(int(row['attempts']) + 1), error='')
                    store.save(row)
                try:
                    signal.signal(signal.SIGALRM, deadline)
                    signal.setitimer(signal.ITIMER_REAL, 95)
                    text = perform(store, row)
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    with store.lock():
                        # Feedback/config may have changed while the request was in flight.
                        authorize_job(store, row)
                        job_sources(store, row)
                        output = store.output(row['id'])
                        if output.exists():
                            atomic_write(store.path(f'data/revisions/{row["id"]}_{new_id()}.md'), read_text(output))
                        atomic_write(output, text)
                        row.update(state='complete', output_hash=digest(text), review='unreviewed')
                        store.save(row)
                        try:
                            store.rebuild_index()
                        except OSError:
                            pass  # Index is derived; completion is still durable.
                except Exception as exc:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    code = exc.code if isinstance(exc, model.ModelError) else 'storage_or_worker_error'
                    with store.lock():
                        # A committed completion must not be relabeled because index rebuilding failed.
                        current = store.load(row['id'])
                        if current['state'] != 'complete':
                            current.update(state='failed', error=code)
                            store.save(current)
    except BusyError:
        return


if __name__ == '__main__':
    try:
        if len(sys.argv) == 3:
            run(Store(), worker_fd=int(sys.argv[1]), launched_at=datetime.fromisoformat(sys.argv[2]))
        elif len(sys.argv) == 1:
            run(Store())
        else:
            sys.exit(1)
    except Exception:
        # A killed/broken worker is reconciled by status/retry. Do not leak journal data.
        sys.exit(1)
