# -*- coding: utf-8 -*-
"""Open the files a record points at, and compare them with their fingerprints.

    files(record)              -> every file the record points at by path, in order
    verify(record, folder)     -> one Result per file: ok, CHANGED, missing, ...

`scifx check` tests a record's shape and never opens another file. This does the
other half: it reads each file a record names by path (a projection's `path`, a
reference's `at`), hashes it, and says whether it is still the file the record
describes. It says that a file changed, never what changed.

Paths are relative to the record's folder and may not leave it. Nothing here
goes to the network.

ASCII only.
"""
import hashlib
import json
import ntpath
import os
import posixpath

from .hashes import SHA256_RE, algorithm, fingerprint

OK = "ok"
CHANGED = "CHANGED"
MISSING = "missing"
PENDING = "pending"          # a projection not built yet: no file, no fingerprint
UNCHECKED = "unchecked"      # an algorithm this checker does not know, or no fingerprint
REFUSED = "refused"          # the path leaves the record's folder
UNREADABLE = "unreadable"

FAILURES = (CHANGED, MISSING, REFUSED, UNREADABLE)


class Result:
    __slots__ = ("state", "path", "where", "recorded", "found", "why")

    def __init__(self, state, path, where, recorded=None, found=None, why=""):
        self.state = state          # one of the constants above
        self.path = path            # as written in the record
        self.where = where          # JSON pointer to the entry in the record
        self.recorded = recorded    # the fingerprint the record holds
        self.found = found          # the fingerprint of the file as it is now
        self.why = why

    def __repr__(self):
        return "Result(%r, %r)" % (self.state, self.path)


def _reject_nan(name):
    raise ValueError("%s is not JSON" % name)


def files(record):
    """Every file `record` points at by path, as (where, path, hash, hash_of, pending).

    Two places hold a path: each entry of `description.projections` (`path`) and
    every slot reference anywhere in the record (`at`). A reference without `at`
    points at no file and is left out.
    """
    out = []

    def walk(node, where):
        if isinstance(node, dict):
            if "ref" in node and isinstance(node.get("at"), str):
                out.append((where, node["at"], node.get("hash"),
                            node.get("hash_of", "bytes"), False))
            for k, v in node.items():
                here = where + "/" + str(k)
                if here == "/description/projections" and isinstance(v, dict):
                    for name, p in v.items():
                        if isinstance(p, dict) and isinstance(p.get("path"), str):
                            pending = p.get("status") == "pending" or p.get("hash") is None
                            out.append((here + "/" + str(name), p["path"], p.get("hash"),
                                        "bytes", pending))
                walk(v, here)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, where + "/" + str(i))

    for word in ("identity", "description", "permissions", "history"):
        if word in record:
            walk(record[word], "/" + word)
    return out


def escapes(path):
    """A sentence if `path` is absolute or climbs out of its folder, else ''."""
    if not path:
        return "the path is empty"
    if (posixpath.isabs(path) or ntpath.isabs(path) or ntpath.splitdrive(path)[0]
            or path.startswith(("/", "\\"))):
        return "an absolute path; a record's paths are relative to its folder"
    if ".." in path.replace("\\", "/").split("/"):
        return "the path leaves the record's folder (..)"
    return ""


def _inside(folder, path):
    """True if `path`, links followed, is inside `folder`."""
    root = os.path.realpath(folder)
    real = os.path.realpath(path)
    try:
        return os.path.commonpath([root, real]) == root
    except ValueError:              # another drive
        return False


def _hash_file(path, hash_of):
    if hash_of == "canonical":
        with open(path, "r", encoding="utf-8") as fh:
            return fingerprint(json.load(fh, parse_constant=_reject_nan))
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def verify(record, folder):
    """Compare every file `record` points at with its fingerprint. `folder` is the
    record's own folder: every path is read relative to it, and must stay inside it."""
    results = []
    for where, path, recorded, hash_of, pending in files(record):
        bad = escapes(path)
        if bad:
            results.append(Result(REFUSED, path, where, recorded, why=bad))
            continue
        full = os.path.join(folder, *path.replace("\\", "/").split("/"))
        if pending and not os.path.exists(full):
            results.append(Result(PENDING, path, where, why="not built yet"))
            continue
        if not _inside(folder, full):
            results.append(Result(REFUSED, path, where, recorded,
                                  why="the path leads out of the record's folder through a link"))
            continue
        if not os.path.isfile(full):
            results.append(Result(MISSING, path, where, recorded,
                                  why="no such file" if not os.path.exists(full) else "not a file"))
            continue
        if not isinstance(recorded, str):
            results.append(Result(UNCHECKED, path, where, why="the record holds no fingerprint for it"))
            continue
        alg = algorithm(recorded)
        if alg != "sha256" or not SHA256_RE.match(recorded):
            why = ("%r is an algorithm this checker does not know" % alg if alg and alg != "sha256"
                   else "the record's fingerprint is not a full sha256 value")
            results.append(Result(UNCHECKED, path, where, recorded, why=why))
            continue
        if hash_of not in ("bytes", "canonical"):
            results.append(Result(UNCHECKED, path, where, recorded,
                                  why="hash_of is %r, not bytes or canonical" % hash_of))
            continue
        try:
            found = _hash_file(full, hash_of)
        except (OSError, ValueError) as e:
            results.append(Result(UNREADABLE, path, where, recorded, why=str(e)))
            continue
        results.append(Result(OK if found == recorded else CHANGED, path, where,
                              recorded, found))
    return results
