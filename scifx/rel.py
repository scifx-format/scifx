# -*- coding: utf-8 -*-
"""Relations between things: the one implementation of the relation vocabulary.

The vocabulary is READ from schemas/scifx-rel-0.1.schema.json (`x-scifx:vocabulary`), never
spelled here, so the spec's table and this code cannot disagree.

    VOCAB["in"]          -> {"group", "inverse", "one", "acyclic", "to", "says"}
    inverse("fed_by")    -> "feeds"
    fold(entries)        -> {edge_id: edge}   from edge.set / edge.ended ledger entries
    check_new(edge, active_edges)  -> [problem, ...]   empty means it may be written

ASCII only.
"""

import json
import os

KINDS = ("declared", "derived", "measured", "witnessed")

_SCHEMA = os.path.join(os.path.dirname(__file__), "schemas", "scifx-rel-0.1.schema.json")
with open(_SCHEMA, "r", encoding="utf-8") as _f:
    SCHEMA = json.load(_f)

VOCAB = {k: v for k, v in SCHEMA["x-scifx:vocabulary"].items() if k != "description"}
RELS = tuple(VOCAB)
MEDIA = tuple(SCHEMA["properties"]["medium"]["enum"])
SYMMETRIC = frozenset(r for r, v in VOCAB.items() if v["inverse"] == r)


def inverse(rel):
    return VOCAB[rel]["inverse"]


def problems(edge):
    """What is wrong with ONE edge on its own (shape, vocabulary). [] when nothing."""
    out = []
    for k in ("rel", "from", "to", "kind"):
        if not edge.get(k):
            out.append("missing `%s`" % k)
    rel = edge.get("rel")
    if rel and rel not in VOCAB:
        out.append("`%s` is not a relation in the vocabulary" % rel)
    if edge.get("kind") and edge["kind"] not in KINDS:
        out.append("kind `%s` is not one of %s" % (edge["kind"], ", ".join(KINDS)))
    if rel == "other" and not edge.get("says"):
        out.append("`other` needs `says`")
    if rel in ("fed_by", "connected_to"):
        if edge.get("medium") not in MEDIA:
            out.append("`%s` needs a medium: %s" % (rel, ", ".join(MEDIA)))
    if edge.get("from") and edge.get("from") == edge.get("to"):
        out.append("an edge from a thing to itself")
    return out


def _reaches(start, goal, rel, active):
    """Does following `rel` from `start` arrive at `goal`?"""
    nxt = {}
    for e in active:
        if e["rel"] == rel:
            nxt.setdefault(e["from"], []).append(e["to"])
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n == goal:
            return True
        if n in seen:
            continue
        seen.add(n)
        stack.extend(nxt.get(n, ()))
    return False


def check_new(edge, active):
    """Problems with adding `edge` to the ACTIVE edges `active` (an iterable of edges).
    `one` is not a problem: the writer ends the old edge (that is a move). A cycle is."""
    out = problems(edge)
    if out:
        return out
    rel = edge["rel"]
    active = list(active)
    for e in active:
        if e["rel"] == rel and e["from"] == edge["from"] and e["to"] == edge["to"]:
            out.append("that %s edge already exists (%s)" % (rel, e.get("id")))
    if VOCAB[rel]["acyclic"] and _reaches(edge["to"], edge["from"], rel, active):
        out.append("a cycle: following `%s` from %s already arrives back at %s"
                   % (rel, edge["to"], edge["from"]))
    return out


def replaced_by_new(edge, active):
    """The active edges that writing `edge` ENDS: for a `one` relation, the old one."""
    if not VOCAB.get(edge.get("rel"), {}).get("one"):
        return []
    return [e for e in active if e["rel"] == edge["rel"] and e["from"] == edge["from"]]


FIELDS = ("rel", "from", "to", "kind", "since", "medium", "says", "why")


def fold(entries):
    """{edge_id: edge} from ledger entries. An ended edge stays, with `until` and
    `ended_at` -- history, not deletion. Other entry types are ignored."""
    out = {}
    for e in entries:
        t = e.get("type")
        if t == "edge.set":
            d = {k: e[k] for k in FIELDS if k in e}
            d.update(id=e["edge"], set_at=e.get("recorded_at"), set_by=e.get("recorded_by"),
                     seq=e.get("seq"))
            out[e["edge"]] = d
        elif t == "edge.ended" and e.get("edge") in out:
            d = out[e["edge"]]
            d["ended_at"] = e.get("recorded_at")
            if e.get("until"):
                d["until"] = e["until"]
            if e.get("why"):
                d["ended_why"] = e["why"]
    return out


def is_active(edge):
    return "ended_at" not in edge


def seen_from(edge, node):
    """How `edge` reads from `node`'s side: (relation name, the other end)."""
    if edge["from"] == node:
        return edge["rel"], edge["to"]
    return inverse(edge["rel"]), edge["from"]
