# SPDX-License-Identifier: LGPL-2.1-or-later
"""Emboss / engrave a TextImage object onto a face of another solid.

Implemented with FreeCAD's own parametric booleans (Part::Fuse / Part::Cut) so
the result stays fully editable: change the text or the raster level and the
embossed/engraved result updates automatically.
"""

import FreeCAD as App

Vector = App.Vector


def face_normal(face, point=None):
    """Outward unit normal of `face`, at `point` if given else at its centre."""
    try:
        if point is not None:
            u, v = face.Surface.parameter(point)
        else:
            u0, u1, v0, v1 = face.ParameterRange
            u, v = (u0 + u1) / 2.0, (v0 + v1) / 2.0
        n = face.normalAt(u, v)
    except Exception:
        n = face.normalAt(0, 0)
    if getattr(face, "Orientation", "Forward") == "Reversed":
        n = n.multiply(-1.0)
    if n.Length > 1e-9:
        n.normalize()
    return n


def place_on_face(tool_obj, face, point, mode, overlap=0.05):
    """Orient and position `tool_obj` so it sits on `face` at `point`.

    Emboss  -> thickness points outward (protrudes), seated slightly below the
               surface so the fuse overlaps cleanly.
    Engrave -> thickness points inward (cuts in), starting slightly above the
               surface so the cut breaks through cleanly.
    """
    n = face_normal(face, point)
    if mode == "Engrave":
        zdir = n.multiply(-1.0)
        base = point.add(n.multiply(overlap))
    else:
        zdir = n
        base = point.sub(n.multiply(overlap))
    rot = App.Rotation(Vector(0, 0, 1), zdir)
    tool_obj.Placement = App.Placement(base, rot)


def attach_to_face(doc, tool_obj, target_obj, face, point, mode, overlap=0.05):
    """Place `tool_obj` on the face and create a parametric boolean.

    Returns the new Part::Cut / Part::Fuse object.
    """
    place_on_face(tool_obj, face, point, mode, overlap)
    doc.recompute()

    bool_type = "Part::Cut" if mode == "Engrave" else "Part::Fuse"
    name = ("Engrave" if mode == "Engrave" else "Emboss")
    boolean = doc.addObject(bool_type, name)
    boolean.Base = target_obj
    boolean.Tool = tool_obj
    if App.GuiUp:
        try:
            boolean.ViewObject.ShapeColor = target_obj.ViewObject.ShapeColor
        except Exception:
            pass
    doc.recompute()
    return boolean


def place_centered_on_face(obj, face, point, lift=0.0):
    """Lay `obj` flat on `face`, centred (in-plane) on `point`.

    The object's back (local z = 0) sits on the surface and its footprint is
    centred on the picked point, so it reads as "stuck onto the face".  The user
    can then drag it around / rotate it with the mouse.
    """
    n = face_normal(face, point)
    rot = App.Rotation(Vector(0, 0, 1), n)
    try:
        c = obj.Shape.BoundBox.Center
    except Exception:
        c = Vector(0, 0, 0)
    center_local = Vector(c.x, c.y, 0.0)        # keep thickness (local z) on the surface
    base = point.add(n.multiply(lift)).sub(rot.multVec(center_local))
    obj.Placement = App.Placement(base, rot)


def attach_boolean(doc, tool, target, face, point, mode, reposition=False):
    """Create the parametric emboss/engrave boolean.

    reposition=False (default): keep the tool where the user placed/moved it and
    only shift it along the face normal so the boolean is clean - Emboss sinks a
    hair into the part, Engrave sinks ~Thickness in so it cuts a recess.
    reposition=True: first seat the tool onto the face (for objects not yet
    placed there).
    """
    n = face_normal(face, point)
    if reposition:
        place_on_face(tool, face, point, mode)
    else:
        pl = tool.Placement
        if mode == "Engrave":
            depth = float(getattr(tool, "Thickness", 2.0)) or 2.0
            pl.Base = pl.Base.sub(n.multiply(max(0.05, depth - 0.05)))
        else:
            pl.Base = pl.Base.sub(n.multiply(0.1))
        tool.Placement = pl
    doc.recompute()

    bool_type = "Part::Cut" if mode == "Engrave" else "Part::Fuse"
    boolean = doc.addObject(bool_type, "Engrave" if mode == "Engrave" else "Emboss")
    boolean.Base = target
    boolean.Tool = tool
    if App.GuiUp:
        try:
            boolean.ViewObject.ShapeColor = target.ViewObject.ShapeColor
        except Exception:
            pass
    doc.recompute()
    return boolean
