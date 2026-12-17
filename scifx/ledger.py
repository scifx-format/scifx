# -*- coding: utf-8 -*-
"""The ledger: one append-only NDJSON file, hash-chained.

An entry's `hash` is "sha256:<hex>" of its canonical bytes with `hash` taken
out, and each entry's `prev` is the previous entry's `hash` (null on seq 1).
Altering or deleting any line breaks every link after it, and verify() names
the index.

Tamper-EVIDENT, not tamper-proof, and not signed. Say "recorded".
"""

import contextlib
import hashlib
import json
import os
import threading
import time

_lock = threading.Lock()
LOCK_WAIT_S = 30


def canonical(obj):
    """Sorted keys, no insignificant whitespace, UTF-8. See SPEC section 4.1 and the
    limits in section 11: numbers and non-ASCII keys are not yet portable.
    NaN and Infinity are refused: JSON has no such numbers."""
    try:
        s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False)
    except ValueError:
        raise ValueError("NaN and Infinity have no canonical form: JSON has no such numbers")
    return s.encode("utf-8")


def digest(entry):
    e = {k: v for k, v in entry.items() if k != "hash"}
    return "sha256:" + hashlib.sha256(canonical(e)).hexdigest()


def now_z():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@contextlib.contextmanager
def _file_lock(path):
    """Serialise appends across processes too (an importer may write while a server runs)."""
    fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o644)
    try:
        give_up = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, 0)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > give_up:
                    raise TimeoutError("the ledger is locked by another writer")
                time.sleep(0.02)
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, 0)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def read(path):
    """Every entry, in order. A missing file is an empty ledger."""
    try:
        with open(path, "rb") as f:
            buf = f.read()
    except FileNotFoundError:
        return []
    return [json.loads(line) for line in buf.split(b"\n") if line.strip()]


def append_many(path, entries):
    """Append entries in order under one lock; fills seq, prev, hash and a
    missing recorded_at. Returns the stored entries."""
    with _lock:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with _file_lock(path):
            rows = read(path)
            last = rows[-1] if rows else None
            out = []
            for entry in entries:
                e = dict(entry)
                e.setdefault("recorded_at", now_z())
                e["seq"] = (last["seq"] + 1) if last else 1
                e["prev"] = last["hash"] if last else None
                e.pop("hash", None)
                e["hash"] = digest(e)
                out.append(e)
                last = e
            if out:
                with open(path, "a", encoding="utf-8", newline="\n") as f:
                    f.write("".join(json.dumps(e, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n" for e in out))
                    f.flush()
                    os.fsync(f.fileno())
            return out


def append(path, entry):
    return append_many(path, [entry])[0]


def verify(path):
    rows = read(path)
    prev = None
    for i, e in enumerate(rows):
        n = i + 1
        if e.get("seq") != n:
            return {"ok": False, "entries": len(rows), "broken_at": n, "why": "seq is %r, expected %d -- a gap or a reorder" % (e.get("seq"), n)}
        if e.get("prev") != prev:
            return {"ok": False, "entries": len(rows), "broken_at": n, "why": "prev does not match entry %d's hash -- an earlier line was edited or removed" % (n - 1)}
        try:
            mine = digest(e)
        except ValueError as x:
            return {"ok": False, "entries": len(rows), "broken_at": n, "why": str(x)}
        if mine != e.get("hash"):
            return {"ok": False, "entries": len(rows), "broken_at": n, "why": "this line's content does not match its own hash -- it was edited"}
        prev = e["hash"]
    return {"ok": True, "entries": len(rows), "head": prev}
