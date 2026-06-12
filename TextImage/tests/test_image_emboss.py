# SPDX-License-Identifier: LGPL-2.1-or-later
"""Exercise the remaining paths: raster image, SVG image, emboss, engrave.

Generates its own test image + SVG (no file needed) and runs everything inside
FreeCAD:

    exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_image_emboss.py").read())
"""

import os
import tempfile
import importlib
import traceback

import FreeCAD as App
import Part

# reload everything from disk
import textimage.geometry
import textimage.bend
import textimage.common
import textimage.raster
import textimage.svgimport
import textimage.attach
import textimage.text_object
import textimage.image_object
for _m in (textimage.geometry, textimage.bend, textimage.common, textimage.raster,
           textimage.svgimport, textimage.attach, textimage.text_object,
           textimage.image_object):
    importlib.reload(_m)

from textimage import text_object, image_object, attach

results = []


def check(name, cond):
    results.append((name, bool(cond)))


def _top_face(box_obj):
    return max(box_obj.Shape.Faces, key=lambda f: f.CenterOfMass.z)


tmp = tempfile.gettempdir()
doc = App.newDocument("TextImage_ImageTest")

# --------------------------------------------------------------------- #
# 1) make a raster PNG (bold "R" - has a hole, tests hole tracing)
# --------------------------------------------------------------------- #
png_path = os.path.join(tmp, "textimage_test.png")
try:
    from PySide import QtGui, QtCore
    img = QtGui.QImage(220, 140, QtGui.QImage.Format_RGB32)
    img.fill(QtGui.QColor("white"))
    p = QtGui.QPainter(img)
    p.setPen(QtGui.QColor("black"))
    f = QtGui.QFont("Arial", 110)
    f.setBold(True)
    p.setFont(f)
    p.drawText(img.rect(), QtCore.Qt.AlignCenter, "R")
    p.end()
    img.save(png_path, "PNG")
    check("test PNG written", os.path.exists(png_path))
except Exception:
    traceback.print_exc()
    check("test PNG written", False)

# --------------------------------------------------------------------- #
# 2) raster -> 3D, sweep RasterLevel
# --------------------------------------------------------------------- #
raster_obj = None
try:
    raster_obj = image_object.make_image(doc, png_path, 40.0)
    raster_obj.Thickness = 3.0
    vols = {}
    for lvl in (90, 140, 190):
        raster_obj.RasterLevel = lvl
        doc.recompute()
        vols[lvl] = raster_obj.Shape.Volume
    print("raster volumes by level:", {k: round(v, 1) for k, v in vols.items()})
    check("raster image builds a solid", raster_obj.Shape.Volume > 0)
    check("RasterLevel actually changes geometry", len(set(round(v, 1) for v in vols.values())) > 1)
    raster_obj.RasterLevel = 140
    doc.recompute()
except Exception:
    traceback.print_exc()
    check("raster image builds a solid", False)

# --------------------------------------------------------------------- #
# 3) SVG -> 3D
# --------------------------------------------------------------------- #
svg_path = os.path.join(tmp, "textimage_test.svg")
try:
    with open(svg_path, "w") as fh:
        fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
                 '<circle cx="50" cy="50" r="40" fill="black"/></svg>')
    svg_obj = image_object.make_image(doc, svg_path, 30.0)
    svg_obj.Thickness = 2.0
    doc.recompute()
    print("svg volume:", round(svg_obj.Shape.Volume, 1))
    check("SVG image builds a solid", svg_obj.Shape.Volume > 0)
except Exception:
    traceback.print_exc()
    check("SVG image builds a solid", False)

# --------------------------------------------------------------------- #
# 4) emboss the raster image onto a box (volume must grow)
# --------------------------------------------------------------------- #
try:
    box1 = doc.addObject("Part::Box", "Box1")
    box1.Length, box1.Width, box1.Height = 70, 50, 10
    doc.recompute()
    v_before = box1.Shape.Volume
    face = _top_face(box1)
    fuse = attach.attach_to_face(doc, raster_obj, box1, face, face.CenterOfMass, "Emboss")
    doc.recompute()
    print("emboss: box=%.1f  fused=%.1f" % (v_before, fuse.Shape.Volume))
    check("emboss raises material (fused > box)", fuse.Shape.Volume > v_before + 0.5)
except Exception:
    traceback.print_exc()
    check("emboss raises material (fused > box)", False)

# --------------------------------------------------------------------- #
# 5) engrave text into a box (volume must shrink)
# --------------------------------------------------------------------- #
try:
    box2 = doc.addObject("Part::Box", "Box2")
    box2.Length, box2.Width, box2.Height = 70, 50, 10
    box2.Placement = App.Placement(App.Vector(0, 80, 0), App.Rotation())
    doc.recompute()
    v_before = box2.Shape.Volume
    txt = text_object.make_text(doc, "OK", size=12.0)
    txt.Thickness = 3.0
    doc.recompute()
    face = _top_face(box2)
    cut = attach.attach_to_face(doc, txt, box2, face, face.CenterOfMass, "Engrave")
    doc.recompute()
    print("engrave: box=%.1f  cut=%.1f" % (v_before, cut.Shape.Volume))
    check("engrave removes material (cut < box)", cut.Shape.Volume < v_before - 0.1)
except Exception:
    traceback.print_exc()
    check("engrave removes material (cut < box)", False)

# --------------------------------------------------------------------- #
doc.recompute()
try:
    import FreeCADGui as Gui
    Gui.SendMsgToActiveView("ViewFit")
except Exception:
    pass

print("\n--- TextImage image / emboss / engrave test ---")
ok = True
for name, passed in results:
    print(("  PASS " if passed else "  FAIL ") + name)
    ok = ok and passed
print("--- %s ---\n" % ("ALL PASS" if ok else "SOME FAILED"))
