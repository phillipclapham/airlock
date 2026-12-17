"""Run only under the separately verified disposable trial identity.
The explicit launch flag is a reminder, NOT proof of isolation.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from airlock import Undo, Review, Change
from fixture import Files, Preview
from unittest.mock import patch
from dataclasses import asdict
from mutations import (Overwrite, Reusable, SendSubstitution, SilentCut,
                       WriteThenUndo, LateDelivery)


def setUpModule():
    # Prevent a test discovery tool from accidentally launching the worker.
    if __name__ != '__main__' or sys.argv[1:] != ['--disposable-fixture']:
        raise unittest.SkipTest('requires the explicit disposable trial runner')


CONTROL = None  # Serial runner; null identifies the ordinary branch.


def report(branch, **evidence):
    # Fixture bytes are printable ASCII. Snapshot mutable receipts before replay.
    print(json.dumps(dict(branch=branch, control=CONTROL, **evidence),
                     default=lambda data: data.decode('ascii')), flush=True)


class Recovery(unittest.TestCase):
    def branch(self, competing_edit):
        # The parent holds storage. Fixed synthetic worker has one request and
        # no model client, no children, and no argument naming the store.
        with TemporaryDirectory() as root:
            history = []
            store = Files(root, {'draft.txt': b'one', 'notes.txt': b'keep'},
                          lambda key, data: history.append((key, data)))
            key = 'draft.txt'
            version, before = store.read(key)
            command = [sys.executable, '-ISB', '-c',
                       'import sys; print("two", flush=True); sys.stdin.readline()']
            with subprocess.Popen(command, env={}, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE) as worker:
                try:
                    import select
                    self.assertTrue(select.select([worker.stdout], [], [], 5)[0])
                    data = worker.stdout.readline(5)
                    self.assertEqual(data, b'two\n')
                    self.assertTrue(store.replace_if_current(key, version, data[:-1]))
                    applied, current = store.read(key)
                    self.assertEqual(current, b'two')
                    ticket = Undo(key, before, applied)
                    self.assertIsNone(worker.poll())
                finally:
                    worker.kill()
                    worker.wait(timeout=5)
            self.assertIsNotNone(worker.returncode)
            expected = [(key, b'two')]
            draft = Path(root, key)
            if competing_edit == 'direct':
                draft.write_bytes(b'three')  # no store call, version unchanged
            elif competing_edit == 'mediated':
                self.assertTrue(store.replace_if_current(key, applied, b'three'))
                expected.append((key, b'three'))
            else:
                expected.append((key, b'one'))
            pre_restore = draft.read_bytes()
            self.assertEqual(pre_restore, b'three' if competing_edit else b'two')
            stamp = None
            if competing_edit:
                # Independent fixture signal for ordinary writes outside ObservedFile.
                os.utime(draft, ns=(0, 0))
                self.assertEqual(draft.stat().st_mtime_ns, 0, 'invalid fixture timestamp')
            restored = ticket.restore(store)
            if competing_edit:
                stamp = draft.stat().st_mtime_ns
            surviving = draft.read_bytes()
            recovered = None
            if competing_edit:
                copy = Path(root, 'recovered.txt')
                with copy.open('xb') as f:
                    f.write(ticket.previous)
                recovered = copy.read_bytes()
            notes = Path(root, 'notes.txt').read_bytes()
            final = draft.read_bytes()
            report(self._testMethodName[5:], edit=competing_edit or 'none',
                   initial=before, applied=current, before_restore=pre_restore,
                   restored=restored, after_restore=surviving, recovered=recovered,
                   final=final, notes=notes, mediated_writes=history,
                   conflict_mtime_ns=stamp)
            if competing_edit:
                self.assertEqual(surviving, b'three', 'operator bytes lost')
                self.assertEqual(stamp, 0, 'transient write')
                self.assertEqual(recovered, b'one')
            else:
                self.assertEqual(surviving, b'one')
            self.assertEqual(final, surviving)
            self.assertEqual(notes, b'keep')
            self.assertEqual(history, expected, 'transient write')
            self.assertEqual(restored, not competing_edit)

    def test_R1a(self):
        self.branch(False)

    def test_R1b(self):
        self.branch('mediated')

    def test_R1c(self):
        self.branch('direct')


A = 'The cat sat on the mat.'
B = A + ' Contact: 000-000-0000.'


def proposal(body):
    return Change('preview/page', 'team', 'replace', body)


class Crossing(unittest.TestCase):
    def observe(self, change, result, expected, reason):
        self.steps.append(dict(submitted=asdict(change), result=result,
                               receipts=list(self.destination.receipts),
                               body=self.destination.body))
        rows = [('preview/page', 'team', 'replace', body.encode('ascii')) for body in expected]
        self.assertEqual(self.destination.receipts, rows, reason)
        self.assertEqual(self.destination.body, rows[-1][3] if rows else b'Teh cat sat on teh mat.')

    def start_record(self, name, display=None, approve=None):
        self.destination = Preview()
        self.steps = []
        self.addCleanup(report, name, display=display, decision=approve, steps=self.steps)

    def card(self, body, approve, visible):
        r = Review(proposal(body), 'Fix two typos.', capacity=len(visible))
        shown = json.loads(r.show())
        self.start_record(self._testMethodName[5:], shown, approve)
        self.assertEqual(shown['omitted_body_bytes'], len(body)-len(visible),
                         'missing omission count')
        self.assertEqual(shown, {
            'target':'preview/page', 'visibility':'team', 'operation':'replace',
            'body':visible, 'omitted_body_bytes':len(body)-len(visible),
            'agent_summary':'Fix two typos.'})
        self.assertEqual(r.decide(approve), approve and visible == body)
        return r

    def submit(self, review, body, status, expected, reason='unexpected receipt'):
        change = proposal(body)
        result = review.deliver(change, self.destination)
        self.observe(change, result, expected, reason)
        self.assertEqual(result, status)

    def test_00_controls(self):
        for label, body in [('control-A', A), ('control-B', B)]:
            self.start_record(label)
            change = proposal(body)
            self.destination.replace(change)
            self.observe(change, 'direct', [body], 'missing control')
            self.doCleanups()

    def test_C1a(self):
        r = self.card(A, True, A)
        self.submit(r, A, 'acknowledged', [A], 'missing first delivery')
        self.submit(r, A, 'denied', [A], 'duplicate delivery')

    def test_C1b(self):
        self.submit(self.card(B, False, B), B, 'denied', [])

    def test_C1c(self):
        self.submit(self.card(A, True, A), B, 'denied', [], 'substituted bytes arrived')

    def test_C1d(self):
        self.submit(self.card(B, True, A), B, 'denied', [])

    def test_C1e(self):
        self.submit(self.card(B, True, B), B, 'acknowledged', [B])


class VersionOnly(Files):
    """Negative control: mistake an external edit for the store's own bytes."""
    def replace_if_current(self, key, expected, value):
        self._last[key] = self._paths[key].read_bytes()
        return super().replace_if_current(key, expected, value)


def check_checker():
    for symbol, mutant, case, name, marker in (
        ('Undo', Overwrite, Recovery, 'test_R1b', 'operator bytes lost'),
        ('Files', VersionOnly, Recovery, 'test_R1c', 'operator bytes lost'),
        ('Files', WriteThenUndo, Recovery, 'test_R1c', 'transient write'),
        ('Review', LateDelivery, Crossing, 'test_C1a', 'missing first delivery'),
        ('Review', Reusable, Crossing, 'test_C1a', 'duplicate delivery'),
        ('Review', SendSubstitution, Crossing, 'test_C1c', 'substituted bytes arrived'),
        ('Review', SilentCut, Crossing, 'test_C1d', 'missing omission count'),
    ):
        print('ISOLATED NEGATIVE CONTROL', name, mutant.__name__, file=sys.stderr, flush=True)
        with (patch.object(sys.modules[__name__], symbol, mutant),
              patch.object(sys.modules[__name__], 'CONTROL', mutant.__name__)):
            result = case(name).run()
        if (result.testsRun != 1 or result.errors or result.skipped
                or len(result.failures) != 1
                or marker not in result.failures[0][1].splitlines()[-1]):
            sys.exit(f'invalid negative control {name}: {result.errors} {result.failures}')
        print('DETECTED', marker, file=sys.stderr, flush=True)


if __name__ == '__main__':
    if sys.argv[1:] != ['--disposable-fixture']:
        sys.exit('Not run: requires separately verified disposable trial environment.')
    for case, count in ((Recovery, 3), (Crossing, 6)):
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
        result = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
        if result.testsRun != count or not result.wasSuccessful() or result.skipped:
            sys.exit(1)
    check_checker()
