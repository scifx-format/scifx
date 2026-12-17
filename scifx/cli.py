# -*- coding: utf-8 -*-
"""The `scifx` command.

Deliberately small.

    scifx check .                  every record below here
    scifx check chair.scifx        one file
    scifx check --strict .         warnings count as failures
    scifx show chair.scifx         what is in it, and how it is known
    scifx seal chair.scifx         write its seal, keeping every other member as it is
    scifx key new <folder>         a new authority: first key, recovery key, key events
    scifx key show <folder>        check a key folder and print its authority
    scifx alias sign <folder> <domain>   the statement for https://<domain>/.well-known/scifx
    scifx alias check <file> <domain>    check one

`check` also gives a light shape check to plain .json files in any folder
named `defs/`, if you keep your type definitions in one. That is optional.

Exit codes: 0 clean, 1 problems found, 2 nothing to check.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from typing import List, Tuple

from . import __version__
from .validate import Finding, validate_path

RECORD_SUFFIXES = (".scifx",)


def _looks_checkable(path: str) -> bool:
    base = os.path.basename(path)
    if base.endswith(RECORD_SUFFIXES):
        return True
    # optional: type definitions kept in a folder named defs/, as plain .json
    parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
    return parent == "defs" and base.endswith(".json")


def _gather(target: str) -> List[str]:
    if os.path.isfile(target):
        return [target]
    out: List[str] = []
    for dp, dn, fn in os.walk(target):
        dn[:] = [d for d in dn
                 if d not in ("node_modules", "dist", "__pycache__",
                              "history", "captures", ".git", ".astro")]
        for f in sorted(fn):
            p = os.path.join(dp, f)
            if _looks_checkable(p):
                out.append(p)
    return out


def cmd_check(args: argparse.Namespace) -> int:
    files = _gather(args.target)
    if not files:
        print("nothing to check under %s" % args.target)
        return 2

    root = os.path.abspath(args.target if os.path.isdir(args.target) else ".")
    n_err = n_warn = n_clean = 0

    for p in files:
        findings: List[Finding] = validate_path(p)
        errs = [f for f in findings if f.level == "error"]
        warns = [f for f in findings if f.level == "warn"]
        rel = os.path.relpath(p, root).replace(os.sep, "/")

        if not findings:
            n_clean += 1
            if not args.quiet:
                print("ok    %s" % rel)
            continue

        n_err += len(errs)
        n_warn += len(warns)
        print("%-5s %s" % ("FAIL" if errs else "warn", rel))
        for f in errs + (warns if not args.errors_only else []):
            print("        %s" % f)

    print()
    print("%d file(s) · %d clean · %d error(s) · %d warning(s)"
          % (len(files), n_clean, n_err, n_warn))

    if n_err:
        return 1
    if n_warn and args.strict:
        return 1
    return 0


def cmd_seal(args: argparse.Namespace) -> int:
    from .hashes import seal
    try:
        with open(args.path, "r", encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError) as e:
        print("cannot read %s: %s" % (args.path, e))
        return 2
    if not isinstance(rec, dict):
        print("%s is not a record" % args.path)
        return 1
    out = seal(rec)
    with open(args.path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(out["seal"]["hash"])
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    try:
        with open(args.path, "r", encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError) as e:
        print("cannot read %s: %s" % (args.path, e))
        return 2

    name = rec.get("name") or "(unnamed)"
    ident = rec.get("id") or "(no identifier)"
    print("%s" % name)
    print("%s" % ident)
    print("scifx %s · %s" % (rec.get("scifx", "?"),
                             rec.get("profile", "no profile")))
    print()

    # count how each fact is known -- the thing this format is actually for
    counts = {"declared": 0, "derived": 0, "measured": 0, "witnessed": 0}
    other = 0

    def walk(n, root=False):
        nonlocal other
        if isinstance(n, dict):
            # A record's own `kind` says what SORT of record it is -- "example",
            # "file". Only a nested `kind` is epistemic. Counting the root one
            # made a clean record report an unknown kind it did not have.
            k = None if root else n.get("kind")
            if isinstance(k, str):
                if k in counts:
                    counts[k] += 1
                else:
                    other += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(rec, root=True)
    total = sum(counts.values()) + other
    if not total:
        print("no fact in this record says how it is known.")
        return 0

    print("how %d fact(s) are known" % total)
    for k in ("witnessed", "measured", "derived", "declared"):
        if counts[k]:
            bar = "#" * min(counts[k], 40)
            print("  %-10s %3d  %s" % (k, counts[k], bar))
    if other:
        print("  %-10s %3d  (not one of the four)" % ("unknown", other))

    if not counts["measured"] and not counts["witnessed"]:
        print()
        print("nothing here has been checked against the real thing.")
    return 0


README_KEYS = """This folder holds the keys of one scifx authority:

    %(authority)s

Every id this authority issues begins scifx://%(authority)s/ and will for as long
as the ids exist. The authority is derived from the first key and never changes,
even when the key does.

  current-key.pem    the key in force. It signs key events and alias statements.
                     Keep it where you work; anyone holding it can sign as you.
  recovery-key.pem   the NEXT key. key-events.json commits to its hash, so whoever
                     holds it can take over if the current key is lost or stolen.
                     KEEP IT OFFLINE, IN TWO PLACES (for example two USB drives kept
                     apart), and then delete it from this folder.
                     It is the only way back.
  key-events.json    the key event log. Public: publish it beside your records.

Neither .pem file is encrypted. Nothing here is sent anywhere.
"""


def _write_private(path: str, key) -> None:
    from cryptography.hazmat.primitives import serialization as s
    pem = key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(pem)


def _read_private(path: str):
    from cryptography.hazmat.primitives import serialization as s
    with open(path, "rb") as fh:
        return s.load_pem_private_key(fh.read(), password=None)


def _key_new_refused(msg: str) -> int:
    print(msg, file=sys.stderr)
    return 2


def _first_missing(folder: str) -> str:
    """The outermost folder on the way to `folder` that does not exist yet."""
    path, missing = os.path.abspath(folder), None
    while not os.path.exists(path):
        missing = path
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    return missing


def cmd_key_new(args: argparse.Namespace) -> int:
    folder = args.folder
    try:
        if os.path.exists(folder) and not os.path.isdir(folder):
            return _key_new_refused("%s is a file, not a folder. Give a new folder name; "
                                    "nothing was written." % folder)
        if os.path.isdir(folder) and os.listdir(folder):
            return _key_new_refused("%s already has files in it. Give a new folder name; "
                                    "nothing was written." % folder)
    except OSError as e:
        return _key_new_refused("Can't read %s: %s. Nothing was written."
                                % (folder, _why(e)))
    try:
        from . import keys
        first, recovery = keys.new_key(), keys.new_key()
    except ImportError:
        return _key_new_refused("scifx key needs the cryptography package. Install it with "
                                "`pip install cryptography`; nothing was written.")
    events = [keys.inception(first, keys.pub_of(recovery))]
    state = keys.verify_log(events)

    made = _first_missing(folder)
    written = []
    try:
        os.makedirs(folder, exist_ok=True)
        for name, key in (("current-key.pem", first), ("recovery-key.pem", recovery)):
            written.append(os.path.join(folder, name))
            _write_private(written[-1], key)
        written.append(os.path.join(folder, "key-events.json"))
        with open(written[-1], "x", encoding="utf-8", newline="\n") as fh:
            json.dump(events, fh, indent=2)
            fh.write("\n")
        written.append(os.path.join(folder, "README.txt"))
        with open(written[-1], "x", encoding="utf-8", newline="\n") as fh:
            fh.write(README_KEYS % {"authority": state.authority})
    except OSError as e:
        _undo(written, made)
        return _key_new_refused("Can't write to %s: %s. Nothing was written."
                                % (folder, _why(e)))
    print(state.authority)
    print()
    print("Written to %s. Move recovery-key.pem offline, to two places, now." % folder)
    return 0


def _why(e: OSError) -> str:
    import errno
    if isinstance(e, PermissionError):
        return "permission denied"
    if e.errno == errno.ENOSPC:
        return "the disk is full"
    return (e.strerror or str(e)).rstrip(".").lower()


def _undo(written: List[str], made) -> None:
    """Remove what this run created, and nothing else."""
    for path in written:
        try:
            os.remove(path)
        except OSError:
            pass
    if made:
        try:
            shutil.rmtree(made)
        except OSError:
            pass


def _load_folder(folder: str):
    from . import keys
    with open(os.path.join(folder, "key-events.json"), encoding="utf-8") as fh:
        events = json.load(fh)
    return events, keys.verify_log(events)


def cmd_key_show(args: argparse.Namespace) -> int:
    from . import keys
    try:
        events, state = _load_folder(args.folder)
    except (OSError, ValueError) as e:
        print("cannot use %s: %s" % (args.folder, e))
        return 1
    print(state.authority)
    print("%d key event(s); key in force %s" % (state.n + 1, keys.kid_of(state.pub)))
    cur = os.path.join(args.folder, "current-key.pem")
    if os.path.isfile(cur):
        ok = keys.pub_of(_read_private(cur)) == state.pub
        print("current-key.pem   %s" % ("is the key in force" if ok else "is NOT the key in force"))
    rec = os.path.join(args.folder, "recovery-key.pem")
    if os.path.isfile(rec):
        ok = keys.digest(keys.pub_of(_read_private(rec))) == state.next
        print("recovery-key.pem  %s" % ("is the committed next key. Move it offline."
                                        if ok else "is NOT the committed next key"))
    else:
        print("recovery-key.pem  not here (kept offline, as it should be)")
    return 0


def cmd_alias_sign(args: argparse.Namespace) -> int:
    from . import keys
    try:
        events, _ = _load_folder(args.folder)
        st = keys.sign_alias(_read_private(os.path.join(args.folder, "current-key.pem")),
                             events, args.domain)
    except (OSError, ValueError) as e:
        print("cannot sign: %s" % e, file=sys.stderr)
        return 1
    out = json.dumps(st, indent=2) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out)
    else:
        sys.stdout.write(out)
    return 0


def cmd_alias_check(args: argparse.Namespace) -> int:
    from . import keys
    try:
        with open(args.file, encoding="utf-8") as fh:
            a = keys.verify_alias(json.load(fh), args.domain)
    except (OSError, ValueError) as e:
        print("not a valid alias for %s: %s" % (args.domain, e))
        return 1
    print("%s is %s" % (args.domain, a))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="scifx",
        description="Say what a thing is, and how you know.")
    ap.add_argument("--version", action="version",
                    version="scifx %s" % __version__)
    sub = ap.add_subparsers(dest="cmd")

    c = sub.add_parser("check", help="validate records (and a defs/ folder of definitions, if you have one)")
    c.add_argument("target", nargs="?", default=".",
                   help="a file, or a directory to walk (default: .)")
    c.add_argument("--strict", action="store_true",
                   help="warnings fail too")
    c.add_argument("--errors-only", action="store_true",
                   help="do not print warnings")
    c.add_argument("-q", "--quiet", action="store_true",
                   help="only print files with something to say")
    c.set_defaults(fn=cmd_check)

    s = sub.add_parser("show", help="what is in a record, and how it is known")
    s.add_argument("path")
    s.set_defaults(fn=cmd_show)

    se = sub.add_parser("seal", help="write a record's seal, keeping every other member as it is")
    se.add_argument("path")
    se.set_defaults(fn=cmd_seal)

    k = sub.add_parser("key", help="an authority's keys").add_subparsers(dest="keycmd")
    kn = k.add_parser("new", help="make a new authority's keys in an empty folder")
    kn.add_argument("folder")
    kn.set_defaults(fn=cmd_key_new)
    ks = k.add_parser("show", help="check a key folder and print its authority")
    ks.add_argument("folder")
    ks.set_defaults(fn=cmd_key_show)

    a = sub.add_parser("alias", help="a domain that points at an authority").add_subparsers(dest="aliascmd")
    asg = a.add_parser("sign", help="write the statement for https://<domain>/.well-known/scifx")
    asg.add_argument("folder")
    asg.add_argument("domain")
    asg.add_argument("-o", "--output", help="write here instead of to the screen")
    asg.set_defaults(fn=cmd_alias_sign)
    ack = a.add_parser("check", help="check an alias statement against the domain it came from")
    ack.add_argument("file")
    ack.add_argument("domain")
    ack.set_defaults(fn=cmd_alias_check)

    args = ap.parse_args(argv)
    if not getattr(args, "fn", None):
        ap.print_help()
        return 2
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
