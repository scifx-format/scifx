# -*- coding: utf-8 -*-
"""Tests for the scifx package. Standard library only: python -m unittest discover -s tests"""
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import scifx
from scifx import keys, ledger, rel
from scifx.cli import main

# Two example keys. Their private halves are published right here, so they belong to
# nobody: never use them for anything real. Make your own with `scifx key new`.
EXAMPLE_SEED = hashlib.sha256(b"scifx example key: published, throwaway, never use").digest()
EXAMPLE2_SEED = hashlib.sha256(b"scifx example key 2: published, throwaway, never use").digest()
A = "53qeido4ns5m3lgikqngr3hqvklgyaws"      # the authority EXAMPLE_SEED derives
B = "umvh4vhxvaz3dkkcqzvu4dvqwhh6dyao"      # the authority EXAMPLE2_SEED derives
DOMAIN = "example.org"                     # a domain: never an authority, only an alias
AT = "2026-12-07T12:00:00Z"

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(os.path.dirname(HERE), "examples")
SCHEMAS = os.path.join(os.path.dirname(scifx.__file__), "schemas")


def ex(name):
    return os.path.join(EXAMPLES, name)


class Examples(unittest.TestCase):
    def test_good_examples_are_clean(self):
        for n in ("01-smallest", "02-a-thing", "03-a-document", "04-its-files",
                  "06-a-bicycle", "07-a-door", "08-a-green-door",
                  "defs/door.interior@1.0.0", "door/smart-lock", "door/door-sensor"):
            with self.subTest(n):
                self.assertEqual(scifx.validate_path(ex(n + ".scifx")), [])

    def test_bicycle_files_match_their_fingerprints(self):
        from scifx.hashes import fingerprint_bytes
        with open(ex("06-a-bicycle.scifx"), encoding="utf-8") as fh:
            bike = json.load(fh)
        self.assertEqual(scifx.check_seal(bike)[0], "ok")
        for word, slot in (("description", "repair_receipt"), ("history", "ledger")):
            r = bike[word][slot]
            with self.subTest(slot), open(ex(r["at"]), "rb") as fh:
                self.assertEqual(r["hash_of"], "bytes")
                self.assertEqual(fingerprint_bytes(fh.read()), r["hash"])

    def test_bicycle_history_is_a_good_ledger(self):
        path = ex("bike-history.ndjson")
        v = ledger.verify(path)
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["entries"], 10)
        edges = rel.fold(ledger.read(path))
        for e in edges.values():
            self.assertEqual(rel.problems(e), [])
        owners = [e["to"] for e in edges.values()
                  if e["rel"] == "owned_by" and rel.is_active(e)]
        self.assertEqual(owners, ["scifx://%s/h5pw2m8c" % A])   # sold on

    def test_door_projections_current_and_stale(self):
        from scifx.hashes import fingerprint_bytes
        with open(ex("07-a-door.scifx"), encoding="utf-8") as fh:
            door = json.load(fh)
        self.assertEqual(scifx.check_seal(door)[0], "ok")
        made = {}
        for name, p in door["description"]["projections"].items():
            with open(ex(p["path"]), "rb") as fh:
                made[name] = fingerprint_bytes(fh.read()) == p["hash"]
        # three current files match; the old one was edited after it was recorded
        self.assertEqual(made, {"gltf": True, "usd": True, "ifc": True, "usd_old": False})
        g = door["description"]["generator"]
        with open(ex(g["at"]), "rb") as fh:
            self.assertEqual(fingerprint_bytes(fh.read()), g["hash"])

    def test_door_history_is_a_good_ledger(self):
        from scifx.hashes import fingerprint_bytes
        with open(ex("07-a-door.scifx"), encoding="utf-8") as fh:
            door = json.load(fh)
        r = door["history"]["ledger"]
        path = ex(r["at"])
        with open(path, "rb") as fh:
            self.assertEqual((r["hash_of"], fingerprint_bytes(fh.read())), ("bytes", r["hash"]))
        v = ledger.verify(path)
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["entries"], 15)
        entries = ledger.read(path)
        self.assertEqual({e["type"] for e in entries}, {"edge.set", "edge.ended"})
        stamps = [e["recorded_at"] for e in entries]
        self.assertEqual(stamps, sorted(stamps))                      # told in time order
        edges = rel.fold(entries)
        for e in edges.values():
            self.assertEqual(rel.problems(e), [])
        d = door["id"]
        lock1, lock2 = "scifx://%s/w2vr9a2w" % A, "scifx://%s/g9cb8s4a" % A
        frame1, frame2 = "scifx://%s/k4rd7w2m" % A, "scifx://%s/t8mc3x6b" % A
        sensor = "scifx://%s/p6hz9v3q" % A
        active = [(e["rel"], e["from"], e["to"]) for e in edges.values() if rel.is_active(e)]
        ended = [(e["rel"], e["from"], e["to"]) for e in edges.values() if not rel.is_active(e)]
        # the old frame's and the old lock's edges are ended, and kept; each is replaced
        self.assertEqual(ended, [("part_of", frame1, d), ("part_of", lock1, d),
                                 ("owned_by", d, "scifx://%s/y7fe4z6h" % A)])
        self.assertIn(("replaces", frame2, frame1), active)
        self.assertIn(("part_of", frame2, d), active)
        self.assertIn(("replaces", lock2, lock1), active)
        self.assertIn(("part_of", lock2, d), active)
        self.assertEqual([t for t in active if t[0] == "observes"], [("observes", sensor, d)])
        self.assertEqual(rel.VOCAB["observes"]["inverse"], "observed_by")
        self.assertIn(("in", d, "scifx://%s/a6qk9m6y" % A), active)
        self.assertEqual(sorted(f for r_, f, to in active if r_ == "part_of"), [lock2, frame2])
        owners = [to for r_, f, to in active if r_ == "owned_by"]
        self.assertEqual(owners, ["scifx://%s/n8xt8x4f" % A])        # sold on
        self.assertEqual([e["says"] for e in edges.values() if e["rel"] == "other"],
                         ["was designed by", "was made by"])
        # the smart lock and the sensor have small sealed records of their own
        for name, thing, entity in (("smart-lock", lock2, "lock.hall_door"),
                                    ("door-sensor", sensor, "binary_sensor.hall_door")):
            with self.subTest(name), open(ex("door/%s.scifx" % name), encoding="utf-8") as fh:
                r = json.load(fh)
                self.assertEqual(scifx.check_seal(r)[0], "ok")
                self.assertEqual(r["id"], thing)
                self.assertEqual(r["identity"]["ha_entity"],
                                 dict(r["identity"]["ha_entity"], value=entity, kind="declared"))

    def test_green_door_is_built_from_the_blueprint(self):
        from scifx.hashes import fingerprint
        with open(ex("08-a-green-door.scifx"), encoding="utf-8") as fh:
            green = json.load(fh)
        with open(ex("07-a-door.scifx"), encoding="utf-8") as fh:
            door = json.load(fh)
        bp_path = ex("defs/door.interior@1.0.0.scifx")
        with open(bp_path, encoding="utf-8") as fh:
            blueprint = json.load(fh)
        self.assertEqual(scifx.check_seal(green)[0], "ok")
        self.assertEqual(scifx.check_seal(blueprint)[0], "ok")
        # its own thing, of the same authority, built to the definition 07 names
        self.assertNotEqual(green["id"], door["id"])
        self.assertEqual(scifx.parse(green["id"])[0], A)
        self.assertEqual(green["def"], door["def"])
        self.assertEqual(green["def"], blueprint["id"])
        self.assertTrue(scifx.is_definition(green["def"]))
        # it says nothing of its own but the reference: the whole description
        self.assertEqual(sorted(green), ["def", "description", "id", "kind", "name",
                                         "scifx", "seal"])
        r = green["description"]
        _, path, fragment = scifx.parse(r["ref"])
        self.assertEqual(scifx.absolute("scifx:/" + path, A), blueprint["id"])
        self.assertEqual(fragment, "description")
        self.assertEqual(r["hash_of"], "canonical")
        self.assertEqual(fingerprint(blueprint), r["hash"])
        self.assertEqual(os.path.normpath(ex(r["at"])), os.path.normpath(bp_path))
        # it overrides two facts, and nothing else
        self.assertEqual(sorted(r["overrides"]), ["finish", "width_mm"])

        def merge(base, top):                   # SPEC section 4.2
            if not (isinstance(base, dict) and isinstance(top, dict)):
                return top
            out = dict(base)
            for k, v in top.items():
                out[k] = merge(base.get(k), v) if k in base else v
            return out

        made = merge(blueprint["description"], r["overrides"])
        self.assertEqual(made["width_mm"], r["overrides"]["width_mm"])    # nothing leaks in
        self.assertEqual(made["finish"], r["overrides"]["finish"])
        self.assertEqual(made["width_mm"]["value"], 700)
        self.assertTrue(made["finish"]["value"].startswith("green"))
        for k in ("height_mm", "thickness_mm"):
            self.assertEqual(made[k], blueprint["description"][k])        # inherited
        self.assertEqual(sorted(made), ["finish", "height_mm", "thickness_mm", "width_mm"])

    def test_door_script_makes_the_same_bytes(self):
        import subprocess
        import sys
        names = ("door.gltf", "door.usda", "door.ifc")
        tmp = tempfile.mkdtemp()
        try:
            os.mkdir(os.path.join(tmp, "door"))
            shutil.copy(ex("07-a-door.scifx"), tmp)
            shutil.copy(ex("door/make_door.py"), os.path.join(tmp, "door"))
            subprocess.run([sys.executable, os.path.join(tmp, "door", "make_door.py")],
                           check=True, stdout=subprocess.DEVNULL)
            for n in names:
                with self.subTest(n), open(ex("door/" + n), "rb") as a,                         open(os.path.join(tmp, "door", n), "rb") as b:
                    self.assertEqual(a.read(), b.read())
        finally:
            shutil.rmtree(tmp)

    def test_door_gltf_is_well_formed(self):
        import base64
        import struct
        with open(ex("door/door.gltf"), encoding="utf-8") as fh:
            g = json.load(fh)
        self.assertEqual(g["asset"]["version"], "2.0")
        buf = g["buffers"][0]
        prefix = "data:application/octet-stream;base64,"
        self.assertTrue(buf["uri"].startswith(prefix))
        data = base64.b64decode(buf["uri"][len(prefix):])
        self.assertEqual(len(data), buf["byteLength"])
        for v in g["bufferViews"]:
            self.assertLessEqual(v["byteOffset"] + v["byteLength"], len(data))
        pos = g["accessors"][0]
        view = g["bufferViews"][pos["bufferView"]]
        xyz = struct.unpack_from("<%df" % (3 * pos["count"]), data, view["byteOffset"])
        for k in range(3):
            self.assertEqual(min(xyz[k::3]), pos["min"][k])
            self.assertEqual(max(xyz[k::3]), pos["max"][k])
        # the box is the record's size, in metres (float32)
        self.assertEqual([round(x, 6) for x in pos["max"]], [0.826, 2.04, 0.04])
        # one plain oak material, on the slab
        prim = g["meshes"][0]["primitives"][0]
        pbr = g["materials"][prim["material"]]["pbrMetallicRoughness"]
        self.assertEqual(pbr["baseColorFactor"], [0.4342, 0.1946, 0.0685, 1.0])
        self.assertEqual((pbr["metallicFactor"], pbr["roughnessFactor"]), (0.0, 0.7))

    def test_broken_example_is_caught(self):
        f = scifx.validate_path(ex("05-broken-on-purpose.scifx"))
        errors = sorted(x.where for x in f if x.level == "error")
        warns = [x.where for x in f if x.level == "warn"]
        self.assertEqual(errors, [
            "/description/colour/kind",
            "/description/manual/hash",
            "/description/part_of/id",
        ])
        self.assertEqual(warns, ["/description/weight_kg"])

    def test_cli_exit_codes(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["check", ex("01-smallest.scifx")]), 0)
            self.assertEqual(main(["check", EXAMPLES]), 1)
            self.assertEqual(main(["show", ex("02-a-thing.scifx")]), 0)
        empty = tempfile.mkdtemp()
        try:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["check", empty]), 2)
        finally:
            shutil.rmtree(empty)


class Verify(unittest.TestCase):
    """`scifx verify`: open every file a record points at and compare fingerprints."""

    def states(self, name):
        from scifx import verify
        with open(ex(name), encoding="utf-8") as fh:
            rec = json.load(fh)
        return [(r.state, r.path) for r in verify.verify(rec, EXAMPLES)]

    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["verify"] + list(argv))
        return code, out.getvalue()

    def test_door_three_ok_one_changed(self):
        self.assertEqual(self.states("07-a-door.scifx"), [
            ("ok", "door/make_door.py"),
            ("ok", "door/door.gltf"),
            ("ok", "door/door.usda"),
            ("ok", "door/door.ifc"),
            ("CHANGED", "door/door-old.usda"),
            ("ok", "door/door-history.ndjson"),
        ])
        code, out = self.run_cli(ex("07-a-door.scifx"))
        self.assertEqual(code, 1)
        self.assertIn("seal     ok", out)
        self.assertIn("CHANGED  door/door-old.usda", out)
        self.assertIn("on disk   sha256:", out)
        self.assertTrue(out.rstrip().endswith("6 file(s) \u00b7 5 ok \u00b7 1 changed \u00b7 0 missing"))

    def test_phone_and_bicycle_all_ok(self):
        self.assertEqual(self.states("04-its-files.scifx"),
                         [("ok", "phone-sheet.txt"), ("pending", "phone-label.png")])
        self.assertEqual(self.states("06-a-bicycle.scifx"),
                         [("ok", "bike-service-receipt.txt"), ("ok", "bike-history.ndjson")])
        for n in ("04-its-files.scifx", "06-a-bicycle.scifx"):
            with self.subTest(n):
                self.assertEqual(self.run_cli(ex(n))[0], 0)

    def test_green_door_its_blueprint_ok(self):
        self.assertEqual(self.states("08-a-green-door.scifx"),
                         [("ok", "defs/door.interior@1.0.0.scifx")])
        self.assertEqual(self.run_cli(ex("08-a-green-door.scifx"))[0], 0)

    def test_nothing_to_verify(self):
        self.assertEqual(self.run_cli(ex("01-smallest.scifx"))[0], 2)

    def in_folder(self, rec, files=None):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        for name, data in (files or {}).items():
            path = os.path.join(d, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
        p = os.path.join(d, "r.scifx")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        return p

    def test_changed_missing_and_canonical(self):
        from scifx.hashes import fingerprint, fingerprint_bytes
        doc = {"b": 1, "a": [True, None, "\u00e9"]}
        rec = record(description={
            "manual": {"ref": "scifx:/m1", "at": "docs/manual.txt",
                       "hash": fingerprint_bytes(b"one"), "hash_of": "bytes", "kind": "declared"},
            "gone": {"ref": "scifx:/m2", "at": "gone.txt",
                     "hash": fingerprint_bytes(b"x"), "hash_of": "bytes", "kind": "declared"},
            "doc": {"ref": "scifx:/m3", "at": "doc.json",
                    "hash": fingerprint(doc), "hash_of": "canonical", "kind": "declared"},
            "projections": {"sheet": {"path": "sheet.txt", "status": "built",
                                      "hash": "blake3:" + "c" * 64}},
        })
        p = self.in_folder(rec, {"docs/manual.txt": b"two", "sheet.txt": b"s",
                                 "doc.json": json.dumps(doc, indent=4).encode("utf-8")})
        code, out = self.run_cli(p)
        self.assertEqual(code, 1)
        lines = out.splitlines()
        self.assertIn("CHANGED  docs/manual.txt", lines)
        self.assertIn("missing  gone.txt", lines)
        self.assertIn("ok       doc.json", lines)           # canonical: spacing does not matter
        self.assertIn("unchecked sheet.txt", lines)

    def test_paths_may_not_leave_the_folder(self):
        from scifx import verify
        for bad in ("../outside.txt", "a/../../outside.txt", "/etc/passwd", "C:/x.txt",
                    "C:x.txt", "\\\\server\\share\\x", "a\\..\\..\\x"):
            with self.subTest(bad):
                self.assertTrue(verify.escapes(bad))
                rec = record(description={"f": {"ref": "scifx:/f", "at": bad,
                                                "hash": "sha256:" + "a" * 64,
                                                "hash_of": "bytes", "kind": "declared"}})
                code, out = self.run_cli(self.in_folder(rec))
                self.assertEqual(code, 1)
                self.assertIn("refused  " + bad, out)
        for good in ("x.txt", "door/door.usda", "./x.txt", "a/./b"):
            with self.subTest(good):
                self.assertEqual(verify.escapes(good), "")

    def test_a_broken_seal_fails(self):
        with open(ex("07-a-door.scifx"), encoding="utf-8") as fh:
            door = json.load(fh)
        door["name"] = "Another door"
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        shutil.copytree(ex("door"), os.path.join(d, "door"))
        p = os.path.join(d, "07.scifx")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(door, fh)
        code, out = self.run_cli(p)
        self.assertEqual(code, 1)
        self.assertIn("SEAL     BROKEN", out)


class NotJsonNumbers(unittest.TestCase):
    """NaN and Infinity are not JSON and have no canonical form (SPEC section 11)."""

    def test_canonical_and_seal_refuse_them(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    ledger.canonical({"v": bad})
                with self.assertRaises(ValueError):
                    scifx.seal(record(description={"w": {"value": bad, "kind": "measured"}}), at=AT)

    def test_check_and_seal_commands_refuse_them(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, "r.scifx")
        text = '{"scifx": "0.1", "description": {"w": {"value": NaN, "kind": "measured"}}}'
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        f = scifx.validate_path(p)
        self.assertEqual([(x.level, x.where) for x in f], [("error", "(file)")])
        self.assertIn("NaN is not JSON", f[0].message)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["seal", p]), 2)
        with open(p, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), text)                    # left as it was

    def test_ledger_refuses_them(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        with self.assertRaises(ValueError):
            ledger.append(os.path.join(d, "l.ndjson"), {"type": "note", "v": float("nan")})


class Output(unittest.TestCase):
    def test_a_console_that_is_not_utf8_never_fails(self):
        import sys
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="ascii", newline="\n")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, "r.scifx")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(record(name="Caf\u00e9 \u00b7 \u732b",
                             description={"h": {"value": 1, "kind": "measured"}}), fh)
        old = sys.stdout
        sys.stdout = stream
        try:
            self.assertEqual(main(["show", p]), 0)
            self.assertEqual(main(["check", p]), 0)
        finally:
            sys.stdout = old
        stream.flush()
        out = raw.getvalue().decode("ascii")
        self.assertIn("Caf? ? ?", out)
        self.assertIn("scifx 0.1, no profile", out)
        self.assertIn("1 file(s), 1 clean, 0 error(s), 0 warning(s)", out)
        import scifx.cli
        self.assertEqual(scifx.cli.DOT, " \u00b7 ")             # put back afterwards


class Schemas(unittest.TestCase):
    def test_schemas_are_valid_draft_2020_12(self):
        from jsonschema import Draft202012Validator
        names = sorted(n for n in os.listdir(SCHEMAS) if n.endswith(".schema.json"))
        self.assertEqual(names, ["scifx-0.1.schema.json", "scifx-grant-0.1.schema.json",
                                 "scifx-rel-0.1.schema.json"])
        for n in names:
            with self.subTest(n):
                with open(os.path.join(SCHEMAS, n), encoding="utf-8") as fh:
                    s = json.load(fh)
                Draft202012Validator.check_schema(s)
                self.assertEqual(s["$id"], "https://scifx.com/schemas/" + n)


def record(**kw):
    r = {"scifx": "0.1", "id": "scifx://%s/x7k2" % A}
    r.update(kw)
    return r


def check(rec):
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "r.scifx")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        return [(f.level, f.where) for f in scifx.validate_path(p)]
    finally:
        shutil.rmtree(d)


class Records(unittest.TestCase):
    def test_scifx_is_required_and_is_0_1(self):
        self.assertEqual(check(record()), [])
        self.assertTrue(check({"id": "scifx://%s/x7k2" % A}))
        self.assertTrue(check(record(scifx="1.0")))

    def test_id_is_absolute_and_key_derived(self):
        self.assertTrue(check(record(id="scifx:/x7k2")))
        self.assertTrue(check(record(id="https://example.org/x7k2")))
        self.assertTrue(check(record(id="scifx://%s/x7k2" % DOMAIN)))      # a domain is never an authority
        self.assertTrue(check(record(id="scifx://%s/x7k2" % A.upper())))
        self.assertTrue(check(record(id="scifx://%s/x7k2" % A[:31])))

    def test_def_is_a_definition_id(self):
        good = "scifx://%s/defs/assembly.door@1.0.0" % A
        self.assertEqual(check(record(profile=good, **{"def": good})), [])
        for bad in ("assembly.door@1.0.0", "scifx://%s/x7k2" % A,
                    "scifx://%s/defs/assembly.door" % A):
            with self.subTest(bad):
                self.assertTrue(check(record(**{"def": bad})))

    def test_the_four_words(self):
        self.assertEqual(check(record(identity={}, description={}, permissions={},
                                      history={}, **{"x-example:extra": {}})), [])
        for other in ("documents", "access", "colour"):
            with self.subTest(other):
                self.assertTrue(check(record(**{other: {}})))

    def test_slot_reference(self):
        ref = {"ref": "scifx:/x7k2/documents", "at": "records/documents.json",
               "hash": "sha256:" + "a" * 64, "hash_of": "canonical", "kind": "declared"}
        for word in ("identity", "description", "permissions", "history"):
            with self.subTest(word):
                self.assertEqual(check(record(**{word: {"documents": ref}})), [])
        self.assertEqual(check(record(permissions=ref)), [])          # a whole word as a reference
        no_at = {k: v for k, v in ref.items() if k != "at"}
        self.assertEqual(check(record(description={"documents": no_at})), [])
        for bad in (dict(ref, ref="scifx://bad host/x"), dict(ref, ref="records/documents.json"),
                    {k: v for k, v in ref.items() if k != "hash"}):
            with self.subTest(bad):
                self.assertTrue(check(record(description={"documents": bad})))

    def test_sha256_is_named(self):
        def proj(h):
            return record(description={"projections": {"sheet": {"path": "sheet.pdf", "hash": h}}})
        self.assertEqual(check(proj("sha256:" + "b" * 64)), [])
        self.assertEqual(check(proj(None)), [])
        for bad in ("b" * 64, "sha256:" + "b" * 12, "sha256:" + "B" * 64):
            with self.subTest(bad):
                self.assertIn("error", [lvl for lvl, _ in check(proj(bad))])

    def test_unknown_algorithm_is_reported_unchecked(self):
        got = check(record(description={"projections": {"sheet": {"path": "sheet.pdf",
                                                                 "hash": "blake3:" + "c" * 64}}}))
        self.assertEqual(got, [("warn", "/description/projections/sheet/hash")])

    def test_a_newer_record_is_newer_not_malformed(self):
        self.assertEqual(check(record(scifx="0.2", rooms={"whatever": 1})), [("warn", "/scifx")])
        self.assertIn("error", [lvl for lvl, _ in check(record(scifx="banana"))])


class Seal(unittest.TestCase):
    def test_round_trip(self):
        r = scifx.seal(record(name="Front door", description={"height_mm": {"value": 2032, "kind": "measured"}}),
                       at=AT)
        self.assertTrue(r["seal"]["hash"].startswith("sha256:"))
        self.assertEqual(r["seal"]["at"], AT)
        self.assertEqual(scifx.check_seal(r)[0], "ok")
        self.assertEqual(check(r), [])
        # the rule: take the seal out, hash the canonical form of what is left
        rest = {k: v for k, v in r.items() if k != "seal"}
        self.assertEqual(r["seal"]["hash"],
                         "sha256:" + hashlib.sha256(ledger.canonical(rest)).hexdigest())
        again = scifx.seal(json.loads(json.dumps(r)), at=AT)
        self.assertEqual(again, r)                                    # sealing twice changes nothing

    def test_tamper(self):
        r = scifx.seal(record(name="Front door"), at=AT)
        r["name"] = "Back door"
        self.assertEqual(scifx.check_seal(r)[0], "broken")
        self.assertEqual(check(r), [("error", "/seal")])

    def test_seal_allows_only_hash_and_at(self):
        r = scifx.seal(record(), at=AT)
        r["seal"]["sig"] = "x"
        self.assertTrue(check(r))

    def test_unknown_algorithm_is_reported_unchecked(self):
        r = record()
        r["seal"] = {"hash": "blake3:" + "d" * 64, "at": AT}
        self.assertEqual(scifx.check_seal(r)[0], "unchecked")
        self.assertEqual([lvl for lvl, _ in check(r)], ["warn"])

    def test_unknown_member_kept(self):
        r = record(description={"x-acme:colour": {"rgb": [1, 2, 3]}, "newer_thing": [1]},
                   **{"x-acme:note": "kept"})
        r["future_member"] = {"from": "0.2"}
        out = scifx.seal(r, at=AT)
        self.assertEqual(list(out), list(r) + ["seal"])
        for k, v in r.items():
            self.assertEqual(out[k], v)
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "r.scifx")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(r, fh)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["seal", p]), 0)
            with open(p, encoding="utf-8") as fh:
                back = json.load(fh)
            self.assertEqual({k: v for k, v in back.items() if k != "seal"}, r)
            self.assertEqual(scifx.check_seal(back)[0], "ok")
        finally:
            shutil.rmtree(d)


class Identifiers(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(scifx.parse("scifx://%s/h2xw9r5d#locked" % A), (A, "h2xw9r5d", "locked"))
        self.assertEqual(scifx.parse("scifx:/h2xw9r5d"), (None, "h2xw9r5d", ""))
        self.assertIsNone(scifx.parse("https://example.org/x"))
        self.assertIsNone(scifx.parse("scifx://has space/x"))

    def test_is_definition(self):
        self.assertTrue(scifx.is_definition("scifx://%s/defs/part.door-slab@1.0.0" % A))
        self.assertFalse(scifx.is_definition("scifx://%s/h2xw9r5d" % A))
        self.assertFalse(scifx.is_definition("scifx:/defs/part.door-slab@1.0.0"))

    def test_relative(self):
        self.assertEqual(scifx.absolute("scifx:/x", A), "scifx://%s/x" % A)
        self.assertEqual(scifx.relative("scifx://%s/x" % A, A), "scifx:/x")
        self.assertIsNone(scifx.relative("scifx://%s/x" % B, A))

    def test_examples_use_the_example_authority(self):
        for n in sorted(os.listdir(EXAMPLES)):
            if n.endswith(".scifx"):
                with open(ex(n), encoding="utf-8") as fh:
                    self.assertTrue(json.load(fh)["id"].startswith("scifx://%s/" % A), n)


def key(seed):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    return Ed25519PrivateKey.from_private_bytes(seed)



class Keys(unittest.TestCase):
    def test_derivation(self):
        # Reference values computed with the home application's own derivation, an
        # independent implementation, from the same keys.
        self.assertEqual(keys.authority(keys.pub_of(key(bytes(range(32))))),
                         "2ei5u4sfechdj5ae2j6ttbch3tngrq24")
        self.assertEqual(keys.authority(keys.pub_of(key(EXAMPLE_SEED))), A)
        self.assertEqual(keys.authority(keys.pub_of(key(EXAMPLE2_SEED))), B)
        with self.assertRaises(ValueError):
            keys.authority(b"short")

    def log(self):
        k0, k1, k2 = key(EXAMPLE_SEED), key(EXAMPLE2_SEED), key(bytes(range(32)))
        ev = [keys.inception(k0, keys.pub_of(k1), at=AT)]
        ev.append(keys.rotation(ev, k1, keys.pub_of(k2), "routine", old_key=k0, at=AT))
        ev.append(keys.recommit(ev, k1, keys.pub_of(k0), at=AT))
        return ev, (k0, k1, k2)

    def test_a_good_log(self):
        ev, (k0, k1, k2) = self.log()
        self.assertEqual(ev[0]["next"], "sha256:" + hashlib.sha256(keys.pub_of(k1)).hexdigest())
        self.assertEqual(ev[1]["prev"], "sha256:" + hashlib.sha256(ledger.canonical(ev[0])).hexdigest())
        st = keys.verify_log(ev)
        self.assertEqual(st.authority, A)              # from the first key, forever
        self.assertEqual(st.pub, keys.pub_of(k1))      # the key in force
        self.assertEqual(st.n, 2)

    def test_bad_logs_are_refused(self):
        ev, (k0, k1, k2) = self.log()
        bad = {
            "empty": [],
            "first is not an inception": ev[1:],
            "out of order": [ev[0], ev[2], ev[1]],
        }
        e = json.loads(json.dumps(ev)); e[1]["prev"] = e[0]["sig"]
        bad["broken chain"] = e
        e = json.loads(json.dumps(ev)); e[0]["at"] = "2026-12-08T12:00:00Z"
        bad["edited after signing"] = e
        e = json.loads(json.dumps(ev)); e[1]["kid"] = "0" * 16
        bad["kid does not match"] = e
        e = json.loads(json.dumps(ev)); e[1]["type"] = "transfer"
        bad["unknown type"] = e
        e = json.loads(json.dumps(ev)); e[0]["prev"] = "x"
        bad["inception with prev"] = e
        for name, events in bad.items():
            with self.subTest(name):
                with self.assertRaises(ValueError):
                    keys.verify_log(events)

    def test_rotation_must_be_to_the_committed_key(self):
        k0, k1, k2 = key(EXAMPLE_SEED), key(EXAMPLE2_SEED), key(bytes(range(32)))
        ev = [keys.inception(k0, keys.pub_of(k1), at=AT)]
        with self.assertRaises(ValueError):
            keys.rotation(ev, k2, keys.pub_of(k0), "stolen", at=AT)
        # forged by hand, signed by the uncommitted key: still refused
        forged = {"n": 1, "type": "rotation", "kid": keys.kid_of(keys.pub_of(k2)),
                  "pub": keys.b64u(keys.pub_of(k2)), "next": keys.digest(keys.pub_of(k0)),
                  "prev": keys.event_hash(ev[0]), "why": "stolen", "at": AT}
        forged["sig"] = keys.b64u(k2.sign(keys.event_signing_input(forged)))
        with self.assertRaises(ValueError):
            keys.verify_log(ev + [forged])

    def test_recommit_needs_the_key_in_force(self):
        k0, k1, k2 = key(EXAMPLE_SEED), key(EXAMPLE2_SEED), key(bytes(range(32)))
        ev = [keys.inception(k0, keys.pub_of(k1), at=AT)]
        with self.assertRaises(ValueError):
            keys.recommit(ev, k2, keys.pub_of(k2), at=AT)

    def test_bad_old_signature_refused(self):
        ev, _ = self.log()
        ev[1]["sig_old"] = ev[1]["sig"]
        with self.assertRaises(ValueError):
            keys.verify_log(ev)


class Alias(unittest.TestCase):
    def setUp(self):
        self.k0, self.k1 = key(EXAMPLE_SEED), key(EXAMPLE2_SEED)
        self.ev = [keys.inception(self.k0, keys.pub_of(self.k1), at=AT)]

    def test_round_trip(self):
        st = keys.sign_alias(self.k0, self.ev, "Example.org", at=AT)
        self.assertEqual(st["alias"], "example.org")
        self.assertEqual(keys.verify_alias(st, "example.org"), A)

    def test_refused(self):
        st = keys.sign_alias(self.k0, self.ev, "example.org", at=AT)
        with self.assertRaises(ValueError):
            keys.verify_alias(st, "example.net")                 # fetched from elsewhere
        e = json.loads(json.dumps(st)); e["authority"] = B
        with self.assertRaises(ValueError):
            keys.verify_alias(e, "example.org")
        e = json.loads(json.dumps(st)); e["at"] = "2027-01-01T00:00:00Z"
        with self.assertRaises(ValueError):
            keys.verify_alias(e, "example.org")
        with self.assertRaises(ValueError):
            keys.sign_alias(self.k1, self.ev, "example.org")     # not the key in force
        with self.assertRaises(ValueError):
            keys.sign_alias(self.k0, self.ev, "not a domain")

    def test_rotated_away_key_cannot_sign(self):
        ev = self.ev + [keys.rotation(self.ev, self.k1, keys.pub_of(self.k0), "lost", at=AT)]
        st = keys.sign_alias(self.k1, ev, "example.org", at=AT)
        self.assertEqual(keys.verify_alias(st, "example.org"), A)   # same authority after rotation
        old = keys.sign_alias(self.k0, self.ev, "example.org", at=AT)
        old["key_events"] = ev
        with self.assertRaises(ValueError):
            keys.verify_alias(old, "example.org")


class KeyCommands(unittest.TestCase):
    def test_new_show_alias(self):
        d = tempfile.mkdtemp()
        try:
            folder = os.path.join(d, "k")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["key", "new", folder]), 0)
            auth = out.getvalue().splitlines()[0]
            self.assertRegex(auth, r"^[a-z2-7]{32}$")
            self.assertEqual(sorted(os.listdir(folder)),
                             ["README.txt", "current-key.pem", "key-events.json", "recovery-key.pem"])
            with open(os.path.join(folder, "README.txt"), encoding="utf-8") as fh:
                self.assertIn("OFFLINE, IN TWO PLACES", fh.read())
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main(["key", "new", folder]), 2)        # never overwrites
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["key", "show", folder]), 0)
            self.assertIn(auth, out.getvalue())
            self.assertIn("is the committed next key", out.getvalue())
            path = os.path.join(d, "scifx.json")
            self.assertEqual(main(["alias", "sign", folder, "example.org", "-o", path]), 0)
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(keys.verify_alias(json.load(fh), "example.org"), auth)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["alias", "check", path, "example.org"]), 0)
                self.assertEqual(main(["alias", "check", path, "example.net"]), 1)
        finally:
            shutil.rmtree(d)


    def key_new(self, folder):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = main(["key", "new", folder])
        lines = err.getvalue().strip().splitlines()
        return code, lines[0] if len(lines) == 1 else err.getvalue()

    def test_new_refuses_in_one_sentence(self):
        d = tempfile.mkdtemp()
        try:
            busy = os.path.join(d, "busy")
            os.mkdir(busy)
            open(os.path.join(busy, "x.txt"), "w").close()
            code, msg = self.key_new(busy)
            self.assertEqual(code, 2)
            self.assertEqual(msg, "%s already has files in it. Give a new folder name; "
                                  "nothing was written." % busy)
            self.assertEqual(os.listdir(busy), ["x.txt"])

            afile = os.path.join(d, "afile")
            open(afile, "w").close()
            code, msg = self.key_new(afile)
            self.assertEqual(code, 2)
            self.assertIn("is a file, not a folder", msg)

            with mock.patch("scifx.keys.new_key", side_effect=ImportError("cryptography")):
                code, msg = self.key_new(os.path.join(d, "nocrypto"))
            self.assertEqual(code, 2)
            self.assertIn("pip install cryptography", msg)
            self.assertFalse(os.path.exists(os.path.join(d, "nocrypto")))
        finally:
            shutil.rmtree(d)

    def test_new_failing_midway_leaves_nothing(self):
        import scifx.cli as cli
        real = cli._write_private
        calls = []

        def second_fails(path, key):
            calls.append(path)
            if len(calls) == 2:
                raise PermissionError(13, "Permission denied", path)
            real(path, key)

        d = tempfile.mkdtemp()
        try:
            folder = os.path.join(d, "new", "k")
            with mock.patch.object(cli, "_write_private", second_fails):
                code, msg = self.key_new(folder)
            self.assertEqual(code, 2)
            self.assertEqual(msg, "Can't write to %s: permission denied. Nothing was written."
                             % folder)
            self.assertEqual(os.listdir(d), [])                       # "new" removed too

            empty = os.path.join(d, "empty")
            os.mkdir(empty)
            calls.clear()
            with mock.patch.object(cli, "_write_private", second_fails):
                self.assertEqual(self.key_new(empty)[0], 2)
            self.assertEqual(os.listdir(empty), [])                   # kept, emptied
        finally:
            shutil.rmtree(d)

GRANT_DEF = scifx.validate.GRANT_DEF


def grants_file(**over):
    g = {
        "id": "scifx://%s/grants/g4r7" % A,
        "issuer": "scifx://%s" % A,
        "holder": {"id": "scifx://%s" % B, "pub": "A" * 43, "kind": "person"},
        "things": ["scifx:/l9c2"],
        "verbs": ["light.turn_on"],
        "window": {"from": "2026-12-07T18:00:00Z", "until": "2026-12-07T23:00:00Z"},
        "delegable": False,
        "reason": "Looking after the dog this evening.",
        "issued_at": "2026-12-07T17:00:00Z",
        "signature": {"alg": "ed25519", "kid": "0123456789abcdef", "value": "B" * 86,
                      "over": "scifx/grant/1", "at": "2026-12-07T17:00:00Z"},
    }
    g.update(over)
    return {"scifx": "0.1", "record": "grants", "id": "scifx://%s/grants" % A,
            "profile": GRANT_DEF, "grants": [g]}


class Grants(unittest.TestCase):
    def test_a_well_formed_grant_passes(self):
        self.assertEqual(check(grants_file()), [])

    def test_the_definition_is_a_clean_record(self):
        p = os.path.join(os.path.dirname(HERE), "defs", "access.grant@1.0.0.scifx")
        self.assertEqual(scifx.validate_path(p), [])
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)["description"]
        with open(p, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["id"], GRANT_DEF)
        with open(os.path.join(SCHEMAS, "scifx-grant-0.1.schema.json"), encoding="utf-8") as fh:
            s = json.load(fh)
        self.assertEqual(s["properties"]["profile"]["const"], GRANT_DEF)
        props = s["$defs"]["grant"]["properties"]
        self.assertEqual(set(d["fields"]), set(props))
        self.assertEqual({f for f, v in d["fields"].items() if v["required"]},
                         set(s["$defs"]["grant"]["required"]))

    def test_shape_failures(self):
        cases = {
            "no reason": dict(reason=""),
            "no things": dict(things=[]),
            "naive time": dict(issued_at="2026-12-07T17:00:00"),
            "short key": dict(holder={"id": "scifx://%s" % B, "pub": "A" * 42,
                                      "kind": "person"}),
            "unknown holder kind": dict(holder={"id": "scifx://%s" % B,
                                                "pub": "A" * 43, "kind": "robot"}),
            "domain as issuer": dict(issuer="scifx://%s" % DOMAIN),
            "bad id": dict(id="scifx://bad host/g"),
        }
        for name, over in cases.items():
            with self.subTest(name):
                self.assertTrue(check(grants_file(**over)))
        f = grants_file()
        del f["grants"][0]["delegable"]
        self.assertTrue(check(f))
        f = grants_file()
        f["grants"][0]["signature"]["alg"] = "rsa"
        self.assertTrue(check(f))


class Ledger(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "ledger.ndjson")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_chain_verifies_and_detects_an_edit(self):
        ledger.append(self.path, {"type": "note", "says": "one"})
        ledger.append(self.path, {"type": "note", "says": "two"})
        ledger.append(self.path, {"type": "note", "says": "three"})
        self.assertEqual(ledger.verify(self.path)["ok"], True)
        rows = ledger.read(self.path)
        self.assertIsNone(rows[0]["prev"])
        for a, b in zip(rows, rows[1:]):
            self.assertEqual(b["prev"], a["hash"])
        for e in rows:
            self.assertRegex(e["hash"], r"^sha256:[0-9a-f]{64}$")
            rest = {k: v for k, v in e.items() if k != "hash"}
            self.assertEqual(e["hash"], "sha256:" + hashlib.sha256(ledger.canonical(rest)).hexdigest())

        with open(self.path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        lines[1] = lines[1].replace('"two"', '"TWO"')
        with open(self.path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        v = ledger.verify(self.path)
        self.assertFalse(v["ok"])
        self.assertEqual(v["broken_at"], 2)


class Relations(unittest.TestCase):
    def test_vocabulary_comes_from_the_schema(self):
        self.assertEqual(len(rel.RELS), 17)
        self.assertEqual(rel.inverse("fed_by"), "feeds")

    def test_fed_by_needs_a_medium(self):
        e = {"rel": "fed_by", "from": "scifx:/q4n8", "to": "scifx:/b7t3", "kind": "declared"}
        self.assertTrue(rel.problems(e))
        e["medium"] = "power"
        self.assertEqual(rel.problems(e), [])

    def test_cycle_refused(self):
        a = {"rel": "in", "from": "scifx:/k2m9", "to": "scifx:/s5d3", "kind": "declared"}
        b = {"rel": "in", "from": "scifx:/s5d3", "to": "scifx:/k2m9", "kind": "declared"}
        self.assertTrue(any("cycle" in p for p in rel.check_new(b, [a])))


if __name__ == "__main__":
    unittest.main()
