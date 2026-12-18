# A five-minute tour

For developers. You need Python 3.9 or later and git. Every command here was run
on Windows PowerShell and in a POSIX shell, with `scifx` 0.1.1. The outputs are copied
from those runs, trimmed where marked. On a console that is not UTF-8, the ` · `
between counts prints as `, `.

Where Windows and Linux or macOS differ, both are given.

## 1. Install

```
git clone https://github.com/scifx-format/scifx
cd scifx
python -m venv .venv
```

Linux or macOS:

```
source .venv/bin/activate
```

Windows PowerShell (if scripts are blocked, run
`Set-ExecutionPolicy -Scope Process Bypass` first; it lasts for this window only):

```
.venv\Scripts\Activate.ps1
```

Then:

```
pip install scifx
scifx --version
```

```
scifx 0.1.1
```

The clone is for the examples. The package is the same one PyPI serves. If the
`scifx` command is not found, `python -m scifx` does the same.

## 2. Check the examples

```
scifx check examples/
```

```
ok    01-smallest.scifx
ok    02-a-thing.scifx
ok    03-a-document.scifx
ok    04-its-files.scifx
FAIL  05-broken-on-purpose.scifx
        error /description/colour/kind           'probably' is not one of declared, derived, measured, witnessed
        error /description/manual/hash           not a full sha256 fingerprint
        error /description/part_of/id            not a well-formed scifx identifier
        warn  /description/weight_kg             a value with no `kind` -- how is it known?
ok    06-a-bicycle.scifx
ok    07-a-door.scifx
ok    08-a-green-door.scifx
ok    defs/door.interior@1.0.0.scifx
ok    door/door-sensor.scifx
ok    door/smart-lock.scifx

11 file(s) · 10 clean · 3 error(s) · 1 warning(s)
```

Ten pass: one of them is the blueprint that 07 and 08 are built to, and two are the
smart lock and the sensor in 07's history. `05` is broken on purpose, so the command exits with 1. `check` tests
shape: the schema, and the rules a schema cannot express. It cannot tell you whether
a record is true.

## 3. Look at a record

```
scifx show examples/06-a-bicycle.scifx
```

```
Touring bicycle
scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/t9vm3x5r
scifx 0.1 · no profile

how 8 fact(s) are known
  witnessed    4  ####
  measured     1  #
  derived      1  #
  declared     2  ##
```

Open the file in an editor and read it; it is short. The frame number is
`witnessed` off the frame. The model year is the seller's word, so it is `declared`.
The weight is `measured`, and says what weighed it. The wheel circumference is
`derived` from the tyre size, and says how. When the bike was first sold is not
known, and the record says so, with a reason.

Two files sit next to it: a repair receipt and the bike's history. The record
points at each by path and fingerprint. [examples/README.md](../examples/README.md)
walks through all eight records.

## 4. Change one fact

Open `examples/06-a-bicycle.scifx` in any editor. Change the weight from `13.4` to
`12.9` and save. Then:

```
scifx check examples/06-a-bicycle.scifx
```

```
FAIL  examples/06-a-bicycle.scifx
        error /seal                              the record does not match its seal: it changed after it was sealed

1 file(s) · 0 clean · 1 error(s) · 0 warning(s)
```

The seal is a fingerprint of the whole record. Any change to any member breaks it.

## 5. Reseal

```
scifx seal examples/06-a-bicycle.scifx
scifx check examples/06-a-bicycle.scifx
```

```
sha256:617103a40f61b4cc126e772b8cebe66f93dbf120fe19fabd03c532db08932ffe
ok    examples/06-a-bicycle.scifx

1 file(s) · 1 clean · 0 error(s) · 0 warning(s)
```

You get the same hash. The seal hashes the record's canonical form without the seal
itself, so spacing, key order and the time of sealing do not change it.

The seal now vouches for 12.9 kg. It says the record has not changed since it was
sealed. It does not say who sealed it, or that the bicycle weighs 12.9 kg. In 0.2 the
seal is planned to carry a signature.

Put the file back:

```
git checkout -- examples/06-a-bicycle.scifx
```

## 6. Check a fingerprint by hand

The record holds the receipt's sha256. Print it:

```
python -c "import json; print(json.load(open('examples/06-a-bicycle.scifx', encoding='utf-8'))['description']['repair_receipt']['hash'])"
```

```
sha256:4c74e030f00562449225b76c840d33ea1a729c24b473c57b33d7a8b8a273c0cd
```

Now hash the file yourself. Linux:

```
sha256sum examples/bike-service-receipt.txt
```

```
4c74e030f00562449225b76c840d33ea1a729c24b473c57b33d7a8b8a273c0cd  examples/bike-service-receipt.txt
```

macOS: `shasum -a 256 examples/bike-service-receipt.txt`, same output.

Windows PowerShell:

```
(Get-FileHash examples/bike-service-receipt.txt).Hash.ToLower()
```

```
4c74e030f00562449225b76c840d33ea1a729c24b473c57b33d7a8b8a273c0cd
```

They match. Change one character in the receipt and they stop matching. `scifx
check` checks that a fingerprint is well formed; it does not open the file.
`scifx verify` does open it, and does this for every file a record points at (step 7).

The bike's history is a ledger: one line per entry, each carrying the hash of the
line before. Check its links:

```
python -c "import scifx; print(scifx.ledger.verify('examples/bike-history.ndjson'))"
```

```
{'ok': True, 'entries': 10, 'head': 'sha256:1f2d0046a25362c2a5382c1773f294c42e52ede8ab6253e0f08ae9a8a2befdbe'}
```

## 7. A thing with many files: the door (optional)

A door can have a glTF file, a USD file and an IFC file. scifx does not replace any of
them, and does not read inside them. The record says which files exist, which are
current, and how each was made.

```
scifx show examples/07-a-door.scifx
```

```
Interior door
scifx://53qeido4ns5m3lgikqngr3hqvklgyaws/w4kd8n2t
scifx 0.1 · no profile

how 7 fact(s) are known
  witnessed    3  ###
  measured     1  #
  derived      1  #
  declared     2  ##
```

The height and width are `declared`, and made up. The thickness is `measured`. The
shape, a plain slab, is `derived` from the three sizes by `examples/door/make_door.py`,
which reads the record and writes the three files. It gives all three the same
made-up oak colour; the colour is not a fact in the record. The record lists each
file under `projections`, by path and fingerprint. Its history, a ledger like the
bicycle's, is one more file: `door/door-history.ndjson`. It tells, in relations, how
the door was made, hung, renovated with a new frame, given a smart lock and a
contact sensor, and sold.

Check every file the record points at:

```
scifx verify examples/07-a-door.scifx
```

```
seal     ok       the record matches its seal
ok       door/make_door.py
ok       door/door.gltf
ok       door/door.usda
ok       door/door.ifc
CHANGED  door/door-old.usda
           recorded  sha256:62dfe5b647577075ccfb0e87c8cc47bd10612c7bf42d021734688699d90c505e
           on disk   sha256:2f8306049e8e7ad382fa67f3f588baa685494ab793a3ab0362784bb772a7440d
ok       door/door-history.ndjson

6 file(s) · 5 ok · 1 changed · 0 missing
```

The record still matches its seal, so the fingerprints in it are the ones that were
recorded. The script, three files and the history match. `door-old.usda` does not: somebody
changed its height by hand after it was recorded, and nobody updated the record. The
file is no longer the one the record describes. `verify` says that; it does not say
what changed. 0.1 has no way for a record to mark a file stale, so the fingerprint is
how you find out. Because a file changed, the command exits with 1.

`verify` reads paths relative to the record's folder, and refuses any path that leaves
it (`..` or an absolute path).

Check it yourself. Print the fingerprints the record holds:

```
python -c "import json; p = json.load(open('examples/07-a-door.scifx', encoding='utf-8'))['description']['projections']; [print(v['hash'][7:] + '  examples/' + v['path']) for v in p.values()]"
```

```
e4d4beb90975f200c367f613b081d407f14923b9d962e4c74962989d33e0e038  examples/door/door.gltf
62dfe5b647577075ccfb0e87c8cc47bd10612c7bf42d021734688699d90c505e  examples/door/door.usda
345fa93d511a47556822a6c978fb88a37e6dcf5cda041e48cb95c283eae8b62f  examples/door/door.ifc
62dfe5b647577075ccfb0e87c8cc47bd10612c7bf42d021734688699d90c505e  examples/door/door-old.usda
```

Now hash the files. Linux: `sha256sum examples/door/door*.*`. macOS:
`shasum -a 256 examples/door/door*.*`. Windows PowerShell:

```
foreach ($f in 'door.gltf','door.usda','door.ifc','door-old.usda') { (Get-FileHash examples/door/$f).Hash.ToLower() + "  examples/door/$f" }
```

```
e4d4beb90975f200c367f613b081d407f14923b9d962e4c74962989d33e0e038  examples/door/door.gltf
62dfe5b647577075ccfb0e87c8cc47bd10612c7bf42d021734688699d90c505e  examples/door/door.usda
345fa93d511a47556822a6c978fb88a37e6dcf5cda041e48cb95c283eae8b62f  examples/door/door.ifc
2f8306049e8e7ad382fa67f3f588baa685494ab793a3ab0362784bb772a7440d  examples/door/door-old.usda
```

The same answer: three match, `door-old.usda` does not.

The three current files can be made again from the record:

```
python examples/door/make_door.py
```

```
sha256:e4d4beb90975f200c367f613b081d407f14923b9d962e4c74962989d33e0e038  door.gltf
sha256:62dfe5b647577075ccfb0e87c8cc47bd10612c7bf42d021734688699d90c505e  door.usda
sha256:345fa93d511a47556822a6c978fb88a37e6dcf5cda041e48cb95c283eae8b62f  door.ifc
```

Same bytes, same fingerprints.

## 8. Make your own ids

Every example id begins with `53qeido4ns5m3lgikqngr3hqvklgyaws`, an example
authority whose private key is published, so it belongs to nobody. Make your own,
in a folder outside the clone:

```
scifx key new ../my-keys
```

```
yb4oulp7qsvwl4loclmbquvunzze5w3c

Written to ../my-keys. Move recovery-key.pem offline, to two places, now.
```

Yours will differ. Those 32 characters are your authority, derived from your first
key. Every id you issue is `scifx://<your authority>/<path>`, and stays valid when
the key changes. Pick paths that say nothing about the thing: no names, places or
owners.

```
scifx key show ../my-keys
```

```
yb4oulp7qsvwl4loclmbquvunzze5w3c
1 key event(s); key in force 16c64b950707ceef
current-key.pem   is the key in force
recovery-key.pem  is the committed next key. Move it offline.
```

The folder holds two private keys, unencrypted. Keep it out of git.

## 9. Read next

- [README: what 0.1 does not do yet](../README.md#what-01-does-not-do-yet)
- [docs/SPEC.md](SPEC.md): the format, section by section
- [docs/GUARANTEES.md](GUARANTEES.md): what the format commits never to do
- [examples/README.md](../examples/README.md): the eight examples, one by one
