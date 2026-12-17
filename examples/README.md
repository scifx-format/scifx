# Examples

Five records you can read, run and break. Everything here is a fictional
specimen: no real address, no real person, no real serial number.

```
scifx check examples/          # four pass, one fails on purpose
scifx show  examples/02-a-thing.scifx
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
one character in the file and watch the two stop matching. (`scifx check` checks a
fingerprint's form; comparing it with the file is this one command.)

**`05-broken-on-purpose.scifx`**: four mistakes, so you can watch each get
caught and fix them one at a time:

- a `kind` of `"probably"`, which is not one of the four
- a value with no `kind` at all (a warning, not an error, in 0.1)
- `"hash": "sha256:9f3a71b4c21e"`: a twelve-character display abbreviation in
  a field that claims to be a fingerprint
- `scifx://has space/in-authority`: a malformed identifier (an authority is
  32 characters derived from a key, and never contains a space)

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
