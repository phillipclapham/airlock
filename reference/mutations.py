"""Can our component checks detect six specific mistakes?

Direct launch runs only the in-memory unit checks. Substitute a faulty implementation for one
check at a time. A crash, skip or unrelated assertion is not a detection.
"""
import json
import unittest
from unittest.mock import patch
import test_units
from airlock import Review, Undo
from fixture import Files


class Overwrite(Undo):
    def restore(self, store):
        # Mistake: refresh the expected version, overwriting a newer edit.
        return store.replace_if_current(self.name, store.read(self.name)[0], self.previous)


class SendSubstitution(Review):
    def deliver(self, candidate, destination):
        self._change = candidate
        return super().deliver(candidate, destination)


class Reusable(Review):
    def deliver(self, candidate, destination):
        result = super().deliver(candidate, destination)
        if result == 'acknowledged':
            self._state = 'approved'
        return result


class SilentCut(Review):
    def show(self):
        data = json.loads(super().show())
        data['omitted_body_bytes'] = 0
        return json.dumps(data)


class WriteThenUndo(Files):
    """Incorrect history, same final bytes and reported conflict."""
    def replace_if_current(self, key, expected, value):
        file = self._paths[key]
        if file.matches(self._last[key]):
            return super().replace_if_current(key, expected, value)
        previous = file.read_bytes()
        file.write_bytes(value)
        file.write_bytes(previous)
        return False


class LateDelivery(Review):
    """Simulate an acknowledgement arriving before the first effect."""
    def deliver(self, candidate, destination):
        if not hasattr(self, 'pending'):
            self.pending = candidate
            return 'acknowledged'
        destination.replace(self.pending)
        return 'denied'


CASES = (
    (WriteThenUndo, 'conflict_history', 'transient write'),
    (LateDelivery, 'delivers_once', 'missing first delivery'),
    (Overwrite, 'conflicting_writer', 'newer bytes changed'),
    (SendSubstitution, 'substituted_payload', 'substituted bytes arrived'),
    (Reusable, 'delivers_once', 'duplicate delivery'),
    (SilentCut, 'omission_blocks', 'missing omission count'),
)


def main():
    failed = False
    for broken, check, reason in CASES:
        name = broken.__base__.__name__
        for implementation in (broken.__base__, broken):
            with patch.object(test_units, name, implementation):
                outcome = test_units.Components('test_' + check).run()
            if outcome.testsRun != 1 or outcome.errors or outcome.skipped:
                raise RuntimeError(f'invalid check {check}: {outcome.errors or outcome.skipped}')
            if implementation is broken.__base__:
                if not outcome.wasSuccessful():
                    raise RuntimeError(f'baseline failed: {outcome.failures}')
                continue
            if not outcome.failures:
                print('MISSED', broken.__name__)
                failed = True
            elif len(outcome.failures) != 1 or reason not in outcome.failures[0][1].splitlines()[-1]:
                raise RuntimeError(f'unexpected failure: {outcome.failures}')
            else:
                print('DETECTED', broken.__name__, '—', reason)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
