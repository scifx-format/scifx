# Changelog

Every change to the format and to the `scifx` package is listed here. The format
version (`"scifx": "0.1"` in a record) and the package version (`scifx 0.1.0`) are
named separately where they differ.

## 0.1.1

Package 0.1.1. The format is still 0.1: no schema change. One new command, plainer
wording in the spec, and three examples. The one change to what `scifx check` refuses:
a record holding `NaN` or `Infinity`, which are not JSON.

**New: `scifx verify <record>`**

- Opens every file a record points at by path (each projection's `path`, and the `at`
  of each reference), hashes it, and prints `ok`, `CHANGED` or `missing` for each, with
  a summary line. It checks the record's seal first. A projection still `pending` is
  listed, not counted as a failure. It exits with 1 on any mismatch, missing file or
  broken seal, and 2 if the record points at no file.
- Paths are read relative to the record's folder. A path that leaves it (`..`, an
  absolute path, or a link out) is refused and named.
- `hash_of: canonical` targets are hashed in canonical form. Standard library only;
  nothing goes to the network.
- On `examples/07-a-door.scifx`: the script, three files and the history `ok`,
  `door-old.usda` `CHANGED`. In the README, the tour (the door step) and `examples/README.md`.

**Spec wording** ([docs/SPEC.md](docs/SPEC.md)). Corrections to description text
(section 12); what the schemas accept is unchanged.

- 2.1: the seal's `at` is not covered by its hash. It is informational until signing
  binds it in 0.2.
- 3.1: `witnessed` means observed directly at the thing, by someone or from something
  on it; `by` names who or what. Nothing in 0.1 signs a fact.
- 3.2: the record is the record of the thing, and lists the files made about it as
  projections; it does not claim to be where their content is authored.
- 3.3: fingerprints also sit in `prev` and `next`, not only in members named `hash`.
- 4.1 and 11: canonical form is not yet the same in every language (numbers, key
  order); a practical rule for writers until it is.
- 5.2: the pre-rotation idea comes from KERI.
- 11: a projection cannot yet say it is stale, superseded, or which facts it was built
  from, and has no media type. The seal's time is not covered.
- [docs/GUARANTEES.md](docs/GUARANTEES.md), G2: where it stands now mentions `verify`.

**Fixes**

- `scifx.ledger.canonical`, and so `scifx seal` and the ledger, refuse `NaN` and
  `Infinity` instead of writing them. `scifx check` reports a record holding them as
  not valid JSON instead of passing it, or failing with a traceback when it was sealed.
- The `scifx` command's output never fails on a console that is not UTF-8: the ` · `
  separator prints as `, ` there, and any other character it cannot show is replaced.
- The sdist now carries `examples/`, `defs/` and `docs/` (a new `MANIFEST.in`), so the
  tests pass from the sdist.

**Docs and examples**

- [examples/06-a-bicycle.scifx](examples/06-a-bicycle.scifx): a used bicycle with its
  repair receipt and its history as a ledger of relations. Facts of all four kinds and
  one absent fact.
- [examples/07-a-door.scifx](examples/07-a-door.scifx): an interior door and three files
  of it, in glTF, USD and IFC, listed as projections by path and fingerprint, with the
  small script that wrote them from the record's numbers. Each file carries a plain
  oak colour in its own format's way: a glTF material, a USD `displayColor` and
  UsdPreviewSurface material, an IFC surface style. One older file no longer matches
  its fingerprint, on purpose. Its history is a ledger of fifteen entries, all
  relations (`examples/door/door-history.ndjson`): designed, made with its frame, a
  key lock fitted, hung in a house, renovated with a new frame that `replaces` the
  old one, the key lock replaced by a smart lock (each old part's edge ended, not
  deleted), a contact sensor that `observes` the door, sold. The smart lock and the
  sensor have small sealed records of their own (`examples/door/smart-lock.scifx`,
  `examples/door/door-sensor.scifx`), each with its Home Assistant entity id as a
  `declared` fact.
- [examples/08-a-green-door.scifx](examples/08-a-green-door.scifx): a second door
  built from the first one's blueprint, a definition both name in `def`
  ([examples/defs/door.interior@1.0.0.scifx](examples/defs/door.interior@1.0.0.scifx)).
  Its description is one reference to the blueprint's, by fingerprint, with two
  `overrides`: a narrower width and green paint. The examples are now eight
  records, one broken on purpose, the blueprint, and the door's smart lock and
  sensor.
- [docs/TOUR.md](docs/TOUR.md): a five-minute tour for developers, linked from the
  README.
- Tests: the bicycle passes, its two files match their fingerprints, and its ledger's
  links hold.
- Tests: the door passes, its three current files match their fingerprints and the
  old one does not, and the script makes the same bytes again. Its history's links
  hold and are in time order; the old frame's and the old lock's edges are ended and
  kept, and each is replaced; the sensor `observes` the door; the smart lock's and the
  sensor's records are sealed and carry their entity ids; and the second owner is the
  only owner now.
- Tests: the green door and its blueprint pass; its `def` and its reference name the
  blueprint, whose fingerprint matches; it overrides the width and the finish and
  nothing else.
- Tests: `scifx verify` on 04, 06, 07 and 08, changed, missing and canonical files,
  paths that leave the folder, a broken seal; `NaN` refused; output on an ASCII
  console.

## 0.1.0

The first release: format 0.1 (draft) and the `scifx` checker 0.1.0.

**Format** ([docs/SPEC.md](docs/SPEC.md))

- A record is a small JSON file with `scifx`, `id` and `name`, and a `seal` that
  fingerprints the whole record.
- What a record says sits under four words: `identity`, `description`, `permissions`
  and `history`. Each fact says how it is known: `declared`, `derived`, `measured` or
  `witnessed`.
- Files about a thing are referenced by path and fingerprint (`sha256:...`), never
  copied in.
- Identifiers are `scifx://<authority>/...`. The authority comes from a key, survives
  key changes, and a domain can point at it with an alias statement.
- Tools keep every member they do not understand. Extensions use `x-` names.
- Relations between things, with a closed vocabulary; an append-only, hash-linked
  ledger; and grants files for permissions.
- [docs/GUARANTEES.md](docs/GUARANTEES.md): what the format commits never to do
  (proposed).

**Schemas** (`scifx/schemas/`)

- `scifx-0.1` for records, `scifx-rel-0.1` for relations, `scifx-grant-0.1` for grants
  files.

**Checker**

- `scifx check`, `scifx show`, `scifx seal`, `scifx key new`, `scifx key show`,
  `scifx alias sign` and `scifx alias check`.

**Also**

- [examples/](examples/): five records, one broken on purpose.
- [defs/](defs/): the grant definition, `access.grant@1.0.0`.
- Contributor guide, code of conduct and security policy.
