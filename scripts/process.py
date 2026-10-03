#!/usr/bin/env python3
"""Single detached queue drainer. No journal content or provider errors are logged."""
import fcntl
import signal
import subprocess
import sys
from pathlib import Path

import model
from storage import BusyError, StorageError, Store, atomic_write, digest, new_id, now, read_text


def launch(store):
    """Caller holds archive lock; the child never inherits input or terminal handles."""
    try:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve())],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    except OSError as exc:
        raise model.ModelError('worker_launch_failed') from exc


def queue(store, entry_id, start_worker=True):
    """Called with archive lock held. Repeated requests are idempotent."""
    row = store.load(entry_id)
    if row['state'] in {'queued', 'running', 'complete'}:
        return False
    cfg = model.connection(store)
    if row['kind'] == 'entry' and not store.raw(entry_id).exists():
        raise StorageError('Original is missing; this entry cannot be processed.')
    row.update(state='queued', error='', consent_hash=cfg['consent_hash'])
    store.save(row)
    try:
        if start_worker:
            launch(store)
    except model.ModelError as exc:
        row.update(state='failed', error=exc.code)
        store.save(row)
        raise
    return True


def perform(store, row):
    cfg = model.connection(store)
    if cfg['consent_hash'] != row['consent_hash']:
        raise model.ModelError('destination_changed')
    if row['kind'] == 'patterns':
        ids = row['sources'].split(';') if row['sources'] else []
        hashes = row['source_hashes'].split(';') if row['source_hashes'] else []
        if not ids or len(ids) != len(hashes) or len(ids) > 20:
            raise model.ModelError('invalid_sources')
        sources = {}
        for entry_id, expected in zip(ids, hashes):
            source_row = store.load(entry_id)
            if source_row['review'] == 'rejected' or source_row['state'] == 'draft':
                raise model.ModelError('source_changed')
            raw = read_text(store.raw(entry_id))
            if digest(raw) != expected:
                raise model.ModelError('source_changed')
            sources[entry_id] = raw
        instructions = model.PATTERN_PROMPT
        if sum(len(text) for text in sources.values()) > model.MAX_INPUT:
            raise model.ModelError('input_too_large')
        result = model.request(cfg, instructions, {'original_entries': sources})
        text, summary = model.patterns(result, sources)
        text += f'\nArchive entries outside this bounded selection: {row["omitted"]}.\n'
        prompt_hash = digest(instructions)
        atomic_write(store.path(f'data/prompts/{prompt_hash}.md'), instructions)
    else:
        raw = read_text(store.raw(row['id']))
        if not raw.strip():
            raise model.ModelError('empty_input')
        if len(raw) > model.MAX_INPUT:
            raise model.ModelError('input_too_large')
        if digest(raw) != row['raw_hash']:
            raise model.ModelError('source_changed')
        instructions, prompt_hash = model.prompt(store)
        result = model.request(cfg, instructions, {'entry_id': row['id'],
                               'energy': row['spoons'], 'original_entry': raw})
        text, summary = model.reflection(result, raw)
    row.update(model=cfg['model'], endpoint=cfg['endpoint'], prompt_version=model.PROMPT_VERSION,
               prompt_hash=prompt_hash, summary=summary, generated_at=now())
    text += (f'\n---\nEntry: {row["id"]}\nGenerated: {row["generated_at"]}\nModel: {row["model"]}\n'
             f'Endpoint: {row["endpoint"]}\nPrompt: {row["prompt_version"]} / {prompt_hash}\n'
             '\nAI interpretation; not a clinical assessment. No person is monitoring this archive.\n')
    return text


def deadline(signum, frame):
    raise model.ModelError('time_limit')


def run(store):
    try:
        with store.lock('worker', blocking=False) as worker_fd:
            while True:
                with store.lock():
                    rows, _ = store.records()
                    # The previous lock owner has exited: recover abandoned running jobs.
                    for stale in rows:
                        if stale['state'] == 'running':
                            stale.update(state='failed', error='worker_interrupted')
                            store.save(stale)
                    queued = [row for row in rows if row['state'] == 'queued']
                    if not queued:
                        # Release inside archive lock to close the enqueue/exit race.
                        fcntl.flock(worker_fd, fcntl.LOCK_UN)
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
                        current = store.load(row['id'])
                        cfg = model.connection(store)
                        if cfg['consent_hash'] != row['consent_hash'] or current['review'] == 'rejected':
                            raise model.ModelError('source_changed')
                        if row['kind'] == 'patterns':
                            for source_id, expected in zip(row['sources'].split(';'), row['source_hashes'].split(';')):
                                if (store.load(source_id)['review'] == 'rejected'
                                        or digest(read_text(store.raw(source_id))) != expected):
                                    raise model.ModelError('source_changed')
                        elif digest(read_text(store.raw(row['id']))) != row['raw_hash']:
                            raise model.ModelError('source_changed')
                        output = store.output(row['id'])
                        if output.exists():
                            atomic_write(store.path(f'data/revisions/{row["id"]}_{new_id()}.md'), read_text(output))
                        atomic_write(output, text)
                        row.update(state='complete', output_hash=digest(text), review=current['review'])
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
        run(Store())
    except Exception:
        # A killed/broken worker is reconciled by status/retry. Do not leak journal data.
        sys.exit(1)
