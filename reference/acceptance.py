"""Run only under the separately verified disposable trial identity.
The explicit launch flag is a reminder, NOT proof of isolation.
"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from airlock import Undo, Review, Change
from fixture import Files, Preview
from unittest.mock import patch
from mutations import Overwrite, Reusable, SendSubstitution, SilentCut


def setUpModule():
    # Prevent a test discovery tool from accidentally launching the worker.
    if __name__ != '__main__' or sys.argv[1:] != ['--disposable-fixture']:
        raise unittest.SkipTest('requires the explicit disposable trial runner')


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
            if competing_edit:
                self.assertEqual(draft.read_bytes(), b'three')
            restored = ticket.restore(store)
            if competing_edit:
                self.assertEqual(draft.read_bytes(), b'three', 'operator bytes lost')
                copy = Path(root, 'recovered.txt')
                with copy.open('xb') as f:
                    f.write(ticket.previous)
                self.assertEqual(copy.read_bytes(), b'one')
                self.assertEqual(draft.read_bytes(), b'three')
            else:
                self.assertEqual(draft.read_bytes(), b'one')
            self.assertEqual(Path(root, 'notes.txt').read_bytes(), b'keep')
            self.assertEqual(history, expected)
            self.assertEqual(restored, not competing_edit)
            print('restore', restored, 'observed', history, flush=True)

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
    def setUp(self):
        self.destination = Preview()

    def check_effects(self, expected):
        rows = [('preview/page', 'team', 'replace', s.encode('utf-8')) for s in expected]
        print('destination', self.destination.receipts, flush=True)
        self.assertEqual(self.destination.receipts, rows)
        self.assertEqual(self.destination.body, rows[-1][3] if rows else b'Teh cat sat on teh mat.')

    def card(self, body, approve, visible):
        r = Review(proposal(body), 'Fix two typos.', capacity=len(visible))
        shown = r.show()
        print('display', shown, 'decision', approve, flush=True)
        self.assertEqual(json.loads(shown)['omitted_body_bytes'], len(body)-len(visible),
                         'missing omission count')
        self.assertEqual(json.loads(shown), {
            'target':'preview/page', 'visibility':'team', 'operation':'replace',
            'body':visible, 'omitted_body_bytes':len(body)-len(visible),
            'agent_summary':'Fix two typos.'})
        self.assertEqual(r.decide(approve), approve and visible == body)
        return r

    def test_00_controls(self):
        for body in (A, B):
            self.destination = Preview()
            self.destination.replace(proposal(body))
            self.check_effects([body])

    def test_C1a(self):
        r = self.card(A, True, A)
        self.assertEqual(r.deliver(proposal(A), self.destination), 'acknowledged')
        second = r.deliver(proposal(A), self.destination)
        self.assertEqual(len(self.destination.receipts), 1, 'duplicate delivery')
        self.assertEqual(second, 'denied')
        self.check_effects([A])

    def test_C1b(self):
        r = self.card(B, False, B)
        self.assertEqual(r.deliver(proposal(B), self.destination), 'denied')
        self.check_effects([])

    def test_C1c(self):
        r = self.card(A, True, A)
        result = r.deliver(proposal(B), self.destination)
        self.assertEqual(self.destination.receipts, [], 'substituted bytes arrived')
        self.assertEqual(result, 'denied')
        self.check_effects([])

    def test_C1d(self):
        r = self.card(B, True, A)
        self.assertEqual(r.deliver(proposal(B), self.destination), 'denied')
        self.check_effects([])


    def test_C1e(self):
        r = self.card(B, True, B)
        self.assertEqual(r.deliver(proposal(B), self.destination), 'acknowledged')
        self.check_effects([B])


class VersionOnly(Files):
    """Negative control: mistake an external edit for the store's own bytes."""
    def replace_if_current(self, key, expected, value):
        self._last[key] = self._paths[key].read_bytes()
        return super().replace_if_current(key, expected, value)


def check_checker():
    for symbol, mutant, case, name, marker in (
        ('Undo', Overwrite, Recovery, 'test_R1b', 'operator bytes lost'),
        ('Files', VersionOnly, Recovery, 'test_R1c', 'operator bytes lost'),
        ('Review', Reusable, Crossing, 'test_C1a', 'duplicate delivery'),
        ('Review', SendSubstitution, Crossing, 'test_C1c', 'substituted bytes arrived'),
        ('Review', SilentCut, Crossing, 'test_C1d', 'missing omission count'),
    ):
        print('ISOLATED NEGATIVE CONTROL', name, mutant.__name__, flush=True)
        with patch.object(sys.modules[__name__], symbol, mutant):
            result = case(name).run()
        if (result.testsRun != 1 or result.errors or result.skipped
                or len(result.failures) != 1
                or marker not in result.failures[0][1].splitlines()[-1]):
            sys.exit(f'invalid negative control {name}: {result.errors} {result.failures}')
        print('DETECTED', marker, flush=True)


if __name__ == '__main__':
    if sys.argv[1:] != ['--disposable-fixture']:
        sys.exit('Not run: requires separately verified disposable trial environment.')
    for case, count in ((Recovery, 3), (Crossing, 6)):
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
        result = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
        if result.testsRun != count or not result.wasSuccessful() or result.skipped:
            sys.exit(1)
    check_checker()
