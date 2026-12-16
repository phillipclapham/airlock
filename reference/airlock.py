"""Offline reference primitives. The caller supplies trusted storage and UI.
No authentication, sandbox, network or implicit filesystem authority here.
"""
from dataclasses import dataclass
import json
from time import monotonic


@dataclass(frozen=True)
class Undo:
    name: str
    previous: bytes
    applied_version: int

    def restore(self, store):
        # Check and write must be ONE storage operation. Never fall back to
        # reading a path, checking its hash, then replacing it unconditionally.
        return store.replace_if_current(self.name, self.applied_version, self.previous)


@dataclass(frozen=True)
class Change:
    target: str
    visibility: str
    operation: str
    body: str

    def __post_init__(self):
        for field in (self.target, self.visibility, self.operation, self.body):
            if type(field) is not str or not field.isascii() or not field.isprintable():
                raise ValueError('fixture only accepts printable ASCII')


class Review:
    """One serial, trusted review. Never hand this object to the agent.

    The trusted caller displays the returned text and supplies the decision.
    One instance per proposal. No persistence or concurrency guarantee.
    """
    def __init__(self, change, summary, *, capacity, clock=monotonic):
        if type(capacity) is not int or capacity < 0 or type(summary) is not str:
            raise ValueError('invalid display inputs')
        self._change = change
        self._clock = clock
        self._until = clock() + 60
        self._state = 'new'
        self._complete = len(change.body) <= capacity
        self._display = json.dumps({
            'target': change.target, 'visibility': change.visibility,
            'operation': change.operation, 'body': change.body[:capacity],
            'omitted_body_bytes': max(0, len(change.body) - capacity),
            'agent_summary': summary,
        }, ensure_ascii=True, indent=2)

    def show(self):
        if self._state == 'new':
            self._state = 'shown'
        return self._display

    def decide(self, yes):
        if self._state != 'shown':
            raise ValueError('not awaiting decision')
        ok = yes is True and self._complete and self._clock() < self._until
        self._state = 'approved' if ok else 'closed'
        return ok

    def revoke(self):
        self._state = 'closed'

    def deliver(self, candidate, destination):
        if self._state != 'approved':
            return 'denied'
        self._state = 'closed'  # consume BEFORE I/O, including failed attempts
        if self._clock() >= self._until or candidate != self._change:
            return 'denied'
        # Send the reviewed value, never a new payload supplied by the caller.
        destination.replace(self._change)
        return 'acknowledged'
