# scifx

`.scifx` is an open format for records about physical things: what a thing is, and how
each fact about it is known. A record is a small JSON file. Every fact says whether it
was declared, derived, measured or witnessed, and files about the thing are pointed at
by path and fingerprint (`sha256:...`) rather than copied in.

This repository holds the format's description, its JSON Schemas, and `scifx`, a
Python checker.

New here? Take the [five-minute tour](docs/TOUR.md).

## The smallest record

```json
{
  "scifx": "0.1",
  "id": "scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/c4vq7k2m",
  "name": "Kitchen chair"
}
```

What a record says sits under four words: `identity` (what it is), `description`
(what it is like), `permissions` (who may do what) and `history` (what happened). A
fact says how it is known:

```json
"description": {
  "height_mm": { "value": 450, "kind": "measured", "by": "tape measure", "at": "2026-09-06" }
}
```

A `seal` fingerprints the whole record: take the seal out, hash what is left. (So the
seal's own time, `at`, is not covered.) `scifx seal <file>` writes one.

## Check a record

```
pip install scifx
scifx check examples/
```

To install from source instead: `pip install git+https://github.com/scifx-format/scifx`.

`scifx check` validates every `.scifx` file below a folder against the format's
schema, plus the rules a schema cannot express. `scifx show <file>` counts how the
facts in a record are known. If the `scifx` command is not on your PATH,
`python -m scifx` does the same.

```
scifx verify examples/07-a-door.scifx
```

`scifx verify <file>` opens every file the record points at by path (its projections,
and the files its references name with `at`), hashes each one, and says `ok`,
`CHANGED` or `missing`. It checks the record's seal first, reads nothing outside the
record's folder, and exits with 1 if any file does not match.

`check` tells you whether a record is well formed. `verify` tells you whether its files
are still the ones it describes. Neither can tell you whether it is true.

## Your own ids

```
scifx key new my-keys
```

prints your authority, the 32 characters every id you issue begins with:
`scifx://<authority>/...`. It comes from your first key and never changes. The folder
holds the key in force, a recovery key to keep offline in two places, and the key
event log. To let a domain you own point at it, serve the output of
`scifx alias sign my-keys example.org` at `https://example.org/.well-known/scifx`.

## What 0.1 does not do yet

Said plainly, so nobody builds on an assumption:

- **A valid record is not a true or authorised one.** `check` tests shape and the rules
  around it, not whether the facts are right or who may act on them.
- **Grants are declared, not enforced here.** The format describes who may do what;
  whatever honours a grant must enforce it (Xenia, for example, enforces its own shares). Whether
  `permissions` stays in the format is an open decision ([GUARANTEES](docs/GUARANTEES.md), G4).
- **The seal is a hash, not yet a signature.** Signing it is planned for 0.2.
- **No reference resolver, and no second implementation yet.** Canonical form is not
  yet the same in every language; until it is, use integers, no NaN, and ASCII member
  names ([SPEC section 11](docs/SPEC.md#11-not-in-01)).

The full list is [SPEC section 11](docs/SPEC.md#11-not-in-01). Questions, objections and
better ideas are welcome in [Discussions](https://github.com/scifx-format/scifx/discussions).

## Read more

- [docs/SPEC.md](docs/SPEC.md): the format, section by section
- [docs/GUARANTEES.md](docs/GUARANTEES.md): what the format commits never to do
- [examples/](examples/): eight records, one broken on purpose, a door blueprint, and the door's smart lock and sensor
- [defs/](defs/): the grant definition
- `scifx/schemas/`: the JSON Schemas

## Who uses it

Anything whose identity and history should outlast the software around it: buildings
and homes, the equipment in them, products, collections, documents and the things people
own. The first company to build on it is [SciFX Homes Inc.](https://scifx.homes) The
format is not tied to any one use or company.

## Status

Early: format 0.1, checker 0.1. The schemas may still change, and when they do the
format version changes with them. `check`, `show` and `verify` work; there is no
reference resolver yet.

## Name and conformance

"scifx" is the name of this format. A file or a tool may call itself scifx if it
follows a published version of the format and passes `scifx check`. Changed versions
are welcome under the licence, under another name, so that a scifx file means the same
thing everywhere.

## Licence

Code and schemas: Apache-2.0 ([LICENSE](LICENSE)).
Documentation: CC BY 4.0 ([LICENSE-docs](LICENSE-docs)).

Copyright 2026 SciFX Corp.
