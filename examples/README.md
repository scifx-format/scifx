# Examples

Eight records you can read, run and break, and the blueprint two of them are
built to. Everything here is a fictional
specimen: no real address, no real person, no real serial number.

```
scifx check  examples/                    # ten pass, one fails on purpose
scifx show   examples/02-a-thing.scifx
scifx verify examples/07-a-door.scifx     # opens its files: five ok, one CHANGED
```

## The files, in the order to read them

**`01-smallest.scifx`**: the floor. If you are unsure whether something is
valid, start here and add one field at a time.

**`02-a-thing.scifx`**: a front door with nothing digital about it. Where
it is sits under `identity`, what it is like under `description`. Most facts
are `declared`, which is the honest state of most new records. One is
`measured` and says what measured it. One is deliberately **absent**, with a
reason (*no certificate found in the handover pack*), which is a fact, not a
silence. It carries a `seal`: change any member and `check` says so.

**`03-a-document.scifx`**: one deed, three copies. The safe is
`witnessed` because somebody can go and look. The cloud copy is `declared`,
because where bytes physically sit is not measurable: you have the provider's
word. That asymmetry is the point of the file.

**`04-its-files.scifx`**: a telephone with the files made from it (a data
sheet, a label) listed as `projections`, one built and one still pending. The
serial number is `witnessed` off the label; the colour is the seller's word,
so it is `declared`. The data sheet is real: `phone-sheet.txt` sits next to the
record, and the `hash` in the record is its sha256. Check it yourself with
`sha256sum examples/phone-sheet.txt` (or `Get-FileHash` on Windows), then change
one character in the file and watch the two stop matching. `scifx check` checks a
fingerprint's form; `scifx verify examples/04-its-files.scifx` opens the file and
compares the two for you (the label is pending, so there is no file to open).

**`05-broken-on-purpose.scifx`**: four mistakes, so you can watch each get
caught and fix them one at a time:

- a `kind` of `"probably"`, which is not one of the four
- a value with no `kind` at all (a warning, not an error, in 0.1)
- `"hash": "sha256:9f3a71b4c21e"`: a twelve-character display abbreviation in
  a field that claims to be a fingerprint
- `scifx://has space/in-authority`: a malformed identifier (an authority is
  32 characters derived from a key, and never contains a space)

**`06-a-bicycle.scifx`**: a used touring bicycle, bought, serviced, crashed,
repaired and sold on. Nothing in the format is about homes; a bicycle needs
the same things a door does. The frame number is `witnessed` off the frame. The
model year is the seller's word, so it is `declared`. The weight is `measured`
and says what weighed it. The wheel circumference is `derived`: it names the
rule and, in `from`, the fact it was worked out from (the tyre size, written as
the bike's id with `#tyre_size`). When it was first sold is absent, with a reason.

Two files sit next to it, each pointed at by a reference with a path and a
fingerprint (`hash_of: bytes`): `bike-service-receipt.txt`, the repair receipt
after the fall, and `bike-history.ndjson`, its history. The history is the
format's ledger (SPEC section 8): one line per entry, each carrying the hash of
the line before. 0.1 defines two kinds of ledger entry, `edge.set` and
`edge.ended`, for relations between things (SPEC section 7), so the whole story
is told in relations: `owned_by` for buying and selling, `held_by` for the
days at the shop, `replaces` for the new chain, brake pads and wheel. The
reason for each is in `why`. The parts, the shop and both owners have ids but
no records of their own here. 0.1 has no entry for an event that is not a
relation (a crash, say), so the fall is only told in the `why` of the wheel
that replaced the bent one.

The record goes with the bicycle when it is sold. Check the two files with
`scifx verify examples/06-a-bicycle.scifx`, or by hand with `sha256sum` (or
`Get-FileHash`) as for 04, and the ledger's links with:

```
python -c "import scifx; print(scifx.ledger.verify('examples/bike-history.ndjson'))"
```

**`07-a-door.scifx`**: an interior door, its 3D files and its history. It is
built to a blueprint, named in `def` (see 08). Its height and width
are `declared`, and made up for this example. Its thickness is `measured`. The mark
pencilled on its top edge is `witnessed`. Its shape, a plain slab, is `derived`
from the three sizes.

The folder `door/` holds the same door three times: `door.gltf` (glTF 2.0),
`door.usda` (USD) and `door.ifc` (IFC4). Each is a box of the door's size, in
metres, in the same plain oak colour, set the simplest way each format has. The
colour is made up, and is not a fact in the door's record (its blueprint declares
an oak finish; see 08). `door/make_door.py` wrote all three from the record's numbers. Run it
again and you get the same bytes. The record points at the script by path and
fingerprint, and lists each file under `projections`, with its fingerprint.

scifx does not replace glTF, USD or IFC, and does not read inside them. It is the
record of the thing across all its files: which files exist, which are current,
and how each was made.

One of the four files is stale. `door-old.usda` was the same file as `door.usda`
when it was recorded. After that, somebody changed its height by hand, and nobody updated the record.
`scifx verify examples/07-a-door.scifx` opens all six files the record points at:
the script, three 3D files and the history are `ok`, `door-old.usda` is `CHANGED`. To check it by
hand, hash them with `sha256sum examples/door/*` (or `Get-FileHash`) and compare. 0.1 has no way for a
record to mark a file stale, and a projection cannot say how it was made; here the
record says it once, in `shape`. The fingerprint is how you find out.

Its history is a ledger like the bicycle's: `door/door-history.ndjson`, pointed at
from `history` by path and fingerprint, fifteen entries, all relations, in time
order. It was designed in 2021 and made in 2022; 0.1 has no relation for either,
so both are `other`, with `says` ("was designed by", "was made by"). Its frame was
made with it (`part_of`), and a key lock was fitted (`part_of`). In 2023 the door
was hung in a house (`in`) and owned (`owned_by`). In 2024 it was renovated: the
frame was rotten at the bottom, so the old frame's `part_of` is ended, not deleted,
a new frame `replaces` it, and the new frame is `part_of` the door. In 2025 the key
lock was replaced by a smart lock the same way, and a contact sensor was fitted
that `observes` the door. In 2026 the house was sold: the first `owned_by` is ended
and a new one set.

The smart lock and the sensor are Home Assistant devices, and each has a small
sealed record of its own next to the ledger: `door/smart-lock.scifx` and
`door/door-sensor.scifx`. The ledger names them by id. Each record holds a made-up
make and model, and, under `identity`, the entity id Home Assistant gives it
(`lock.hall_door`, `binary_sensor.hall_door`) as a `declared` fact. That is an
ordinary fact: 0.1 has no member for binding a thing to another system's
entity. The architect, the maker, both frames, the key lock, the house and both
owners have ids but no records here, and like the door they are made up.
`scifx verify` checks the file's fingerprint, and
`scifx.ledger.verify('examples/door/door-history.ndjson')` its links.

**`08-a-green-door.scifx`**: a second door, built from the door's blueprint; it
says only what it changed. It is its own thing, with its own id. Its `def` names
the same definition as 07's, `defs/door.interior@1.0.0`, whose record is
`defs/door.interior@1.0.0.scifx`: a plain slab, 826 by 2040 by 40 mm, oak, all
`declared`. 08's whole `description` is one reference to the blueprint's
description, by path and fingerprint (`hash_of: canonical`), with `overrides`:
a width of 700 mm and green paint, both `declared`. Everything else, the height,
the thickness, is the blueprint's. SPEC section 4.2 says how the two combine:
the overrides are merged over the blueprint, and win. 0.1 has no resolver, so
nothing in the package does that merge for you; `scifx verify` checks that the
blueprint is still the file 08 was written against. 08 has no 3D files.

## Whose ids these are

Every id here is issued by `53qeido4ns5m3lgikqngr3hqvklgyaws`, an authority derived
from an example key whose private half is published in `tests/test_scifx.py`. Anyone
can sign as it, which is the point: it belongs to nobody. Make your own with
`scifx key new <folder>`. The paths after the authority are opaque on purpose; the
name is in `name`.

## One thing worth knowing before you write your own

`scifx:/path` with a single slash is legal inside a reference. It is
authority-relative: the authority is inherited from the record it appears in.
`scifx://authority/path` is the absolute form, and a record's own `id` is
always absolute.

## What `check` will not tell you

Whether anything is true. A record can be perfectly valid and completely
wrong. Validation is about shape.
