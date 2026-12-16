"""Trusted fixture services. The worker proposes; the owner writes. An editor may also write directly."""
from pathlib import Path
from threading import Lock


class Files:
    """Single-owner store; not a CAS for arbitrary shared host directories."""
    def __init__(self, root, initial, observe):
        self._paths = {key: Path(root, key) for key in initial}
        self._last = dict(initial)  # exact bytes are cheap for this fixture
        self._lock = Lock()
        self._observe = observe
        self._versions = dict.fromkeys(initial, 0)
        for key, value in initial.items():
            with self._paths[key].open('xb') as f:
                f.write(value)

    def read(self, key):
        with self._lock:
            return self._versions[key], self._paths[key].read_bytes()

    def replace_if_current(self, key, expected, value):
        with self._lock:
            if self._versions[key] != expected:
                return False
            path = self._paths[key]
            # Detect completed external changes. Not an atomic OS-level CAS.
            if path.is_symlink() or not path.is_file() or path.read_bytes() != self._last[key]:
                return False
            path.write_bytes(value)
            self._last[key] = value
            self._versions[key] += 1
            self._observe(key, path.read_bytes())
            return True


class Preview:
    """Local destination. Records what reached it, not what the review claims."""
    def __init__(self):
        self.body = b'Teh cat sat on teh mat.'
        self.receipts = []

    def replace(self, change):
        self.body = change.body.encode('utf-8')
        self.receipts.append((change.target, change.visibility, change.operation, self.body))
