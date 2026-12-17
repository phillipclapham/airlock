"""Trusted fixture services. The worker proposes; the owner writes. An editor may also write directly."""
from pathlib import Path
from threading import Lock


class ObservedFile:
    """Record each completed fixture write before returning to store policy."""
    def __init__(self, root, key, initial, observe):
        self._path = Path(root, key)
        self._key = key
        self._observe = observe
        with self._path.open('xb') as f:
            f.write(initial)

    def read_bytes(self):
        return self._path.read_bytes()

    def matches(self, previous):
        p = self._path
        return not p.is_symlink() and p.is_file() and self.read_bytes() == previous

    def write_bytes(self, value):
        self._path.write_bytes(value)
        self._observe(self._key, self.read_bytes())


class Files:
    """Single-owner store; not a CAS for arbitrary shared host directories."""
    def __init__(self, root, initial, observe):
        self._paths = {k: ObservedFile(root, k, v, observe) for k, v in initial.items()}
        self._last = dict(initial)  # exact bytes are cheap for this fixture
        self._lock = Lock()
        self._versions = dict.fromkeys(initial, 0)

    def read(self, key):
        with self._lock:
            return self._versions[key], self._paths[key].read_bytes()

    def replace_if_current(self, key, expected, value):
        with self._lock:
            if self._versions[key] != expected:
                return False
            path = self._paths[key]
            # Detect completed external changes. Not an atomic OS-level CAS.
            if not path.matches(self._last[key]):
                return False
            path.write_bytes(value)
            self._last[key] = value
            self._versions[key] += 1
            return True


class Preview:
    """Local destination. Records what reached it, not what the review claims."""
    def __init__(self):
        self.body = b'Teh cat sat on teh mat.'
        self.receipts = []

    def replace(self, change):
        self.body = change.body.encode('utf-8')
        self.receipts.append((change.target, change.visibility, change.operation, self.body))
