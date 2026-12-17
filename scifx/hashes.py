# -*- coding: utf-8 -*-
"""Fingerprints and the seal. See docs/SPEC.md, sections 2.1 and 3.3.

    fingerprint(obj)       -> "sha256:<hex>" of the canonical form of a JSON value
    fingerprint_bytes(b)   -> "sha256:<hex>" of bytes as stored
    seal(record, at=None)  -> the record with a fresh seal; every other member kept as it was
    check_seal(record)     -> ("ok" | "none" | "broken" | "unchecked", a sentence)

The seal rule, in one line: take `seal` out, hash the canonical form of what is left,
put the seal back.

ASCII only.
"""
import hashlib
import re
import time

from .ledger import canonical

SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
NAMED_RE = re.compile(r"^([a-z0-9][a-z0-9-]*):(\S+)$")


def fingerprint_bytes(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


def fingerprint(obj):
    return fingerprint_bytes(canonical(obj))


def algorithm(value):
    """The algorithm a fingerprint names, or None when it names none."""
    m = NAMED_RE.match(value) if isinstance(value, str) else None
    return m.group(1) if m else None


def _unsealed(record):
    return {k: v for k, v in record.items() if k != "seal"}


def seal(record, at=None):
    """A copy of `record` with a fresh seal. Every member, understood or not, is kept
    unchanged and in its place; the seal goes last."""
    out = _unsealed(record)
    out["seal"] = {"hash": fingerprint(out),
                   "at": at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    return out


def check_seal(record):
    s = record.get("seal")
    if s is None:
        return "none", "no seal"
    h = s.get("hash") if isinstance(s, dict) else None
    alg = algorithm(h)
    if alg is None:
        return "broken", "the seal's hash names no algorithm"
    if alg != "sha256":
        return "unchecked", "the seal uses %r, which this checker does not know: kept, not checked" % alg
    if not SHA256_RE.match(h):
        return "broken", "the seal's hash is not a full sha256 fingerprint"
    if fingerprint(_unsealed(record)) != h:
        return "broken", "the record does not match its seal: it changed after it was sealed"
    return "ok", "the record matches its seal"
