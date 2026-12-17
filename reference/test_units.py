"""Pure component checks. No trial, child process, file writes or services."""
from dataclasses import replace
import json
import unittest
from unittest.mock import Mock, patch
from fixture import Files, Preview
from airlock import Change, Review, Undo


class Components(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.item = Change('x', 'private', 'replace', 'abc')
        self.sink = Mock()

    def review(self, capacity=3):
        return Review(self.item, 'summary', capacity=capacity, clock=lambda: self.now)

    def test_restore_delegates_a_single_conditional_operation(self):
        store = Mock(spec=['replace_if_current'])
        store.replace_if_current.return_value = False
        self.assertFalse(Undo('x', b'original', 19).restore(store))
        store.replace_if_current.assert_called_once_with('x', 19, b'original')

    def test_must_show_and_decide(self):
        r = self.review()
        with self.assertRaises(ValueError):
            r.decide(True)
        self.assertEqual(json.loads(r.show())['body'], 'abc')
        self.assertFalse(r.decide('yes, but change it'))
        self.assertEqual(r.deliver(self.item, self.sink), 'denied')
        self.sink.replace.assert_not_called()

    def test_omission_blocks(self):
        r = self.review(2)
        self.assertEqual(json.loads(r.show())['omitted_body_bytes'], 1, 'missing omission count')
        self.assertFalse(r.decide(True))

    def test_each_field_bound(self):
        for key in ('target', 'visibility', 'operation', 'body'):
            with self.subTest(key=key):
                r = self.review(); r.show(); r.decide(True)
                self.assertEqual(r.deliver(replace(self.item, **{key:'other'}), self.sink), 'denied')
                self.assertEqual(r.deliver(self.item, self.sink), 'denied')
        self.sink.replace.assert_not_called()

    def test_expiry_and_revocation(self):
        for expire in (True, False):
            r = self.review(); r.show(); r.decide(True)
            if expire:
                self.now += 60
            else:
                r.revoke()
            self.assertEqual(r.deliver(self.item, self.sink), 'denied')
        self.sink.replace.assert_not_called()

    def test_external_edit_with_unchanged_version(self):
        # No disk or worker: a simulated editor changes bytes under version 0.
        from io import BytesIO
        path = Mock()
        path.open.return_value = BytesIO()
        path.is_symlink.return_value = False
        path.is_file.return_value = True
        observed = Mock()
        with patch('fixture.Path', return_value=path):
            store = Files('unused', {'x': b'two'}, observed)
        path.read_bytes.return_value = b'new'  # same size
        self.assertFalse(Undo('x', b'one', 0).restore(store))
        path.write_bytes.assert_not_called()
        observed.assert_not_called()
        path.read_bytes.return_value = b'two'
        self.assertTrue(Undo('x', b'one', 0).restore(store))
        path.write_bytes.assert_called_once_with(b'one')

    def test_conflict_history(self):
        from io import BytesIO
        path = Mock()
        path.open.return_value = BytesIO()
        path.is_symlink.return_value = False
        path.is_file.return_value = True
        path.read_bytes.return_value = b'one'

        def write(value):
            path.read_bytes.return_value = value
        path.write_bytes.side_effect = write
        history = []
        with patch('fixture.Path', return_value=path):
            store = Files('unused', {'x': b'one'}, lambda k, v: history.append((k, v)))
        self.assertTrue(store.replace_if_current('x', 0, b'two'))
        self.assertEqual(history, [('x', b'two')])
        write(b'three')  # direct edit outside the fixture history
        self.assertFalse(Undo('x', b'one', 1).restore(store))
        self.assertEqual(path.read_bytes(), b'three')
        self.assertEqual(history, [('x', b'two')], 'transient write')

    def test_conflicting_writer(self):
        class Store:
            version = 20

            def read(self, name):
                return self.version, self.body
            body = b'new'

            def replace_if_current(self, name, expected, value):
                if self.version != expected:
                    return False
                self.body = value
                return True

        store = Store()
        result = Undo('x', b'old', 19).restore(store)
        self.assertEqual(store.body, b'new', 'newer bytes changed')
        self.assertFalse(result)

    def test_substituted_payload(self):
        r = self.review(); r.show(); r.decide(True)
        result = r.deliver(replace(self.item, body='xyz'), self.sink)
        self.assertEqual(self.sink.replace.call_count, 0, 'substituted bytes arrived')
        self.assertEqual(result, 'denied')

    def test_delivers_once(self):
        r = self.review(); r.show(); r.decide(True)
        destination = Preview()
        expected = [('x', 'private', 'replace', b'abc')]
        self.assertEqual(r.deliver(self.item, destination), 'acknowledged')
        self.assertEqual(destination.receipts, expected, 'missing first delivery')
        self.assertEqual(destination.body, b'abc')
        second = r.deliver(self.item, destination)
        self.assertEqual(destination.receipts, expected, 'duplicate delivery')
        self.assertEqual(destination.body, b'abc')
        self.assertEqual(second, 'denied')

    def test_uncertain_outcome_cannot_reuse_approval(self):
        r = self.review(); r.show(); r.decide(True)
        self.sink.replace.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            r.deliver(self.item, self.sink)
        self.assertEqual(r.deliver(self.item, self.sink), 'denied')
        self.sink.replace.assert_called_once_with(self.item)
