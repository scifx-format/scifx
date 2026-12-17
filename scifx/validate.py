# -*- coding: utf-8 -*-
"""Validate records and definitions.

WHY THIS EXISTS
---------------
A schema nobody executes is a schema nobody reads past the `required` list.
This runs the schemas the format ships, and it is the thing every other tool
sits on. A toolset whose validator does not work is worse than no toolset.

WHAT IT CHECKS
--------------
1. A record against the format's schema (structural). A grants file, one
   whose `profile` is the grant definition, against the grant schema.
2. Beyond the schema: things a JSON Schema cannot say -- that every fact
   carrying a `kind` uses one of the four values, that every `hash` names
   its algorithm and a `sha256:` one is a full fingerprint, that the seal
   matches the record, that a `scifx:` identifier anywhere in the record is
   well formed.
3. A record written for a newer version of the format is reported as newer,
   and not checked against this version's schema.
4. Optionally, if you keep a folder named `defs/` of type definitions, a
   light shape check on each one. The format publishes no schema for
   definitions yet, so this is advisory.

WHAT IT DOES NOT CHECK
----------------------
That anything is TRUE. A record can be perfectly valid and completely wrong.
Validation is about shape, never about the world.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Iterable, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMAS = os.path.join(HERE, "schemas")

from .ids import is_definition, is_reference
from .hashes import SHA256_RE, algorithm, check_seal

KINDS = ("declared", "derived", "measured", "witnessed")
GRANT_DEF = "scifx://i56xde6mhrzwdfwsdv5a4acsazu45tpx/defs/access.grant@1.0.0"
RECORD_SCHEMA = os.path.join(SCHEMAS, "scifx-0.1.schema.json")
GRANT_SCHEMA = os.path.join(SCHEMAS, "scifx-grant-0.1.schema.json")
VERSION = (0, 1)
VERSION_RE = re.compile(r"^([0-9]+)\.([0-9]+)$")


class Finding:
    """One problem, with a path a person can go and look at."""

    __slots__ = ("level", "where", "message")

    def __init__(self, level: str, where: str, message: str):
        self.level = level          # "error" | "warn"
        self.where = where or "(root)"
        self.message = message

    def __str__(self) -> str:
        return "%-5s %-34s %s" % (self.level, self.where[:34], self.message)


def _reject_nan(name: str) -> Any:
    raise ValueError("%s is not JSON" % name)


def _load(path: str) -> Any:
    # Python's json reads NaN and Infinity; JSON has no such numbers, and they have
    # no canonical form to seal (SPEC section 11).
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh, parse_constant=_reject_nan)


def _is_grants(record: Dict[str, Any]) -> bool:
    """A grants file names the grant definition as its profile."""
    return record.get("profile") == GRANT_DEF


# --------------------------------------------------------------------------
#  beyond the schema
# --------------------------------------------------------------------------
def _walk(node: Any, path: str = "") -> Iterable[Tuple[str, Any]]:
    yield path, node
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk(v, path + "/" + str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, path + "/" + str(i))


def semantic_checks(record: Dict[str, Any], facts: bool = True) -> List[Finding]:
    """The rules a JSON Schema cannot express, or expresses only locally.

    Deliberately few. Every one of these has to be a rule somebody would
    actually want enforced, or it is noise that trains people to ignore
    output. `facts=False` skips the two rules about facts (`kind`, a value
    with no kind): a grants file holds grants, not facts, and its `kind`
    members mean something else.
    """
    out: List[Finding] = []

    for path, node in _walk(record):
        if isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, str) and v.startswith("scifx:") and not is_reference(v):
                    out.append(Finding("error", "%s/%d" % (path, i),
                                       "not a well-formed scifx identifier"))
            continue
        if not isinstance(node, dict):
            continue

        # THE CLOSED VOCABULARY -- but only where it means what we think.
        #
        # `kind` is overloaded in this format. At a record's root it says what
        # sort of record this is (`"example"`). Nested on a fact it says how
        # the fact is known. Same key, two vocabularies, so the epistemic
        # four are enforced only below the root.
        k = node.get("kind")
        if facts and isinstance(k, str) and path != "" and k not in KINDS:
            out.append(Finding("error", path + "/kind",
                               "%r is not one of %s" % (k, ", ".join(KINDS))))

        # a hash that is not a hash is worse than no hash: it looks checked
        v = node.get("hash")
        if isinstance(v, str):
            alg = algorithm(v)
            if alg is None:
                out.append(Finding("error", path + "/hash",
                                   "a hash names its algorithm: sha256:<64 hex>"))
            elif alg == "sha256" and not SHA256_RE.match(v):
                out.append(Finding("error", path + "/hash",
                                   "not a full sha256 fingerprint"))
            elif alg != "sha256":
                out.append(Finding("warn", path + "/hash",
                                   "%r is an algorithm this checker does not know: kept, not checked" % alg))

        # identifiers: anything that starts like one must be one
        for field, v in node.items():
            if not isinstance(v, str) or not v.startswith("scifx:"):
                continue
            if field in ("def", "profile"):
                if not is_definition(v):
                    out.append(Finding("error", path + "/" + field,
                                       "not a definition id (scifx://<authority>/defs/<name>@x.y.z)"))
            elif not is_reference(v):
                out.append(Finding("error", path + "/" + field,
                                   "not a well-formed scifx identifier"))

        # a value with no kind is a value nobody can weigh. A warning, not an
        # error -- the shorthand for undisputed facts does not exist yet.
        if facts and "value" in node and "kind" not in node and len(node) > 1:
            out.append(Finding("warn", path,
                               "a value with no `kind` -- how is it known?"))

    return out


# --------------------------------------------------------------------------
#  records
# --------------------------------------------------------------------------
def validate_record(path: str) -> List[Finding]:
    try:
        rec = _load(path)
    except ValueError as e:
        return [Finding("error", "(file)", "not valid JSON: %s" % e)]
    except OSError as e:
        return [Finding("error", "(file)", str(e))]

    if not isinstance(rec, dict):
        return [Finding("error", "(root)", "a record must be a JSON object")]

    newer = _newer(rec.get("scifx"))
    if newer:
        return [Finding("warn", "/scifx", newer)]

    out: List[Finding] = []
    grants = _is_grants(rec)
    try:
        from jsonschema import Draft202012Validator as V
    except ImportError:
        out.append(Finding("warn", "(setup)",
                           "jsonschema not installed -- structure unchecked"))
    else:
        v = V(_load(GRANT_SCHEMA if grants else RECORD_SCHEMA))
        for e in sorted(v.iter_errors(rec), key=lambda x: list(x.path)):
            where = "/" + "/".join(str(p) for p in e.path)
            out.append(Finding("error", where, e.message))

    # the schema and the checks below can both see a malformed identifier:
    # say it once, in the schema's words
    seen = {(f.level, f.where) for f in out}
    out.extend(f for f in semantic_checks(rec, facts=not grants)
               if (f.level, f.where) not in seen)
    if not grants and isinstance(rec.get("seal"), dict) and not any(
            f.where.startswith("/seal") for f in out):
        state, says = check_seal(rec)
        if state == "broken":
            out.append(Finding("error", "/seal", says))
        elif state == "unchecked":
            out.append(Finding("warn", "/seal", says))
    return out


def _newer(v: Any) -> str:
    """A sentence when `v` names a newer format version than this checker's, else ''."""
    m = VERSION_RE.match(v) if isinstance(v, str) else None
    if m and (int(m.group(1)), int(m.group(2))) > VERSION:
        return ("written for scifx %s, newer than this checker (%d.%d): "
                "not checked, and kept as it is" % ((v,) + VERSION))
    return ""


# --------------------------------------------------------------------------
#  definitions
# --------------------------------------------------------------------------
# Definitions carry `names` (plural, multilingual); a singular `name` is
# accepted too.
DEF_REQUIRED = ("type", "names")


def validate_definition(path: str) -> List[Finding]:
    """Check a defs/*.json file, if you keep a folder of definitions.

    There is no published schema for definitions yet. Rather than invent one,
    this checks the minimal shape a definition needs (a type, a name, typed
    fields) and warns about the fields a definition needs before a UI can be
    generated from it.
    """
    try:
        d = _load(path)
    except ValueError as e:
        return [Finding("error", "(file)", "not valid JSON: %s" % e)]
    except OSError as e:
        return [Finding("error", "(file)", str(e))]

    out: List[Finding] = []
    if not isinstance(d, dict):
        return [Finding("error", "(root)", "a definition must be a JSON object")]

    # schemas live in defs/ too and are not definitions
    if "$schema" in d:
        return []

    for k in DEF_REQUIRED:
        if k not in d and not (k == "names" and "name" in d):
            out.append(Finding("error", "/" + k, "definitions need a %r" % k))

    fields = d.get("fields") or d.get("params") or d.get("properties")
    if not isinstance(fields, dict) or not fields:
        out.append(Finding("warn", "/fields", "no fields -- nothing to describe"))
        return out

    for fname, spec in fields.items():
        w = "/fields/" + str(fname)
        if not isinstance(spec, dict):
            out.append(Finding("error", w, "each field must be an object"))
            continue
        # A field may point at a shared shape instead of declaring one
        # inline, and requiring `type` alongside would be wrong.
        if "type" not in spec and "$ref" not in spec:
            out.append(Finding("error", w + "/type",
                               "field has neither a type nor a $ref"))
        if spec.get("type") == "enum" and not spec.get("values"):
            out.append(Finding("error", w + "/values",
                               "an enum with no values"))
    # The keys that turn a definition into a generatable interface. Reported
    # once per definition: the same sentence forty times is not information,
    # and a person who sees it forty times stops reading the output.
    unlabelled = [f for f, sp in fields.items()
                  if isinstance(sp, dict) and "label" not in sp]
    if unlabelled:
        out.append(Finding(
            "warn", "/fields",
            "%d of %d fields have no `label` -- a UI cannot be generated "
            "from this definition" % (len(unlabelled), len(fields))))
    return out


# --------------------------------------------------------------------------
def validate_path(path: str) -> List[Finding]:
    """Dispatch on where the file lives and what it declares."""
    base = os.path.basename(path)
    parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
    # A JSON Schema is neither a record nor a definition -- it is the thing
    # records are checked against. Running it through either produces noise
    # that trains people to ignore output.
    if base.endswith(".schema.json"):
        return []
    if parent == "defs" and base.endswith(".json"):
        return validate_definition(path)
    return validate_record(path)
