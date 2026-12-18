# -*- coding: utf-8 -*-
"""Write the door's three 3D files from its record.

    python examples/door/make_door.py

Reads width_mm, height_mm and thickness_mm from ../07-a-door.scifx and writes
door.gltf, door.usda and door.ifc next to this script: the same plain slab, a box
of width x height x thickness, in metres, in a plain mid-oak colour (sRGB #B07A4A).
The colour is made up for this example and is not a fact in the record; each file
carries it in that format's own simplest way. Standard library only. The output is
the same bytes every time, so the fingerprints in the record can be checked by
running it again.

The files carry the record's id as a plain string, in the place each format
keeps for notes. Nothing here reads a 3D file, and nothing checks geometry.
"""
import base64
import hashlib
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
RECORD = os.path.join(HERE, os.pardir, "07-a-door.scifx")
GENERATOR = "scifx example (make_door.py)"

# A plain mid-oak, sRGB #B07A4A. glTF and USD take linear values, IFC takes the
# sRGB ones. Rounded to four places, so the text is the same every time.
OAK_SRGB = (0xB0, 0x7A, 0x4A)
ROUGHNESS = 0.7


def _linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


OAK = tuple(round(c / 255, 4) for c in OAK_SRGB)             # sRGB, 0 to 1
OAK_LINEAR = tuple(round(_linear(c / 255), 4) for c in OAK_SRGB)


def read_record():
    with open(RECORD, encoding="utf-8") as fh:
        rec = json.load(fh)
    d = rec["description"]
    mm = [d[k]["value"] for k in ("width_mm", "height_mm", "thickness_mm")]
    return rec["id"], [v / 1000 for v in mm]


def num(x):
    """A number as text: 0.826, 2.04, 0."""
    s = repr(float(x))
    return s[:-2] if s.endswith(".0") else s


def write(name, text):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# The box, Y up: x from 0 to width, y from 0 to height, z from 0 to thickness.
# Six faces, four corners each, counter-clockwise seen from outside.
def faces(w, h, t):
    return [
        ((0, 0, 1), [(0, 0, t), (w, 0, t), (w, h, t), (0, h, t)]),
        ((0, 0, -1), [(w, 0, 0), (0, 0, 0), (0, h, 0), (w, h, 0)]),
        ((1, 0, 0), [(w, 0, t), (w, 0, 0), (w, h, 0), (w, h, t)]),
        ((-1, 0, 0), [(0, 0, 0), (0, 0, t), (0, h, t), (0, h, 0)]),
        ((0, 1, 0), [(0, h, t), (w, h, t), (w, h, 0), (0, h, 0)]),
        ((0, -1, 0), [(0, 0, 0), (w, 0, 0), (w, 0, t), (0, 0, t)]),
    ]


# ---------------------------------------------------------------- glTF 2.0
def gltf(scifx_id, w, h, t):
    pos, nor, idx = [], [], []
    for n, quad in faces(w, h, t):
        base = len(pos)
        pos.extend(quad)
        nor.extend([n] * 4)
        idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    f32 = lambda vs: b"".join(struct.pack("<3f", *v) for v in vs)
    p, n, i = f32(pos), f32(nor), struct.pack("<%dH" % len(idx), *idx)
    data = p + n + i
    # min and max as the float32 values actually stored
    stored = [struct.unpack("<3f", struct.pack("<3f", *v)) for v in pos]
    lo = [min(v[k] for v in stored) for k in range(3)]
    hi = [max(v[k] for v in stored) for k in range(3)]
    doc = {
        "asset": {"version": "2.0", "generator": GENERATOR,
                  "extras": {"scifx": scifx_id}},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "Door", "mesh": 0}],
        "meshes": [{"name": "Slab", "primitives": [
            {"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": 0,
             "mode": 4}]}],
        "materials": [{"name": "Oak", "pbrMetallicRoughness": {
            "baseColorFactor": list(OAK_LINEAR) + [1.0],
            "metallicFactor": 0.0, "roughnessFactor": ROUGHNESS}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos), "type": "VEC3",
             "min": lo, "max": hi},
            {"bufferView": 1, "componentType": 5126, "count": len(nor), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5123, "count": len(idx), "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(p), "target": 34962},
            {"buffer": 0, "byteOffset": len(p), "byteLength": len(n), "target": 34962},
            {"buffer": 0, "byteOffset": len(p) + len(n), "byteLength": len(i), "target": 34963},
        ],
        "buffers": [{"byteLength": len(data),
                     "uri": "data:application/octet-stream;base64,"
                            + base64.b64encode(data).decode("ascii")}],
    }
    return json.dumps(doc, indent=2) + "\n"


# ---------------------------------------------------------------- USD
def usda(scifx_id, w, h, t):
    points = []
    indices = []
    for _, quad in faces(w, h, t):
        for v in quad:
            if v not in points:
                points.append(v)
            indices.append(points.index(v))
    vec = lambda v: "(%s)" % ", ".join(num(c) for c in v)
    return """#usda 1.0
(
    defaultPrim = "Door"
    doc = "An example door: a plain slab. Written by make_door.py from the record."
    metersPerUnit = 1
    upAxis = "Y"
    customLayerData = {
        string scifx = "%s"
    }
)

def Xform "Door" (
    kind = "component"
)
{
    def Mesh "Slab" (
        prepend apiSchemas = ["MaterialBindingAPI"]
    )
    {
        float3[] extent = [%s, %s]
        int[] faceVertexCounts = [%s]
        int[] faceVertexIndices = [%s]
        rel material:binding = </Door/Materials/Oak>
        point3f[] points = [%s]
        color3f[] primvars:displayColor = [%s] (
            interpolation = "constant"
        )
        uniform token subdivisionScheme = "none"
    }

    def Scope "Materials"
    {
        def Material "Oak"
        {
            token outputs:surface.connect = </Door/Materials/Oak/Surface.outputs:surface>

            def Shader "Surface"
            {
                uniform token info:id = "UsdPreviewSurface"
                color3f inputs:diffuseColor = %s
                float inputs:metallic = 0
                float inputs:roughness = %s
                token outputs:surface
            }
        }
    }
}
""" % (scifx_id, vec((0, 0, 0)), vec((w, h, t)),
       ", ".join("4" for _ in range(6)),
       ", ".join(str(k) for k in indices),
       ", ".join(vec(v) for v in points),
       vec(OAK_LINEAR), vec(OAK_LINEAR), num(ROUGHNESS))


# ---------------------------------------------------------------- IFC4
IFC64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def guid(scifx_id, role):
    """A fixed IFC GlobalId (22 characters) from the record's id and a role."""
    b = hashlib.sha256(("%s %s" % (scifx_id, role)).encode("utf-8")).digest()[:16]
    enc = lambda v, n: "".join(IFC64[(v >> (6 * k)) & 63] for k in reversed(range(n)))
    return enc(b[0], 2) + "".join(
        enc((b[k] << 16) | (b[k + 1] << 8) | b[k + 2], 4) for k in range(1, 16, 3))


def real(x):
    """A STEP real: always with a decimal point."""
    s = num(x)
    return s if "." in s or "e" in s else s + "."


def ifc(scifx_id, w, h, t):
    # IFC is Z up. The slab stands on z = 0, width along x, thickness along -y,
    # which is the same box as the other two files once their Y up is turned
    # to Z up.
    g = lambda role: guid(scifx_id, role)
    lines = [
        "#1=IFCPROJECT('%s',$,'Example door',$,$,$,$,(#11),#6);" % g("project"),
        "#2=IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);",
        "#3=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);",
        "#4=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);",
        "#5=IFCSIUNIT(*,.PLANEANGLEUNIT.,$,.RADIAN.);",
        "#6=IFCUNITASSIGNMENT((#2,#3,#4,#5));",
        "#7=IFCCARTESIANPOINT((0.,0.,0.));",
        "#8=IFCDIRECTION((0.,0.,1.));",
        "#9=IFCDIRECTION((1.,0.,0.));",
        "#10=IFCAXIS2PLACEMENT3D(#7,#8,#9);",
        "#11=IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,#10,$);",
        "#12=IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,#11,$,.MODEL_VIEW.,$);",
        "#20=IFCSITE('%s',$,'Example site',$,$,#21,$,$,.ELEMENT.,$,$,$,$,$);" % g("site"),
        "#21=IFCLOCALPLACEMENT($,#10);",
        "#22=IFCBUILDING('%s',$,'Example building',$,$,#23,$,$,.ELEMENT.,$,$,$);" % g("building"),
        "#23=IFCLOCALPLACEMENT(#21,#10);",
        "#24=IFCBUILDINGSTOREY('%s',$,'Example storey',$,$,#25,$,$,.ELEMENT.,0.);" % g("storey"),
        "#25=IFCLOCALPLACEMENT(#23,#10);",
        "#26=IFCRELAGGREGATES('%s',$,$,$,#1,(#20));" % g("project-site"),
        "#27=IFCRELAGGREGATES('%s',$,$,$,#20,(#22));" % g("site-building"),
        "#28=IFCRELAGGREGATES('%s',$,$,$,#22,(#24));" % g("building-storey"),
        "#30=IFCCARTESIANPOINT((%s,%s));" % (real(w / 2), real(-t / 2)),
        "#31=IFCAXIS2PLACEMENT2D(#30,$);",
        "#32=IFCRECTANGLEPROFILEDEF(.AREA.,'Slab',#31,%s,%s);" % (real(w), real(t)),
        "#33=IFCEXTRUDEDAREASOLID(#32,#10,#8,%s);" % real(h),
        "#34=IFCSHAPEREPRESENTATION(#12,'Body','SweptSolid',(#33));",
        "#35=IFCPRODUCTDEFINITIONSHAPE($,$,(#34));",
        "#36=IFCLOCALPLACEMENT(#25,#10);",
        "#37=IFCDOOR('%s',$,'Interior door','scifx record: %s',$,#36,#35,$,%s,%s,.DOOR.,$,$);"
        % (g("door"), scifx_id, real(h), real(w)),
        "#38=IFCRELCONTAINEDINSPATIALSTRUCTURE('%s',$,$,$,(#37),#24);" % g("storey-door"),
        # the colour, on the body's solid
        "#40=IFCCOLOURRGB($,%s,%s,%s);" % tuple(real(c) for c in OAK),
        "#41=IFCSURFACESTYLESHADING(#40,0.);",
        "#42=IFCSURFACESTYLE('Oak',.BOTH.,(#41));",
        "#43=IFCSTYLEDITEM(#33,(#42),$);",
    ]
    return "\n".join([
        "ISO-10303-21;",
        "HEADER;",
        "FILE_DESCRIPTION(('An example door, written by make_door.py'),'2;1');",
        # a fixed time stamp, so the file is the same bytes every time
        "FILE_NAME('door.ifc','2026-12-17T00:00:00',(''),(''),'%s','%s','');"
        % (GENERATOR, GENERATOR),
        "FILE_SCHEMA(('IFC4'));",
        "ENDSEC;",
        "DATA;",
    ] + lines + [
        "ENDSEC;",
        "END-ISO-10303-21;",
    ]) + "\n"


def main():
    scifx_id, (w, h, t) = read_record()
    write("door.gltf", gltf(scifx_id, w, h, t))
    write("door.usda", usda(scifx_id, w, h, t))
    write("door.ifc", ifc(scifx_id, w, h, t))
    for name in ("door.gltf", "door.usda", "door.ifc"):
        with open(os.path.join(HERE, name), "rb") as fh:
            print("sha256:%s  %s" % (hashlib.sha256(fh.read()).hexdigest(), name))


if __name__ == "__main__":
    main()
