# -*- coding: utf-8 -*-
"""Identifiers, in one place.

    scifx://<authority>/<path>[#<fragment>]     absolute
    scifx:/<path>[#<fragment>]                  authority-relative: the authority
                                                comes from the record it is in

A definition is `scifx://<authority>/defs/<name>@<major>.<minor>.<patch>`. The
`defs/` segment is what marks a definition; an instance never has it. See
docs/SPEC.md, section 5.

ASCII only.
"""
import re

ABS = "scifx://"
REL = "scifx:/"

ABSOLUTE_RE = re.compile(r"^scifx://[a-z2-7]{32}(/[^\s#]*)?(#[^\s]+)?$")
RELATIVE_RE = re.compile(r"^scifx:/[^\s]*$")
DEFINITION_RE = re.compile(r"^scifx://[a-z2-7]{32}/defs/[^\s/#@]+@[0-9]+\.[0-9]+\.[0-9]+$")


def is_absolute(s):
    return isinstance(s, str) and bool(ABSOLUTE_RE.match(s))


def is_reference(s):
    """Absolute, or authority-relative."""
    return is_absolute(s) or (isinstance(s, str) and not s.startswith(ABS)
                              and bool(RELATIVE_RE.match(s)))


def is_definition(s):
    return isinstance(s, str) and bool(DEFINITION_RE.match(s))


def parse(s):
    """(authority or None, path, fragment). None for anything that is not a
    well-formed scifx identifier, rather than a guess."""
    if not is_reference(s):
        return None
    if s.startswith(ABS):
        auth, _, p = s[len(ABS):].partition("/")
    else:
        auth, p = None, s[len(REL):]
    p, _, frag = p.partition("#")
    return auth, p.strip("/"), frag


def absolute(s, authority):
    """`scifx:/x` -> `scifx://<authority>/x`. Absolute comes back unchanged; anything
    that is not a scifx identifier is None."""
    t = parse(s)
    if t is None:
        return None
    if t[0] is not None or not authority:
        return s
    return "%s%s/%s" % (ABS, authority, s[len(REL):])


def relative(s, authority):
    """`scifx://<authority>/x` -> `scifx:/x`. Another authority's id is None: not
    ours to shorten."""
    t = parse(s)
    if t is None:
        return None
    if t[0] is None:
        return s
    if t[0] != authority:
        return None
    return REL + s[len(ABS) + len(t[0]) + 1:]
