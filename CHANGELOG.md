# Changelog

Every change to the format and to the `scifx` package is listed here. The format
version (`"scifx": "0.1"` in a record) and the package version (`scifx 0.1.0`) are
named separately where they differ.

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
