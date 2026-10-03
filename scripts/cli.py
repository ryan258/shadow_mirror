#!/usr/bin/env python3
"""Low-bandwidth foreground commands; network requests exist only in process.py."""
import argparse
import os
import sys
from collections import Counter

import model
import process
from storage import StorageError, Store, atomic_write, digest, new_id, plain, read_text

RECOVERY = {
    'capture_only': 'Saved locally. AI is off; see --help to configure it.',
    'missing_key': 'Saved locally. Add OPENROUTER_API_KEY to .env, then use sm go.',
    'destination_changed': 'AI destination changed. Review --configure before retrying.',
    'consent_required': 'Review docs/PRIVACY.md, then configure with --consent.',
    'model_required': 'Choose a model with --model during configuration.',
    'environment_conflict': 'The environment or .env overrides this destination. Make them agree first.',
    'input_too_large': 'Original preserved. This entry exceeds the AI input limit; use a shorter separate entry.',
}


def energy(explicit=None):
    if explicit:
        return explicit
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return 'Yellow'
    print('Energy: [1] Green [2] Yellow [3] Red (Enter = Yellow)')
    while True:
        choice = input('> ').strip()
        choices = {'': 'Yellow', '1': 'Green', '2': 'Yellow', '3': 'Red',
                   'g': 'Green', 'green': 'Green', 'y': 'Yellow', 'yellow': 'Yellow', 'r': 'Red', 'red': 'Red'}
        if choice.lower() in choices:
            return choices[choice.lower()]
        print('Choose 1, 2, 3, or Enter.')


def capture(store, spoons, stream=None):
    stream = stream or sys.stdin
    entry_id = new_id()
    row = store.new_record(entry_id, spoons=spoons, state='capturing')
    interrupted = False
    error = ''
    with store.lock('capture-' + entry_id):
        with store.lock():
            # Exclusive creation protects originals even in the unlikely event of ID collision.
            fd = os.open(store.raw(entry_id), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            try:
                store.save(row)
            except Exception:
                os.close(fd)
                raise
        if stream.isatty():
            print('Speak or type. Ctrl+D saves; Ctrl+C keeps a local draft without sending it.')
        try:
            with os.fdopen(fd, 'wb') as handle:
                total = 0
                try:
                    while True:
                        # Use the same text stream as the energy prompt: never bypass buffered dictation.
                        chunk = stream.readline(65536)
                        if not chunk:
                            break
                        encoded = chunk.encode('utf-8')
                        handle.write(encoded)
                        handle.flush()
                        total += len(encoded)
                        if total > 4_000_000:
                            error = 'capture_limit'
                            break
                finally:
                    handle.flush()
                    os.fsync(handle.fileno())
        except KeyboardInterrupt:
            interrupted = True
        except (OSError, UnicodeError):
            error = 'capture_write_failed'
        with store.lock():
            # A read/encoding failure preserves the file as a draft, never dispatches it.
            try:
                raw = read_text(store.raw(entry_id), 4_100_000)
                row['raw_hash'] = digest(raw)
            except (OSError, UnicodeError, StorageError):
                raw = None
                error = 'capture_read_failed'
            if raw is not None and not raw.strip() and not error:
                store.raw(entry_id).unlink()
                store.record_path(entry_id).unlink()
                print('No thought recorded.')
                return None
            row.update(state='draft' if interrupted or error else 'saved', error=error)
            store.save(row)
            if interrupted or error:
                print(f'Local draft: {entry_id}. Nothing sent. ' + (
                    'Only the captured portion was saved; check --raw before --process.' if error
                    else 'Use --process with this ID when ready.'))
            else:
                print(f'Saved locally: {entry_id}')
                try:
                    if process.queue(store, entry_id):
                        print('Reflection queued.')
                except model.ModelError as exc:
                    if exc.code != 'capture_only':
                        print(RECOVERY.get(exc.code, 'AI unavailable. Original saved; check --doctor.'))
    return entry_id


def sync(store):
    with store.lock():
        store.import_legacy()
        return store.reconcile()


def display(store, entry_id, spoons):
    row = store.load(entry_id)
    if spoons == 'Red':
        print('Saved entries are available. Use --raw ID for intentional access to an original.')
        return
    print(f'{entry_id} | {row["state"]} | {row["review"]}')
    if row['review'] == 'rejected':
        print('You marked this reflection as not fitting. Original remains available with --raw.')
        return
    if row['state'] == 'legacy':
        if spoons == 'Yellow':
            print('Legacy reflection has no validated short summary. Original remains available with --raw.')
        else:
            print('Legacy AI output: provenance and format were not validated.')
            print(plain(read_text(store.output(entry_id), 20000)))
        return
    if row['state'] != 'complete':
        print('No reflection ready. ' + (RECOVERY.get(row['error'], row['error'].replace('_', ' ')) if row['error'] else 'Original saved.'))
        return
    text = store.verified_output(row)
    if spoons == 'Yellow':
        print(plain(row['summary'][:350]))
    else:
        print(plain(text))


def review(store, selection, spoons, query=''):
    rows, damaged = sync(store)
    if spoons == 'Red':
        print('Review deferred. Use --raw ID for intentional access to your original.')
        return
    if damaged:
        print(f'{len(damaged)} metadata records need repair; see --doctor.')
    if query:
        matches = []
        for row in rows:
            texts = [row['summary']]
            if store.raw(row['id']).exists():
                texts.append(read_text(store.raw(row['id'])))
            if row['state'] == 'complete' and row['review'] != 'rejected':
                texts.append(store.verified_output(row))
            if query.casefold() in '\n'.join(texts).casefold():
                matches.append(row)
        rows = matches
    if selection and selection != 'latest':
        display(store, selection, spoons)
        return
    if not rows:
        print('No matching entries yet.')
        return
    if spoons == 'Yellow' and not query:
        display(store, rows[-1]['id'], spoons)
        return
    # No fzf/editor dependence, no hidden full-content previews.
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        if query:
            for row in rows[-20:]:
                print(f'{row["id"]} | {row["state"]}')
        else:
            display(store, rows[-1]['id'], spoons)
        return
    candidates = list(reversed(rows[-20:]))
    for number, row in enumerate(candidates, 1):
        print(f'{number}. {row["created_at"][:19]} | {row["state"]}')
    print(f'Showing {len(candidates)} of {len(rows)} matches. Enter opens newest; q stops.')
    choice = input('> ').strip()
    if choice.lower() == 'q':
        return
    if not choice:
        choice = '1'
    if not choice.isdigit() or not 1 <= int(choice) <= len(candidates):
        raise StorageError('Selection unchanged. Choose a listed number next time.')
    display(store, candidates[int(choice) - 1]['id'], spoons)


def queue_patterns(store, spoons):
    if spoons != 'Green':
        print('Patterns can wait. Use --energy Green when you want them.')
        return
    with store.lock():
        store.import_legacy()
        rows, damaged = store.reconcile()
        if damaged:
            raise StorageError('Repair damaged metadata before generating patterns.')
        if any(row['kind'] == 'patterns' and row['state'] in {'queued', 'running'} for row in rows):
            print('A pattern review is already queued or running.')
            return
        sources, hashes, total = [], [], 0
        originals = [row for row in rows if row['kind'] == 'entry']
        for row in reversed(originals):
            if row['state'] in {'capturing', 'draft'} or row['review'] == 'rejected' or not store.raw(row['id']).exists():
                continue
            raw = read_text(store.raw(row['id']))
            if not raw.strip() or len(sources) >= 20 or total + len(raw) > model.MAX_INPUT:
                continue
            if digest(raw) != row['raw_hash']:
                raise StorageError('An original changed; resolve its metadata before pattern generation.')
            sources.append(row['id'])
            hashes.append(digest(raw))
            total += len(raw)
        if len(sources) < 2:
            print('At least two eligible original entries are needed. Large entries and drafts stay local.')
            return
        cfg = model.connection(store)
        row = store.new_record(new_id(), kind='patterns', spoons='Green')
        row.update(sources=';'.join(sources), source_hashes=';'.join(hashes),
                   omitted=str(len(originals) - len(sources)), consent_hash=cfg['consent_hash'])
        store.save(row)
        process.queue(store, row['id'])
        print(f'Patterns queued: {row["id"]}. {len(sources)} originals selected; {row["omitted"]} omitted.')


def retry(store, entry_id=None):
    with store.lock():
        store.import_legacy()
        rows, damaged = store.reconcile()
        if damaged:
            print(f'{len(damaged)} damaged metadata records skipped; see --doctor.')
        candidates = [store.load(entry_id)] if entry_id else [r for r in rows if r['state'] == 'failed']
        queued_ids = []
        if len(candidates) > 20:
            print('Retrying the first 20 failures; use sm retry again for the rest.')
        for row in candidates[:20]:
            if row['state'] == 'capturing':
                raise StorageError('Capture is still active.')
            if process.queue(store, row['id'], start_worker=False):
                queued_ids.append(row['id'])
        if queued_ids:
            try:
                process.launch(store)
            except model.ModelError as exc:
                for queued_id in queued_ids:
                    failed = store.load(queued_id)
                    failed.update(state='failed', error=exc.code)
                    store.save(failed)
                raise
        print(f'{len(queued_ids)} entries queued. Originals and capture energy preserved.')


def feedback(store, entry_id, decision):
    if decision not in {'accepted', 'rejected'}:
        raise StorageError('Feedback must be accepted or rejected.')
    with store.lock():
        row = store.load(entry_id)
        if decision == 'accepted':
            store.verified_output(row)
        row['review'] = decision
        store.save(row)
        store.rebuild_index()
    print('Feedback saved. Rejected entries are excluded from future pattern selection.')


def correction(store, entry_id):
    print('Write your correction; Ctrl+D saves. No model request.', file=sys.stderr)
    note = sys.stdin.read(12001)
    if not note.strip() or len(note) > 12000:
        raise StorageError('Correction must contain 1–12000 characters.')
    with store.lock():
        row = store.load(entry_id)
        atomic_write(store.path(f'data/corrections/{entry_id}_{new_id()}.md'), note)
        row['review'] = 'rejected'
        store.save(row)
    print('Correction saved separately. Original preserved; old interpretation marked as not fitting.')


def doctor(store, repair=False):
    rows, damaged = sync(store)
    issues = store.permissions(repair)
    print(f'{len(rows)} records; {len(damaged)} damaged metadata records.')
    if damaged:
        print('Damaged IDs: ' + ', '.join(damaged))
    print(f'{len(issues)} permission issues' + (' repaired where safe.' if repair else '; use --repair-permissions to repair.'))
    try:
        cfg = model.settings(store)
        print('Mode: ' + cfg['mode'])
        if cfg['mode'] != 'capture':
            cfg = model.connection(store)
            print('Destination: ' + plain(cfg['endpoint']) + ' | Model: ' + plain(cfg['model']))
        if store.path('prompt.md').exists():
            print('Legacy prompt.md preserved but inactive. The versioned neutral prompt is used.')
    except model.ModelError as exc:
        print(RECOVERY.get(exc.code, 'Configuration needs attention: ' + exc.code))
    for row in rows:
        if row['state'] in {'failed', 'draft'}:
            print(f'{row["id"]}: {row["state"]} / {row["error"] or "local_only"}')
    print('No network check performed. Runtime, usability, and clinical validation are separate.')


def parser():
    result = argparse.ArgumentParser(description='Personal reflection, with AI off until configured. Daily shortcuts: sm e (entry), sm r (review), sm s (status), sm b (brief), sm x (export), sm c (correction), sm no (does not fit).')
    actions = result.add_mutually_exclusive_group()
    actions.add_argument('--entry', '-e', action='store_true', help='capture; piped text defaults to Yellow')
    actions.add_argument('--review', '-r', nargs='?', const='latest', metavar='ID', help='read-only review')
    actions.add_argument('--search', metavar='TEXT', help='search originals and eligible reflections')
    actions.add_argument('--raw', nargs='?', const='latest', metavar='ID', help='intentional access to an original at any energy')
    actions.add_argument('--status', '-s', action='store_true')
    actions.add_argument('--patterns', '-p', action='store_true', help='queue bounded pattern review on Green')
    actions.add_argument('--retry', action='store_true', help='retry failures; not saved-only entries or drafts')
    actions.add_argument('--process', nargs='?', const='latest', metavar='ID', help='explicitly process a saved entry or draft')
    actions.add_argument('--feedback', nargs=2, metavar=('ID', 'accepted|rejected'))
    actions.add_argument('--correct', nargs='?', const='latest', metavar='ID', help='save correction from stdin separately')
    actions.add_argument('--brief', nargs='*', metavar='ID', help='prepare a local draft from selected entries')
    actions.add_argument('--export', nargs='?', const='latest', metavar='BRIEF_ID', help='preview and approve the exact local draft')
    actions.add_argument('--backup', action='store_true', help='private local snapshot without credentials')
    actions.add_argument('--restore', metavar='BACKUP_ID', help='extract verified snapshot to a separate recovery folder')
    actions.add_argument('--delete', metavar='ID', help='preview deletion and derived-artifact scope')
    actions.add_argument('--doctor', action='store_true', help='local checks; never calls a model')
    actions.add_argument('--repair-permissions', action='store_true')
    actions.add_argument('--rebuild-index', action='store_true')
    actions.add_argument('--configure', choices=['capture', 'local', 'remote'])
    result.add_argument('--energy', type=str.capitalize, choices=['Red', 'Yellow', 'Green'])
    result.add_argument('--endpoint', default='', help='setup only: OpenAI-compatible base URL')
    result.add_argument('--model', default='', help='setup only: model identifier')
    result.add_argument('--consent', action='store_true', help='setup: acknowledge the documented data flow')
    result.add_argument('--confirm', action='store_true', help='explicit approval for displayed export/deletion scope')
    result.add_argument('--include-reflections', action='store_true', help='brief: include only explicitly accepted reflections')
    return result


def latest(store):
    rows, damaged = sync(store)
    originals = [row for row in rows if row['kind'] == 'entry' and row['state'] != 'capturing']
    if not originals:
        raise StorageError('No saved entries yet.')
    return originals[-1]['id']


def shortcuts(argv):
    aliases = {'e': ['--entry'], 'r': ['--review'], 's': ['--status'],
               'p': ['--patterns'], 'b': ['--brief'], 'x': ['--export'],
               'c': ['--correct'], 'raw': ['--raw'], 'retry': ['--retry'],
               'go': ['--process'], 'find': ['--search'], 'doctor': ['--doctor'],
               'backup': ['--backup'], 'restore': ['--restore'], 'delete': ['--delete'],
               'setup': ['--configure'], 'help': ['--help'],
               'yes': ['--feedback', 'latest', 'accepted'],
               'no': ['--feedback', 'latest', 'rejected']}
    if argv and argv[0] in aliases:
        tail = argv[1:]
        if argv[0] in {'e', 'r', 'p'} and tail and tail[0].lower() in {'red', 'yellow', 'green'}:
            tail = ['--energy', tail[0].capitalize()] + tail[1:]
        return aliases[argv[0]] + tail
    return argv


def main(argv=None):
    args = parser().parse_args(shortcuts(list(sys.argv[1:] if argv is None else argv)))
    if not any([args.entry, args.review, args.search, args.raw, args.status, args.patterns,
                args.retry, args.process, args.feedback, args.correct, args.brief is not None, args.export,
                args.backup, args.restore, args.delete, args.doctor, args.repair_permissions,
                args.rebuild_index, args.configure]):
        print('sm e — save a thought\nsm r — review\nsm s — status\nsm b — prepare a brief\nsm x — preview/export\nsm help — all commands')
        return 0
    store = Store()
    for name in ('raw', 'process', 'correct'):
        if getattr(args, name) == 'latest':
            setattr(args, name, latest(store))
    if args.feedback and args.feedback[0] == 'latest':
        args.feedback[0] = latest(store)
    if args.brief == []:
        args.brief = [latest(store)]
    if args.export == 'latest':
        drafts = sorted((store.root / 'data/exports').glob('draft_*.md'), key=lambda p: p.stat().st_mtime_ns)
        if not drafts:
            raise StorageError('No brief yet. Use sm b first.')
        args.export = drafts[-1].stem[6:]
    if args.entry:
        capture(store, energy(args.energy))
    elif args.review or args.search:
        spoons = args.energy if args.energy else ('Yellow' if args.search else energy(args.energy))
        review(store, args.review, spoons, args.search or '')
    elif args.raw:
        print(plain(read_text(store.raw(args.raw))))
    elif args.status:
        rows, damaged = sync(store)
        counts = Counter(row['state'] for row in rows)
        print(', '.join(f'{counts[s]} {s}' for s in ['saved', 'draft', 'capturing', 'queued', 'running', 'complete', 'failed', 'legacy']) + f'; {len(damaged)} metadata issues.')
    elif args.patterns:
        queue_patterns(store, energy(args.energy))
    elif args.retry or args.process:
        retry(store, args.process)
    elif args.feedback:
        feedback(store, *args.feedback)
    elif args.correct:
        correction(store, args.correct)
    elif args.doctor or args.repair_permissions:
        doctor(store, args.repair_permissions)
    elif args.rebuild_index:
        with store.lock():
            store.import_legacy()
            damaged = store.rebuild_index()
        print(f'Index rebuilt; {len(damaged)} damaged records omitted. Originals unchanged.')
    elif args.configure:
        with store.lock():
            cfg = model.configure(store, args.configure, args.endpoint, args.model, args.consent)
        print('Mode saved: ' + cfg['mode'] + (f'. Destination: {cfg["endpoint"]}; model: {cfg["model"]}' if cfg['mode'] != 'capture' else '. Future model requests are disabled.'))
        print('Saved entries are not sent automatically. An already transmitted request cannot be recalled.')
    else:
        import lifecycle
        if args.brief:
            lifecycle.brief(store, args.brief, args.include_reflections)
        elif args.export:
            lifecycle.export(store, args.export, args.confirm)
        elif args.backup:
            lifecycle.backup(store)
        elif args.restore:
            lifecycle.restore(store, args.restore)
        elif args.delete:
            lifecycle.delete(store, args.delete, args.confirm)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except model.ModelError as exc:
        print(RECOVERY.get(exc.code, 'AI unavailable: ' + exc.code.replace('_', ' ') + '. Original preserved.'), file=sys.stderr)
        sys.exit(1)
    except (StorageError, OSError, UnicodeError) as exc:
        print(str(exc) if isinstance(exc, StorageError) else 'Local file operation failed. Check --doctor; no provider details were logged.', file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print('\nStopped. Use sm s to check any saved or queued work.', file=sys.stderr)
        sys.exit(130)
