# SPDX-License-Identifier: LGPL-2.1-or-later
"""Smoke test - run INSIDE FreeCAD to verify the TextImage workbench works.

From the FreeCAD Python console:

    exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_textimage.py").read())

It builds text (flat, standing, cylinder-bent) and, if you pass an image path,
an image object - printing PASS/FAIL for each and leaving the objects in a new
document so you can look at them.
"""

import FreeCAD as App


def _vol(obj):
    try:
        return obj.Shape.Volume
    except Exception:
        return 0.0


def run(image_path=None):
    from textimage import text_object, image_object

    doc = App.newDocument("TextImage_SmokeTest")
    results = []

    # 1. flat 3D text
    t1 = text_object.make_text(doc, "FreeCAD", size=10.0)
    t1.Thickness = 3.0
    doc.recompute()
    results.append(("flat text has volume", _vol(t1) > 0))

    # 2. standing text
    t2 = text_object.make_text(doc, "STAND", size=10.0)
    t2.Thickness = 2.0
    t2.Style = "Standing"
    doc.recompute()
    bb = t2.Shape.BoundBox
    results.append(("standing text is vertical (Z height > thickness)", bb.ZLength > 2.5))

    # 3. cylinder-bent text
    t3 = text_object.make_text(doc, "WRAP AROUND", size=8.0)
    t3.Thickness = 1.5
    t3.Bend = "Cylinder"
    t3.BendRadius = 15.0
    doc.recompute()
    results.append(("cylinder-bent text built", t3.Shape is not None and not t3.Shape.isNull()))
    results.append(("cylinder-bent text is curved (X and Y both used)",
                    t3.Shape.BoundBox.XLength > 1 and t3.Shape.BoundBox.YLength > 1))

    # 4. optional image
    if image_path:
        img = image_object.make_image(doc, image_path, 40.0)
        doc.recompute()
        results.append(("image '%s' built" % image_path, not img.Shape.isNull()))

    doc.recompute()
    print("\n--- TextImage smoke test ---")
    ok = True
    for name, passed in results:
        print(("  PASS " if passed else "  FAIL ") + name)
        ok = ok and passed
    print("--- %s ---\n" % ("ALL PASS" if ok else "SOME FAILED"))
    return ok


# auto-run when exec'd
run()
