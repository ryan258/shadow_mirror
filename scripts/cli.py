#!/usr/bin/env python3
"""Low-bandwidth foreground commands; network requests exist only in process.py."""
import argparse
import json
import os
import sys
from collections import Counter

import model
import process
from storage import (ID_PATTERN, StorageError, Store, atomic_write, digest, new_id, now, plain,
                     read_text, sync_directory, valid_id)

RECOVERY = {
    'capture_only': 'Saved locally. AI is off; see --help to configure it.',
    'missing_key': 'Saved locally. Add OPENROUTER_API_KEY to .env, then use sm go.',
    'destination_changed': 'AI destination changed. Review --configure before retrying.',
    'consent_required': 'Review docs/PRIVACY.md, then configure with --consent.',
    'model_required': 'Choose a model with --model during configuration.',
    'environment_conflict': 'The environment or .env overrides this destination. Make them agree first.',
    'input_too_large': 'Original preserved. This entry exceeds the AI input limit; use a shorter separate entry.',
    'worker_interrupted': 'Use sm retry when ready.',
    'provider_busy': 'The AI destination is busy. Use sm retry when ready.',
    'review_rejected': 'This entry is excluded from processing because you marked it as not fitting.',
    'deletion_pending': 'AI processing is paused for an approved deletion. Use sm doctor to resume it.',
    'output_integrity': 'Use sm doctor, then sm go with this ID to request a replacement.',
}

ENERGY_CHOICES = {'1': 'Green', '2': 'Yellow', '3': 'Red', 'g': 'Green', 'green': 'Green',
                  'y': 'Yellow', 'yellow': 'Yellow', 'r': 'Red', 'red': 'Red'}
REVIEW_TARGET = 'data/last-review.json'


def energy_value(value):
    try:
        return ENERGY_CHOICES[value.lower()]
    except KeyError:
        raise argparse.ArgumentTypeError('Choose Green, Yellow, Red, or 1–3.') from None


def energy(explicit=None):
    if explicit:
        return explicit
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return 'Yellow'
    print('Energy: [1] Green [2] Yellow [3] Red (Enter = Yellow)')
    while True:
        choice = input('> ').strip().lower()
        if not choice or choice in ENERGY_CHOICES:
            return ENERGY_CHOICES.get(choice, 'Yellow')
        print('Choose 1, 2, 3, or Enter.')


def capture(store, spoons, stream=None):
    stream = stream or sys.stdin
    entry_id = new_id()
    row = store.new_record(entry_id, spoons=spoons, state='capturing')
    interrupted = False
    error = ''
    with store.lock('capture-' + entry_id):
        path = store.raw(entry_id)
        with store.lock():
            # Exclusive creation protects originals even in the unlikely event of ID collision.
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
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
        try:
            sync_directory(path.parent)
        except OSError:
            error = 'capture_write_failed'
        with store.lock():
            # A read/encoding failure preserves the file as a draft, never dispatches it.
            try:
                raw = read_text(path, 4_100_000)
                row['raw_hash'] = digest(raw)
            except (OSError, UnicodeError, StorageError):
                raw = None
                error = 'capture_read_failed'
            if raw is not None and not raw.strip() and not error:
                path.unlink()
                store.record_path(entry_id).unlink()
                print('No thought recorded.')
                return None
            row.update(state='draft' if interrupted or error else 'saved', error=error)
            store.save(row)
            if interrupted or error:
                print(f'Local draft: {entry_id}. Nothing sent. ' + (
                    'Only the captured portion was saved. Use sm raw to check it.' if error
                    else 'Use sm save when ready to finish it locally.'))
            else:
                print(f'Saved locally: {entry_id}')
                try:
                    if process.queue(store, entry_id):
                        print('Reflection queued.')
                except model.ModelError as exc:
                    if exc.code != 'capture_only':
                        print(RECOVERY.get(exc.code, 'AI unavailable. Original saved; check --doctor.'))
    return entry_id


def finish_draft(store, entry_id):
    with store.lock():
        row = store.load(entry_id)
        if row['state'] != 'draft':
            raise StorageError('Choose an interrupted draft to save locally.')
        raw = read_text(store.raw(entry_id))
        if not raw.strip():
            raise StorageError('This draft has no captured text.')
        raw_hash = digest(raw)
        if row['raw_hash'] and row['raw_hash'] != raw_hash:
            raise StorageError('Draft changed on disk. Use sm raw or doctor to inspect it.')
        row.update(state='saved', raw_hash=raw_hash, error='')
        store.save(row)
    print(f'Draft saved locally: {entry_id}. Nothing queued.')


def sync(store, verify=False):
    with store.lock():
        unresolved = store.import_legacy()
        rows, damaged = store.reconcile(verify=verify)
        return rows, sorted(set(unresolved + damaged))


def display(store, entry_id, spoons, review_session=None):
    row = store.load(entry_id)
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
        error = plain(row['error'])
        print('No reflection ready. ' + (RECOVERY.get(error, error.replace('_', ' ')) if error else 'Original saved.'))
        return
    text = store.verified_output(row)
    if row['kind'] == 'patterns':
        for source_id in row['sources'].split(';'):
            try:
                if store.load(source_id)['review'] != 'rejected':
                    continue
            except StorageError:
                pass
            print('Some source feedback changed or needs repair since this pattern was generated.')
            break
    if spoons == 'Yellow':
        print(plain(model.output_summary(text, row['kind'])))
    else:
        print(model.terminal_output(text))
    if review_session:
        sys.stdout.flush()
        with store.lock():
            path = store.path(REVIEW_TARGET)
            try:
                current_session = read_text(path, 1000)
            except FileNotFoundError:
                return
            current = store.load(entry_id)
            if (current_session == review_session and current['state'] == 'complete'
                    and current['output_hash'] == row['output_hash']
                    and current['review'] != 'rejected'):
                target = {'id': entry_id, 'hash': row['output_hash'], 'full': spoons == 'Green'}
                atomic_write(path, json.dumps(target))


def review(store, selection, spoons, query=''):
    if spoons == 'Red':
        print('Review deferred. Use --raw ID for intentional access to your original.')
        return
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    review_session = None
    if interactive:
        review_session = json.dumps({'session': new_id()})
        with store.lock():
            atomic_write(store.path(REVIEW_TARGET), review_session)
    rows, damaged = sync(store)
    if damaged:
        print(f'{len(damaged)} metadata records need repair; see --doctor.')
    if query:
        matches = []
        skipped = 0
        needle = query.casefold()
        for row in rows:
            texts = []
            try:
                if row['kind'] == 'entry' and row['state'] != 'capturing' and store.raw(row['id']).exists():
                    texts.append(read_text(store.raw(row['id'])))
            except (StorageError, OSError, UnicodeError):
                skipped += 1
            if row['state'] == 'complete' and row['review'] != 'rejected':
                try:
                    texts.append(store.verified_output(row))
                except (StorageError, OSError, UnicodeError):
                    skipped += 1
            if any(needle in text.casefold() for text in texts):
                matches.append(row)
        rows = matches
        if skipped:
            print(f'{skipped} unreadable or changed files skipped. Use sm doctor.')
    if selection and selection != 'latest':
        display(store, selection, spoons, review_session)
        return
    if not rows:
        print('No matching entries yet.')
        return
    if spoons == 'Yellow' and not query:
        display(store, rows[-1]['id'], spoons, review_session)
        return
    # No fzf/editor dependence, no hidden full-content previews.
    if not interactive:
        if query:
            for row in rows[-20:]:
                print(f'{row["id"]} | {row["state"]}')
        else:
            display(store, rows[-1]['id'], spoons)
        return
    ordered = list(reversed(rows))
    start = 0
    while True:
        candidates = ordered[start:start + 20]
        for number, row in enumerate(candidates, 1):
            print(f'{number}. {plain(row["created_at"][:19])} | {row["kind"]} | {row["state"]}')
        print(f'{start + 1}–{start + len(candidates)} of {len(rows)}. Number or Enter opens; n/p changes page; q stops.')
        choice = input('> ').strip().lower() or '1'
        if choice == 'q':
            return
        if choice == 'n' and start + 20 < len(ordered):
            start += 20
        elif choice == 'p' and start:
            start -= 20
        elif choice.isascii() and choice.isdecimal() and len(choice) <= 2 and 1 <= int(choice) <= len(candidates):
            display(store, candidates[int(choice) - 1]['id'], spoons, review_session)
            return
        else:
            print('Choose a listed number, an available page, or q.')


def queue_patterns(store, spoons):
    if spoons != 'Green':
        print('Patterns can wait. Use --energy Green when you want them.')
        return
    with store.lock():
        unresolved = store.import_legacy()
        rows, damaged = store.reconcile(verify=False)
        if any(row['kind'] == 'patterns' and row['state'] in {'queued', 'running'} for row in rows):
            print('A pattern review is already queued or running.')
            return
        sources, hashes, total = [], [], 0
        originals = [row for row in rows if row['kind'] == 'entry']
        for row in reversed(originals):
            if len(sources) >= 20 or total >= model.MAX_INPUT:
                break
            if row['state'] in {'capturing', 'draft'} or row['review'] == 'rejected' or not row['raw_hash']:
                continue
            try:
                raw = read_text(store.raw(row['id']), model.MAX_INPUT - total)
            except (StorageError, OSError, UnicodeError):
                continue
            if not raw.strip() or digest(raw) != row['raw_hash']:
                continue
            sources.append(row['id'])
            hashes.append(row['raw_hash'])
            total += len(raw)
        if len(sources) < 2:
            print('At least two eligible original entries are needed. Large entries and drafts stay local.')
            return
        if store.deletion_pending():
            raise model.ModelError('deletion_pending')
        cfg = model.connection(store)
        row = store.new_record(new_id(), kind='patterns', spoons='Green')
        unresolved_ids = {item for item in unresolved + damaged if ID_PATTERN.fullmatch(item)}
        row.update(sources=';'.join(sources), source_hashes=';'.join(hashes),
                   omitted=str(len(originals) - len(sources) + len(unresolved_ids)),
                   consent_hash=cfg['consent_hash'])
        store.save(row)
        process.queue(store, row['id'])
        print(f'Patterns queued: {row["id"]}. {len(sources)} originals selected; {row["omitted"]} omitted.')


def retry(store, entry_id=None):
    with store.lock():
        unresolved = store.import_legacy()
        rows, damaged = store.reconcile(verify=False)
        if damaged or unresolved:
            print(f'{len(set(damaged + unresolved))} unresolved records skipped. Use sm doctor.')
        if entry_id:
            row = store.load(entry_id)
            if row['state'] == 'capturing':
                raise StorageError('Capture is still active.')
            if row['state'] == 'complete' and row['review'] != 'rejected':
                try:
                    store.verified_output(row)
                except (StorageError, OSError, UnicodeError):
                    row.update(state='failed', error='output_integrity')
                    store.save(row)
            candidates = [row]
        else:
            candidates = [row for row in rows if process.retryable(row)]
            skipped = sum(row['state'] == 'failed' for row in rows) - len(candidates)
            if skipped:
                print(f'{skipped} failures need attention before retry. Use sm doctor.')
        queued_ids = []
        queue_started_at = now()
        try:
            for row in candidates:
                if len(queued_ids) >= 20:
                    print('20 jobs queued. Use sm retry for remaining failures.')
                    break
                try:
                    if process.queue(store, row['id'], start_worker=False):
                        queued_ids.append(row['id'])
                except (StorageError, OSError, UnicodeError):
                    if entry_id:
                        raise
                    print(f'{row["id"]} skipped. Use sm doctor.')
        finally:
            if queued_ids:
                try:
                    process.launch(store, queue_started_at=queue_started_at)
                except model.ModelError as exc:
                    for queued_id in queued_ids:
                        failed = store.load(queued_id)
                        failed.update(state='failed', error=exc.code)
                        store.save(failed)
                    raise
        print(f'{len(queued_ids)} entries queued. Originals and capture energy preserved.')


def feedback(store, entry_id, decision, expected=None):
    if decision not in {'accepted', 'rejected'}:
        raise StorageError('Feedback must be accepted or rejected.')
    with store.lock():
        if entry_id == 'last-review':
            try:
                target = json.loads(read_text(store.path(REVIEW_TARGET), 1000))
                entry_id, expected = valid_id(target['id']), target['hash']
                if not isinstance(expected, str) or not expected:
                    raise ValueError
            except (FileNotFoundError, ValueError, KeyError, TypeError, UnicodeError):
                raise StorageError('Open a current reflection with sm r before using sm yes or sm no.') from None
            if decision == 'accepted' and target.get('full') is not True:
                raise StorageError('Open the full reflection with sm r green before accepting it.')
        row = store.load(entry_id)
        if expected is not None and row['output_hash'] != expected:
            raise StorageError('That reflection changed. Open the current version with sm r first.')
        store.verified_output(row)
        row['review'] = decision
        store.save(row)
        try:
            store.rebuild_index()
        except (OSError, StorageError):
            print('Index needs attention. Use --rebuild-index.')
    print(f'Feedback saved for {entry_id}: {decision}.')


def approve_reflection(store, entry_id, confirmed):
    from lifecycle import approve

    row = store.load(entry_id)
    text = store.verified_output(row)
    print(model.terminal_output(text))
    if approve(f'Accept this reflection for {entry_id}?', confirmed):
        feedback(store, entry_id, 'accepted', expected=row['output_hash'])


def correction(store, entry_id):
    print('Write your correction; Ctrl+D saves. No model request.', file=sys.stderr)
    note = sys.stdin.read(12001)
    if not note.strip() or len(note) > 12000:
        raise StorageError('Correction must contain 1–12000 characters.')
    with store.lock():
        row = store.load(entry_id)
        if row['kind'] != 'entry' or row['state'] == 'capturing' or not store.raw(entry_id).is_file():
            raise StorageError('Choose an original that has finished capturing.')
        # Withhold the old interpretation before writing the note. A partial failure
        # can leave the interpretation rejected, but never eligible beside a new note.
        row['review'] = 'rejected'
        store.save(row)
        atomic_write(store.path(f'data/corrections/{entry_id}_{new_id()}.md'), note)
    print('Correction saved separately. Original preserved; old interpretation marked as not fitting.')


def doctor(store, repair=False):
    import lifecycle

    rows, damaged = sync(store, verify=True)
    issues = store.permissions(repair)
    print(f'{len(rows)} records; {len(damaged)} damaged metadata records.')
    if damaged:
        print('Unresolved records or paths: ' + ', '.join(plain(item) for item in damaged))
    print(f'{len(issues)} permission issues' + (' repaired where safe.' if repair else '; use --repair-permissions to repair.'))
    for issue in issues[:20]:
        print('  ' + plain(issue))
    try:
        pending = lifecycle.pending_deletion(store)
    except StorageError:
        print('Pending deletion needs repair. Check data/deletion.json in the archive.')
    else:
        if pending:
            print(f'Approved deletion was interrupted. Use sm delete {pending} to resume.')
    for issue in lifecycle.brief_issues(store)[:20]:
        print('  ' + plain(issue).replace('\n', '?').replace('\t', '?'))
    for folder in ('data/backups', 'data/restores'):
        interrupted = list((store.root / folder).glob('.pending-*'))
        if interrupted:
            print(f'{len(interrupted)} staging artifacts in {folder}. Completed archives use a visible ID.')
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
    attention = [row for row in reversed(rows) if row['state'] in {'failed', 'draft'}]
    for row in attention[:20]:
        print(f'{row["id"]}: {row["state"]} / {plain(row["error"]) or "local_only"}')
        if row['state'] == 'failed' and row['review'] != 'rejected' and not process.retryable(row):
            print(f'  After resolving this issue, use sm go {row["id"]} to process it explicitly.')
    if len(attention) > 20:
        print(f'{len(attention) - 20} older drafts or failures also need attention.')
    print('No network check performed. Runtime, usability, and clinical validation are separate.')


def parser():
    result = argparse.ArgumentParser(description='Personal reflection, with AI off until configured. Daily shortcuts: sm e (entry), sm r (review), sm s (status), sm save (finish draft locally), sm b (brief), sm x (export), sm c (correction), sm yes/no (review feedback).')
    actions = result.add_mutually_exclusive_group()
    actions.add_argument('--entry', '-e', action='store_true', help='capture; piped text defaults to Yellow')
    actions.add_argument('--review', '-r', nargs='?', const='latest', metavar='ID', help='read-only review')
    actions.add_argument('--search', nargs='+', metavar='TEXT', help='search originals and eligible reflections')
    actions.add_argument('--raw', nargs='?', const='latest', metavar='ID', help='intentional access to an original at any energy')
    actions.add_argument('--status', '-s', action='store_true')
    actions.add_argument('--patterns', '-p', action='store_true', help='queue bounded pattern review on Green')
    actions.add_argument('--retry', action='store_true', help='retry up to 20 temporary processing failures')
    actions.add_argument('--process', nargs='?', const='latest', metavar='ID', help='explicitly process a saved entry or draft')
    actions.add_argument('--save-draft', nargs='?', const='latest', metavar='ID', help='finish an interrupted draft locally')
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
    result.add_argument('--energy', type=energy_value, metavar='GREEN|YELLOW|RED')
    result.add_argument('--endpoint', default='', help='setup only: OpenAI-compatible base URL')
    result.add_argument('--model', default='', help='setup only: model identifier')
    result.add_argument('--consent', action='store_true', help='setup: acknowledge the documented data flow')
    result.add_argument('--confirm', action='store_true', help='explicit approval for this command’s displayed scope')
    result.add_argument('--include-reflections', action='store_true', help='brief: include only explicitly accepted reflections')
    return result


def latest(store, purpose='raw'):
    rows, damaged = sync(store)
    raw_ids = set(store.original_ids())
    originals = [row for row in rows if row['kind'] == 'entry' and row['id'] in raw_ids]
    if purpose == 'raw':
        capturing = {row['id'] for row in originals if row['state'] == 'capturing'}
        unresolved = raw_ids - capturing - {row['id'] for row in originals}
        eligible = [row['id'] for row in originals if row['state'] != 'capturing']
        if unresolved and (not eligible or max(unresolved) > eligible[-1]):
            return max(unresolved)
        if eligible:
            return eligible[-1]
    elif purpose == 'save_draft':
        drafts = [row for row in originals if row['state'] == 'draft']
        if drafts:
            return drafts[-1]['id']
        raise StorageError('No interrupted draft with captured text.')
    else:
        finished = [row for row in originals if row['state'] != 'capturing']
        if purpose == 'brief':
            eligible = [row for row in finished if row['state'] != 'draft' and row['raw_hash']]
            if finished and finished[-1]['state'] == 'draft':
                raise StorageError('Your latest entry is an interrupted draft. Use sm save, then sm b.')
            finished = eligible
        if finished:
            return finished[-1]['id']
    if damaged:
        raise StorageError('No eligible original found. Use sm doctor to find unresolved records.')
    raise StorageError('No saved originals yet.')


def shortcuts(argv):
    aliases = {'e': ['--entry'], 'r': ['--review'], 's': ['--status'],
               'p': ['--patterns'], 'b': ['--brief'], 'x': ['--export'],
               'c': ['--correct'], 'raw': ['--raw'], 'retry': ['--retry'],
               'go': ['--process'], 'save': ['--save-draft'], 'find': ['--search'], 'doctor': ['--doctor'],
               'backup': ['--backup'], 'restore': ['--restore'], 'delete': ['--delete'],
               'setup': ['--configure'], 'help': ['--help']}
    if argv and argv[0] in {'yes', 'no'}:
        decision = 'accepted' if argv[0] == 'yes' else 'rejected'
        target, *tail = argv[1:] or ['last-review']
        return ['--feedback', target, decision, *tail]
    if argv and argv[0] in aliases:
        tail = argv[1:]
        if argv[0] in {'e', 'r', 'p'} and tail and tail[0].lower() in ENERGY_CHOICES:
            tail = ['--energy', ENERGY_CHOICES[tail[0].lower()]] + tail[1:]
        return aliases[argv[0]] + tail
    return argv


def main(argv=None):
    args = parser().parse_args(shortcuts(list(sys.argv[1:] if argv is None else argv)))
    if not any([args.entry, args.review, args.search, args.raw, args.status, args.patterns,
                args.retry, args.process, args.save_draft, args.feedback, args.correct, args.brief is not None, args.export,
                args.backup, args.restore, args.delete, args.doctor, args.repair_permissions,
                args.rebuild_index, args.configure]):
        print('sm e — save a thought\nsm r — review\nsm s — status\nsm b — prepare a brief\nsm x — preview/export\nsm help — all commands')
        return 0
    spoons = None
    if args.review or args.search:
        spoons = args.energy or ('Yellow' if args.search else energy())
        if spoons == 'Red':
            review(None, args.review, spoons)
            return 0
    store = Store()
    for name in ('raw', 'process', 'correct', 'save_draft'):
        if getattr(args, name) == 'latest':
            setattr(args, name, latest(store, name))
    if args.feedback and args.feedback[0] == 'latest':
        args.feedback[0] = 'last-review'
    if args.brief == []:
        args.brief = [latest(store, 'brief')]
    if args.export == 'latest':
        from lifecycle import latest_brief

        args.export = latest_brief(store)
    if args.entry:
        capture(store, energy(args.energy))
    elif args.review or args.search:
        review(store, args.review, spoons, ' '.join(args.search or []))
    elif args.raw:
        path = store.raw(args.raw)
        try:
            print(plain(read_text(path)))
        except (StorageError, OSError, UnicodeError):
            raise StorageError(f'Could not display the original as text. Check {plain(str(path))} or use sm doctor.') from None
    elif args.status:
        rows, damaged = sync(store)
        counts = Counter(row['state'] for row in rows)
        print(', '.join(f'{counts[s]} {s}' for s in ['saved', 'draft', 'capturing', 'queued', 'running', 'complete', 'failed', 'legacy']) + f'; {len(damaged)} metadata issues.')
        if damaged or store.deletion_pending() or (counts['failed'] and not any(process.retryable(row) for row in rows)):
            print('Next: sm doctor')
        elif counts['failed']:
            print('Next: sm retry')
        elif counts['draft']:
            print('Next: sm raw to check your latest original, or sm save to finish the newest draft locally.')
    elif args.patterns:
        queue_patterns(store, energy(args.energy))
    elif args.retry or args.process:
        retry(store, args.process)
    elif args.save_draft:
        sync(store)
        finish_draft(store, args.save_draft)
    elif args.feedback:
        entry_id, decision = args.feedback
        if decision == 'accepted' and entry_id != 'last-review':
            approve_reflection(store, entry_id, args.confirm)
        else:
            feedback(store, entry_id, decision)
    elif args.correct:
        correction(store, args.correct)
    elif args.doctor or args.repair_permissions:
        doctor(store, args.repair_permissions)
    elif args.rebuild_index:
        with store.lock():
            unresolved = store.import_legacy()
            damaged = store.rebuild_index()
        print(f'Index rebuilt; {len(set(unresolved + damaged))} unresolved records omitted.')
    elif args.configure:
        with store.lock():
            cfg = model.configure(store, args.configure, args.endpoint, args.model, args.consent)
        print('Mode saved: ' + cfg['mode'] + (f'. Destination: {cfg["endpoint"]}; model: {cfg["model"]}' if cfg['mode'] != 'capture' else '. Future model requests are disabled.'))
        print('Saved entries are not sent automatically. An already transmitted request cannot be recalled.')
    else:
        import lifecycle
        if args.brief:
            with store.lock():
                store.import_legacy()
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
