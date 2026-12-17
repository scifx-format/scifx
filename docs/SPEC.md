# The .scifx format, 0.1 (draft)

**Status: draft.** This page describes what the schemas in `scifx/schemas/` and the
`scifx` checker actually enforce today. Where something is intended but not yet
built, it says so.

## 1. Scope

A `.scifx` record says what a physical thing is, and how each fact about it is known.
A thing can be an object, a document or a place.

The format defines the grammar. It defines no object types: `assembly.door` or
`device.lock` are content, and anyone may name a type without asking.

It fits anything whose identity and history should outlast the software around it:
buildings and homes, the equipment in them, products, collections, documents and the
things people own. The format is not tied to any one use or company.

## 2. A record

A record is one JSON object, UTF-8, in a file ending `.scifx`. Its media type is
`application/scifx+json`. An editor that does not know the extension can be told it is
JSON: in VS Code, `"files.associations": {"*.scifx": "json"}`; on GitHub, a
`.gitattributes` line `*.scifx linguist-language=JSON`.

```json
{
  "scifx": "0.1",
  "id": "scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/c4vq7k2m",
  "name": "Kitchen chair"
}
```

| Member | Required | Meaning |
|---|---|---|
| `scifx` | yes | The format version, `"0.1"`. It is the only version label a record carries. |
| `id` | no | The record's identifier, absolute: `scifx://<authority>/<path>` (section 5). |
| `name` | no | Human-readable name. |
| `kind` | no | At the root only: what sort of record this is (`"example"`). Free text. |
| `profile` | no | The definition the record is written against, as a definition id. A profile is a definition. |
| `def` | no | The definition this thing is an instance of: `scifx://<authority>/defs/<name>@<major>.<minor>.<patch>`. |
| `identity` | no | What it is: its keys, its other names, where it is. |
| `description` | no | What it is like: facts, documents, materials, projections, live state. |
| `permissions` | no | Who may do what: grants, or a reference to a grants file (section 9). |
| `history` | no | What happened: ledgers and streams, provenance. |
| `seal` | no | The record's fingerprint (section 2.1). |
| `owner`, `created` | no | Who owns the record, and when it was made. Free text. |
| `x-...` | no | Extensions (section 6). |

A record with nothing but `scifx` is thin, not malformed. A record holds the members
above and nothing else; anything more goes under `x-`.

```json
{
  "scifx": "0.1",
  "id": "scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/h2xw9r5d",
  "name": "Front door",
  "def": "scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/defs/assembly.door@1.0.0",
  "identity":    { "place": { "room": "front entrance", "kind": "declared" } },
  "description": { "height_mm": { "value": 2032, "kind": "measured" } },
  "seal": { "hash": "sha256:<64 hex>", "at": "2026-12-07T12:00:00Z" }
}
```

### 2.1 The seal

`seal` is `{ "hash": "sha256:<64 hex>", "at": "<time>" }`. `at` is ISO-8601 in UTC with a
literal `Z`. The rule: **take `seal` out, hash the canonical form of what is left, put
the seal back.** The seal holds `hash` and `at` and nothing else. In 0.2, `by` and `sig`
are planned inside the seal: the record's key signs the hash.

Because the whole seal is taken out before hashing, `at` is not covered by the hash.
It is informational: anyone can change it without breaking the seal. Signing, planned
for 0.2, is what will bind it.

`scifx seal <file>` writes the seal, and `scifx check` checks it.

## 3. The four words and facts

What a record says about its thing sits under four words, each answering one question:

| Word | Answers |
|---|---|
| `identity` | What is it? Its keys, its other names, where it is. |
| `description` | What is it like? Facts, documents, materials, projections, live state. |
| `permissions` | Who may do what? |
| `history` | What happened? Ledgers and streams, provenance. |

No word is required. Inside a word, the members are the record writer's own.

### 3.1 How a fact is known

A fact is an object with a `value` and a `kind`. The `kind` is one of exactly four:

| `kind` | Meaning |
|---|---|
| `declared` | Somebody stated it. |
| `derived` | A rule worked it out from other facts. |
| `measured` | An instrument reported it. |
| `witnessed` | It was observed directly, at the thing itself, by someone or from something on it. |

```json
"height_mm": {
  "value": 2032,
  "kind": "measured",
  "by": "tape measure",
  "at": "2026-09-06",
  "note": "±2 mm, uncalibrated."
}
```

`by`, `at`, `from` and `note` are conventional and optional. `by` names who or what
the fact came from: a person, an instrument, a rule, or for a `witnessed` fact what was
read (`"the label under the base"`). Nothing in 0.1 signs a fact: `kind` says how it
is known, not that anyone vouches for it. A fact that is known to be
missing says so with `"value": null` and `absent_because`.

Any `kind` below the root must be one of the four. A `value` with no `kind` is a
warning, not an error, in 0.1.

### 3.2 Projections

`description.projections` lists the files a thing has been exported to. Each entry has
a `path`, and optionally a `hash` (or `null` while pending), a `status` of `built` or
`pending`, and `animated`. The record is the record of the thing; the files made about
it are listed as its projections. It does not claim to be where their content is
authored: a model file may well be the source of the shape.

`scifx verify <record>` opens each projection and each file a reference names with
`at`, and says whether it still matches its fingerprint.

### 3.3 Fingerprints

Every fingerprint the format defines names its algorithm:
`"sha256:<64 lowercase hex>"`. Most sit in a member named `hash`: slot references,
projections, the seal and each ledger entry (section 8). Three hold a fingerprint under
another name: a ledger entry's `prev`, and a key event's `prev` and `next`
(section 5.2).

A reader that meets an algorithm it does not know keeps the value and reports it
unchecked. New algorithms are added by name, never by changing what `sha256:` means.

A `sha256:` value must be the full fingerprint. A shortened display form is an error,
because it looks checked and is not.

## 4. References

### 4.1 Slot references

Any member of `identity`, `description`, `permissions` or `history` may hold its
content inline, or a reference to a record or file of its own. A whole word may be a
reference too. A reference is an object that carries `ref`:

```json
"documents": {
  "ref": "scifx:/h2xw9r5d/documents",
  "at": "records/documents.json",
  "hash": "sha256:<64 hex>",
  "hash_of": "canonical",
  "kind": "declared"
}
```

- `ref` is a scifx identifier, absolute (`scifx://authority/path`) or authority-relative
  (`scifx:/path`).
- `at` is optional: a path relative to the record, which must not escape the record's
  folder.
- `hash` is the target's fingerprint (section 3.3).
- `hash_of` is `canonical` (the target is JSON, hashed in canonical form) or `bytes`
  (any other file, hashed as stored).
- Canonical form is the target serialised with sorted keys, no insignificant whitespace,
  UTF-8, as `scifx.ledger.canonical` produces it. It is not yet the same in every
  language; section 11 says where it differs, and how to write JSON that hashes the same
  everywhere. NaN and Infinity are not JSON, and `canonical` refuses them.
- A reference carries facts about the reference only, never a summary of the target.
- Hints a user interface needs before fetching go under `x-scifx:hint`, which is
  kept and never normative.

### 4.2 Overrides and merging

A reference may carry `overrides`. The resolved target is deep-merged with the
overrides on top: objects merge key by key, the overrides win, and arrays and scalars
are replaced whole. A resolver must reject a reference cycle, and must keep an
unresolvable reference as written rather than drop it.

**Not built yet:** the `scifx` package checks the shape of a reference. It does not
resolve references or apply overrides. `scifx verify` recomputes the fingerprint of a
file a reference names with `at`, inside the record's folder; it fetches nothing else.

## 5. Identifiers

```
scifx://<authority>/<path>[#<fragment>]     absolute
scifx:/<path>[#<fragment>]                  authority-relative
```

```
scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/h2xw9r5d                   a thing
scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/h2xw9r5d#locked            a member of it
scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/defs/assembly.door@1.0.0   a definition
scifx:/h2xw9r5d                                                     the thing, inside a record of the same authority
```

**Store the key, show the name.** An identifier is made to be stored and compared. A
person reads a `name` beside it (section 5.4).

### 5.1 The authority is a key

An authority is derived from the issuer's first Ed25519 public key:

```
authority = first 32 characters of lower-case, unpadded base32( sha256( "scifx/authority/1" NUL pub ) )
```

`pub` is the 32 raw bytes of the key and NUL is one zero byte. There is no suffix. The
`/1` is the derivation's version: a different derivation would carry a different tag,
and an authority made with this one never changes. No domain name is ever an
authority. Nobody issues authorities: whoever makes a key has one, and `scifx key new`
makes one (`scifx.keys.authority` derives it).

### 5.2 Keys change; the authority does not

An authority keeps a key event log: a JSON array of events, oldest first.

```
{"n": 0, "type": "inception", "kid", "pub", "next", "at", "sig"}
{"n": 1, "type": "rotation",  "kid", "pub", "next", "prev", "why", "at", "sig", "sig_old"?}
{"n": 2, "type": "recommit",  "kid", "pub", "next", "prev", "why", "at", "sig"}
```

- `pub` is the key in force from this event on (base64url without padding, 32 bytes,
  a point on the curve); `kid` is the first 16 hex characters of sha256(`pub`).
- `next` commits to the next key: `sha256:` and the hex of sha256(the next public key).
  Only the hash is public; the next private key is kept offline.
- `prev` is `sha256:` and the hex of sha256(the canonical JSON of the event before, as
  stored).
- `sig` signs `scifx/key-event/1` NUL the canonical JSON of the event without `sig` and
  `sig_old`.

The idea of committing now to the hash of the next key (pre-rotation) comes from KERI,
the Key Event Receipt Infrastructure, specified at the Trust over IP Foundation:
<https://trustoverip.github.io/kswg-keri-specification/>. This log is much smaller than
KERI and is not compatible with it.

A reader accepts a log only if all of these hold:

1. It has 1 to 256 events, and event `i` has `n` equal to `i`.
2. Every `pub` is readable, every `kid` matches its `pub`, and every event has a `next`.
3. Event 0 is an `inception` and has no `prev`.
4. Every later event's `prev` is the hash of the event before it.
5. A `rotation` brings in a key whose hash is the previous event's `next`. If it
   carries `sig_old`, that verifies with the key it replaces.
6. A `recommit` keeps the key in force and commits to a new `next`.
7. Every event's `sig` verifies with that event's own `pub`.
8. No other `type` appears.

The authority is derived from event 0's `pub`, forever. The key in force is the last
event's `pub`. `scifx.keys.verify_log` applies these rules and names the first one that
fails.

Recovery is the committed next key. Whoever holds it can write the `rotation` that
makes it the key in force, so it is kept offline, in two places, and nowhere a thief
of the current key could reach. A `recommit` (the next key was lost) is signed by the
current key, so it is weaker than a rotation: it exists for losing the recovery key,
not the current one.

### 5.3 Paths

An identifier must never change. A new path SHOULD be opaque: no names, places or
owners, which change while the thing does not. A readable path already issued stays
valid forever.

Ownership is a fact about a thing, written as an `owned_by` edge (section 7), not part
of its identifier. Two identifiers found to name one object are joined by a `same_as`
edge; neither is rewritten.

A fragment addresses a member of the thing, such as a state property. An
authority-relative id takes its authority from the record it appears in. It may be used
in references (slot references, edges, grants); a record's own `id` is absolute.
`scifx.absolute` and `scifx.relative` convert between the two forms, and `scifx.parse`
splits an identifier into authority, path and fragment.

A definition is `scifx://<authority>/defs/<name>@<major>.<minor>.<patch>`. The `defs/`
segment is what marks a definition; an instance never has it.

`scifx check` requires every string beginning `scifx:` anywhere in a record to be a
well-formed identifier, and `def` and `profile` to hold a definition id.

### 5.4 Names people read

Three kinds, none of them stored in an identifier:

1. **A domain alias.** A domain owner may publish, at `https://<domain>/.well-known/scifx`,
   a signed statement that the domain is an authority (the shape is below). A tool
   may accept `<domain>/<path>` as input, fetch the statement once, check it, and
   store `scifx://<authority>/<path>`. A stored record never contains the domain
   form, so a domain that lapses or changes hands changes nothing already stored.
2. **Personal labels.** What a reader calls an authority or a thing ("my sister",
   "the old fridge") lives in the reader's own records, not in anyone else's.
3. **A thing's display path** comes from its `name` and its `in` edges (section 7):
   *Hall cupboard / Top shelf / Torch*.

The alias statement:

```json
{
  "scifx": "0.1",
  "alias": "example.org",
  "authority": "53qeido4ns5m3lgikqngr3hqvklgyaws",
  "at": "2026-12-07T12:00:00Z",
  "sig": { "alg": "ed25519", "kid": "<16 hex>", "over": "scifx/alias/1", "value": "<86 base64url>" },
  "key_events": [ { "n": 0, "type": "inception", "...": "..." } ]
}
```

`sig.value` signs `scifx/alias/1` NUL the canonical JSON of the statement without
`key_events` and without `sig.value`. A reader accepts it only if `alias` is the domain
it fetched the statement from, `key_events` is a valid log (section 5.2) whose
authority is `authority`, and the signature verifies with the key in force, whose
`kid` it names. `scifx alias sign` writes one and `scifx alias check` checks one.
Nothing in this package fetches it.

Why not `https://` identifiers: an identifier that is a URL implies a server that must
answer for it, and section G1 of [GUARANTEES.md](GUARANTEES.md) says no record may
depend on one. The `scifx` scheme is not registered with IANA.

## 6. Keep what you don't understand

A tool must keep, on read and write, every member it does not understand, extension or
not, and pass it on unchanged. This is how the format grows without forking.

A writer of 0.1 writes only the members this page defines, and extensions: members
whose names start with `x-`. Use a prefix you own: `x-yourorg:field`. The schema checks
that.

A record with a newer `scifx` version is reported as newer, not rejected as malformed.

## 7. Relations

`scifx/schemas/scifx-rel-0.1.schema.json` describes an edge between two things:
`rel`, `from`, `to` and `kind` are required. `is_a` points a thing at its make, model or
definition.

```json
{ "rel": "fed_by", "from": "scifx:/q4n8w2ce", "to": "scifx:/b7t3m9kd",
  "medium": "power", "kind": "witnessed" }
```

The vocabulary is closed: sixteen relations plus `other`, which requires `says`.
`fed_by` and `connected_to` require a `medium`. Each relation has an inverse name that
is read, never stored. The table lives in the schema under `x-scifx:vocabulary`, and
`scifx.rel` reads it from there.

## 8. The ledger

Where a tool keeps history, it writes one append-only NDJSON file. Each entry has a
`seq`, the previous entry's `hash` in `prev` (`null` on the first), and its own `hash`:
`sha256:` and the hex of sha256 of its canonical bytes with `hash` taken out. Editing
or removing any line breaks every link after it, and `scifx.ledger.verify` names where.

This is tamper-evident, not tamper-proof, and nothing in it is signed. Edges are
written as `edge.set` and `edge.ended` entries; an edge's current state is a fold over
them (`scifx.rel.fold`).

## 9. Permissions (grants)

A grant says that one holder may use named verbs on named things for a window of time.
The issuer signs it. A grants file holds one issuer's own copy of every grant it has
written, revoked ones included. It names `scifx://i56xde6mhrzwdfwsdv5a4acsazu45tpx/defs/access.grant@1.0.0`
as its `profile`. The definition is `defs/access.grant@1.0.0.scifx` in this repository,
and its authority is SciFX Corp.'s. `scifx check` validates a file with that profile
against `scifx/schemas/scifx-grant-0.1.schema.json` instead of the record schema. A
folder walk only picks up `.scifx` files, so name a grants file directly:
`scifx check records/grants.json`.

What the schema checks:

- The file has `scifx` (`"0.1"`), `record` (`"grants"`), `id` and `grants`, an array.
- Each grant has `id`, `issuer`, `holder`, `things`, `verbs`, `window`, `delegable`,
  `reason`, `issued_at` and `signature`.
- `id`, `issuer`, each entry of `things`, `holder.id`, `delegation.parent` and
  `requires[].id` are scifx identifiers.
- `holder` has `id`, `pub` (a 32-byte key, base64url without padding) and `kind`, one of
  `person`, `home`, `service`.
- `things` and `verbs` are not empty. A verb is `<domain>.<service>`, lower-case
  letters and underscores. Verbs are not a closed list.
- `window` has `from` and `until` and nothing else. `until` may be `null`.
- Every time (`window.from`, `window.until`, `issued_at`, `signature.at`, `revoked.at`)
  is ISO-8601 with an explicit offset or `Z`.
- `delegable` is a boolean. `reason` is not empty.
- If present: `uses` is a non-negative integer or `"unlimited"`; `unlimited_because` is
  not empty; `quorum` is an integer of at least 1; `delegation` has `parent`,
  `parent_sig` (64 hex characters) and `depth` (at least 1), and `max_depth` is at
  least 1; each entry of `requires` has `id`, `prop` and `is`; `revoked` has `at` and a
  non-empty `why`.
- `signature` has `alg` (`"ed25519"`), `kid` (16 hex characters), `value` (64 bytes,
  base64url without padding), `over` (`"scifx/grant/1"`) and `at`, and nothing else.

What it does not check: the signature; which verbs need a bounded window, a use budget,
a notify list or no delegation; that a sub-grant is narrower than its parent; that
`requires` points at the issuer's own things; revocation. The schema lists these under
`x-scifx:not_in_schema`. Whatever signs or honours a grant must enforce them. A grants
file that passes `scifx check` is well formed. That does not make it authentic, or
mean that what it grants is allowed.

## 10. What is normative

- The JSON Schemas in `scifx/schemas/`: `scifx-0.1` for records, `scifx-rel-0.1` for
  edges, `scifx-grant-0.1` for grants files.
- This document, for the rules a schema cannot express (sections 2.1, 3, 4, 5, 6).
- The examples are informative.

Where this text and a schema disagree, that is a bug; please report it.

## 11. Not in 0.1

- **Grant signature checks.** A grant is signed (section 9). This package verifies the
  signatures of key events and alias statements (section 5), not of grants.
- **Access control.** A record's `permissions` may hold grants. Nothing in this package
  enforces them.
- **Resolution.** There is no reference resolver in this package, and no network
  lookup of any identifier. Nothing fetches an alias statement.
- **Definitions.** There is no schema for type definitions. A definition written as a
  `.scifx` record (like `defs/access.grant@1.0.0.scifx`) is checked as a record;
  `scifx check` applies a light shape check to `.json` files in a `defs/` folder.
- **A consequence table for verbs.** The grant definition says that whoever honours a
  grant classifies its verbs by consequence. The format does not publish a table.
- **Record files.** A schema for the separate files a slot reference points at is
  drafted but not part of this release.
- **Portable canonical form.** Canonical form (section 4.1) is what Python's `json`
  module writes, and other languages write some values differently, so the same record
  can hash differently. Numbers: Python writes `1.0` and `1e+16` where JavaScript writes
  `1` and `10000000000000000`. Key order: keys sort by Unicode code point, where
  JavaScript and RFC 8785 sort by UTF-16 code units; the two can differ when a key holds
  a character above U+FFFF. NaN and Infinity: package 0.1.0 could write them; from
  0.1.1 it refuses them. Until canonical form is pinned down, a writer whose hashes must
  come out the same elsewhere should use integers where it can (millimetres, not
  metres), between -(2^53 - 1) and 2^53 - 1; never write NaN or Infinity; and use ASCII
  member names. A number with a fraction, between 0.0001 and 10^16, such as `13.4`, is
  written the same way by Python and JavaScript.
- **The seal's time.** `at` in a seal is not covered by its hash (section 2.1).
- **Projection state.** A projection cannot yet say it is stale, superseded, or which
  version of the facts it was built from. A file that changed shows up only as a
  fingerprint that no longer matches.
- **Projection media types.** A projection has no media type. Its path's extension is
  the only hint of what it is.

## 12. Versioning

A change to what a schema accepts gets a new format version, with schema files named
after it (`scifx-0.2.schema.json`), never an edit in place.
Corrections to description text may ship in a patch release.
