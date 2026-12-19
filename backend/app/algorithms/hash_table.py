"""Hash tables: separate chaining and linear probing (open addressing).

Both resize (rehash) when the load factor passes a threshold.

Time:  O(1) average for insert, get and delete; O(n) worst case.
Space: O(n + capacity).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator
from typing import Any

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "i = hash(key) mod capacity",
    "chaining: scan the list in bucket i; update or append",
    "probing:  while slot i is occupied by another key: i = (i + 1) mod capacity",
    "if size / capacity > max_load: rehash every entry into a table twice as large",
    "get: follow the same path as insert until the key or an empty slot",
    "delete (probing): leave a tombstone so later probes keep going",
]


def stable_hash(key: Hashable) -> int:
    """Deterministic hash (Python's str hash is salted per process).

    FNV-1a over the repr keeps results reproducible across runs, which the
    lab and the benchmarks depend on.
    """
    if isinstance(key, int):
        return key & 0xFFFFFFFFFFFFFFFF
    h = 0xCBF29CE484222325
    for byte in repr(key).encode():
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


class ChainedHashTable:
    """Separate chaining. Each bucket is a Python list of [key, value] pairs."""

    def __init__(self, capacity: int = 8, max_load: float = 0.75, tracer: Tracer = NULL_TRACER) -> None:
        self._buckets: list[list[list[Any]]] = [[] for _ in range(max(1, capacity))]
        self._size = 0
        self.max_load = max_load
        self.tracer = tracer

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    @property
    def load_factor(self) -> float:
        return self._size / self.capacity

    def _index(self, key: Hashable) -> int:
        self.tracer.count("hashes")
        return stable_hash(key) % self.capacity

    def put(self, key: Hashable, value: Any) -> None:
        i = self._index(key)
        bucket = self._buckets[i]
        for pair in bucket:
            self.tracer.count("probes")
            if pair[0] == key:
                pair[1] = value
                self.tracer.emit(
                    "update",
                    f"Key {key!r} found in bucket {i}; value updated.",
                    line=1,
                    state=lambda: self.snapshot(active=i, key=key),
                )
                return
        if bucket:
            self.tracer.count("collisions")
        bucket.append([key, value])
        self._size += 1
        self.tracer.emit(
            "insert",
            f"hash({key!r}) mod {self.capacity} = {i}; appended to bucket {i}" + (" (collision)." if len(bucket) > 1 else "."),
            line=1,
            state=lambda: self.snapshot(active=i, key=key),
        )
        if self.load_factor > self.max_load:
            self._resize(self.capacity * 2)

    def get(self, key: Hashable, default: Any = None) -> Any:
        i = self._index(key)
        for pair in self._buckets[i]:
            self.tracer.count("probes")
            if pair[0] == key:
                self.tracer.emit(
                    "found", f"Key {key!r} found in bucket {i}.", line=4, state=lambda: self.snapshot(active=i, key=key)
                )
                return pair[1]
        self.tracer.emit("missing", f"Key {key!r} is not in bucket {i}.", line=4, state=lambda: self.snapshot(active=i, key=key))
        return default

    def __contains__(self, key: Hashable) -> bool:
        sentinel = object()
        return self.get(key, sentinel) is not sentinel

    def delete(self, key: Hashable) -> bool:
        i = self._index(key)
        bucket = self._buckets[i]
        for idx, pair in enumerate(bucket):
            self.tracer.count("probes")
            if pair[0] == key:
                bucket.pop(idx)
                self._size -= 1
                self.tracer.emit(
                    "delete", f"Removed {key!r} from bucket {i}.", line=1, state=lambda: self.snapshot(active=i, key=key)
                )
                return True
        return False

    def _resize(self, new_capacity: int) -> None:
        old = self._buckets
        self._buckets = [[] for _ in range(new_capacity)]
        self._size = 0
        self.tracer.count("rehashes")
        for bucket in old:
            for key, value in bucket:
                i = stable_hash(key) % new_capacity
                self._buckets[i].append([key, value])
                self._size += 1
        self.tracer.emit(
            "rehash", f"Load factor exceeded {self.max_load}; rehashed into {new_capacity} buckets.", line=3, state=self.snapshot
        )

    def items(self) -> Iterator[tuple[Hashable, Any]]:
        for bucket in self._buckets:
            yield from ((key, value) for key, value in bucket)

    def keys(self) -> Iterator[Hashable]:
        for key, _ in self.items():
            yield key

    def chain_lengths(self) -> list[int]:
        return [len(b) for b in self._buckets]

    def snapshot(self, active: int | None = None, key: Hashable | None = None) -> dict:
        return {
            "mode": "chaining",
            "buckets": [[str(k) for k, _ in b] for b in self._buckets],
            "active": active,
            "key": None if key is None else str(key),
            "size": self._size,
            "capacity": self.capacity,
        }


_EMPTY = object()
_TOMBSTONE = object()


class LinearProbingHashTable:
    """Open addressing with linear probing and tombstones for deletion."""

    def __init__(self, capacity: int = 8, max_load: float = 0.5, tracer: Tracer = NULL_TRACER) -> None:
        self._keys: list[Any] = [_EMPTY] * max(2, capacity)
        self._values: list[Any] = [None] * max(2, capacity)
        self._size = 0
        self._used = 0  # live entries plus tombstones
        self.max_load = max_load
        self.tracer = tracer

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._keys)

    @property
    def load_factor(self) -> float:
        return self._size / self.capacity

    def _start(self, key: Hashable) -> int:
        self.tracer.count("hashes")
        return stable_hash(key) % self.capacity

    def put(self, key: Hashable, value: Any) -> None:
        if (self._used + 1) / self.capacity > self.max_load:
            self._resize(self.capacity * 2)
        i = self._start(key)
        first_tombstone = None
        path = []
        while True:
            self.tracer.count("probes")
            path.append(i)
            slot = self._keys[i]
            if slot is _EMPTY:
                target = first_tombstone if first_tombstone is not None else i
                if first_tombstone is None:
                    self._used += 1
                self._keys[target] = key
                self._values[target] = value
                self._size += 1
                if len(path) > 1:
                    self.tracer.count("collisions")
                self.tracer.emit(
                    "insert",
                    f"hash({key!r}) starts at slot {path[0]}; placed in slot {target} after {len(path)} probe(s).",
                    line=2,
                    state=lambda: self.snapshot(active=target, path=path, key=key),
                )
                return
            if slot is _TOMBSTONE:
                if first_tombstone is None:
                    first_tombstone = i
            elif slot == key:
                self._values[i] = value
                self.tracer.emit(
                    "update",
                    f"Key {key!r} found in slot {i}; value updated.",
                    line=2,
                    state=lambda: self.snapshot(active=i, path=path, key=key),
                )
                return
            i = (i + 1) % self.capacity

    def _find_slot(self, key: Hashable) -> tuple[int | None, list[int]]:
        i = self._start(key)
        path = []
        for _ in range(self.capacity):
            self.tracer.count("probes")
            path.append(i)
            slot = self._keys[i]
            if slot is _EMPTY:
                return None, path
            if slot is not _TOMBSTONE and slot == key:
                return i, path
            i = (i + 1) % self.capacity
        return None, path

    def get(self, key: Hashable, default: Any = None) -> Any:
        i, path = self._find_slot(key)
        self.tracer.emit(
            "found" if i is not None else "missing",
            f"Key {key!r} "
            + (f"found in slot {i}." if i is not None else "is not in the table.")
            + f" Probed {len(path)} slot(s).",
            line=4,
            state=lambda: self.snapshot(active=i, path=path, key=key),
        )
        return self._values[i] if i is not None else default

    def __contains__(self, key: Hashable) -> bool:
        return self._find_slot(key)[0] is not None

    def delete(self, key: Hashable) -> bool:
        i, path = self._find_slot(key)
        if i is None:
            return False
        self._keys[i] = _TOMBSTONE
        self._values[i] = None
        self._size -= 1
        self.tracer.emit(
            "delete",
            f"Slot {i} becomes a tombstone so later probes continue past it.",
            line=5,
            state=lambda: self.snapshot(active=i, path=path, key=key),
        )
        return True

    def _resize(self, new_capacity: int) -> None:
        old = [(k, v) for k, v in zip(self._keys, self._values, strict=True) if k is not _EMPTY and k is not _TOMBSTONE]
        self._keys = [_EMPTY] * new_capacity
        self._values = [None] * new_capacity
        self._size = 0
        self._used = 0
        self.tracer.count("rehashes")
        for k, v in old:
            i = stable_hash(k) % new_capacity
            while self._keys[i] is not _EMPTY:
                i = (i + 1) % new_capacity
            self._keys[i] = k
            self._values[i] = v
            self._size += 1
            self._used += 1
        self.tracer.emit(
            "rehash",
            f"Load factor would exceed {self.max_load}; rehashed into {new_capacity} slots.",
            line=3,
            state=self.snapshot,
        )

    def items(self) -> Iterator[tuple[Hashable, Any]]:
        for k, v in zip(self._keys, self._values, strict=True):
            if k is not _EMPTY and k is not _TOMBSTONE:
                yield k, v

    def snapshot(self, active: int | None = None, path: list[int] | None = None, key: Hashable | None = None) -> dict:
        def label(k: Any) -> str | None:
            if k is _EMPTY:
                return None
            if k is _TOMBSTONE:
                return "†"
            return str(k)

        return {
            "mode": "probing",
            "slots": [label(k) for k in self._keys],
            "active": active,
            "path": list(path or []),
            "key": None if key is None else str(key),
            "size": self._size,
            "capacity": self.capacity,
        }
