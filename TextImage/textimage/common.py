# SPDX-License-Identifier: LGPL-2.1-or-later
"""Shared parametric plumbing used by both TextBody and ImageShape.

`add_common_properties` defines the Thickness / Style / Bend / Refinement
properties, and `finalize_shape` turns a list of flat 2D faces into the final
(extruded, optionally bent or stood-up) Shape.
"""

import math

import FreeCAD as App

from . import geometry
from . import bend as bendmod

Vector = App.Vector
GROUP = "TextImage"


def _prop(obj, kind, name, tip, default=None):
    if name not in obj.PropertiesList:
        obj.addProperty(kind, name, GROUP, tip)
        if default is not None:
            setattr(obj, name, default)


def add_common_properties(obj):
    """Add the properties shared by text and image objects."""
    _prop(obj, "App::PropertyLength", "Thickness",
          "Extrusion depth - the 3D thickness that makes the shape stand", 2.0)
    _prop(obj, "App::PropertyEnumeration", "Style",
          "Flat lies in the working plane; Standing stands the shape upright")
    # Check against the enumeration option list (not the current value) so a
    # document reload never clobbers the user's chosen Style/Bend.
    if "Flat" not in (obj.getEnumerationsOfProperty("Style") or []):
        obj.Style = ["Flat", "Standing"]
        obj.Style = "Flat"

    _prop(obj, "App::PropertyEnumeration", "Bend",
          "How the shape is bent")
    # Add 'Arch' to the option list (also upgrades objects made before it existed),
    # preserving the current value.
    _bend_opts = obj.getEnumerationsOfProperty("Bend") or []
    if "Arch" not in _bend_opts:
        _keep = obj.Bend if _bend_opts else "None"
        obj.Bend = ["None", "Cylinder", "Arch", "Path"]
        obj.Bend = _keep if _keep in ("None", "Cylinder", "Arch", "Path") else "None"

    _prop(obj, "App::PropertyLength", "BendRadius",
          "Cylinder radius the text/image wraps around", 20.0)
    _prop(obj, "App::PropertyLinkSub", "Path",
          "Edge or wire the shape arches along (Bend = Path)")
    _prop(obj, "App::PropertyBool", "BendReverse",
          "Flip the bend direction", False)
    _prop(obj, "App::PropertyFloat", "Refinement",
          "Tessellation fineness for bending (smaller = smoother, heavier)", 0.1)
    _prop(obj, "App::PropertyLinkSub", "AttachTo",
          "Part face this object sits on - remembered by 'Add on face' so "
          "Emboss/Engrave doesn't ask you to pick the face again")
    try:
        obj.setEditorMode("AttachTo", 1)   # show, but read-only
    except Exception:
        pass


def _stand(shape):
    """Return a copy rotated +90 deg about X so the height (Y) points up (+Z).

    Uses a matrix transform (transformGeometry returns the new shape) rather
    than the in-place Shape.rotate, which proved unreliable on compounds here.
    """
    mtx = App.Matrix()
    mtx.rotateX(math.pi / 2.0)
    try:
        return shape.transformGeometry(mtx)
    except Exception:
        s = shape.copy()
        s.Placement = App.Placement(mtx)
        return s


def _resolve_path_edge(obj):
    link = getattr(obj, "Path", None)
    if not link:
        return None
    base, subs = link
    if base is None:
        return None
    try:
        if subs and subs[0]:
            return base.Shape.getElement(subs[0])
        if base.Shape.Wires:
            return base.Shape.Wires[0]
        if base.Shape.Edges:
            return base.Shape.Edges[0]
    except Exception:
        return None
    return None


def finalize_shape(obj, faces2d):
    """Extrude `faces2d`, apply Bend / Style, and return the resulting Shape.

    Returns None when there is nothing to build.
    """
    if not faces2d:
        return None
    thickness = float(getattr(obj, "Thickness", 2.0))
    refinement = max(1e-3, float(getattr(obj, "Refinement", 0.1)))
    solids = geometry.extrude_faces(faces2d, thickness)
    shape = geometry.compound(solids)
    if shape is None or shape.isNull():
        return None

    bend = getattr(obj, "Bend", "None")
    style = getattr(obj, "Style", "Flat")
    reverse = bool(getattr(obj, "BendReverse", False))

    # The bend engine deforms a closed tessellation by moving vertices only, so
    # it can hand back a watertight `Mesh.Mesh` for free.  Cache it on the
    # object so the STL exporter uses it directly (skips the slow fuse and the
    # lossy makeShapeFromMesh round-trip that leaves open edges).  `_stand`'s
    # +90 deg X rotation is baked into the cached mesh so it tracks the .Shape.
    _bent = []        # apply_bend appends the closed Mesh.Mesh here, if any

    if bend == "Cylinder":
        params = {"radius": float(getattr(obj, "BendRadius", 20.0)), "reverse": reverse}
        shape = bendmod.apply_bend(shape, "Cylinder", params, refinement, mesh_out=_bent)
    elif bend == "Arch":
        params = {"radius": float(getattr(obj, "BendRadius", 20.0)), "reverse": reverse}
        shape = bendmod.apply_bend(shape, "Arch", params, refinement, mesh_out=_bent)
        if style == "Standing":
            shape = _stand(shape)
            _stand_mesh(_bent)
    elif bend == "Path":
        edge = _resolve_path_edge(obj)
        if edge is not None:
            params = {"edge": edge, "reverse": reverse, "up": True}
            shape = bendmod.apply_bend(shape, "Path", params, refinement, mesh_out=_bent)
        if style == "Standing":
            shape = _stand(shape)
            _stand_mesh(_bent)
    else:  # None
        if style == "Standing":
            shape = _stand(shape)

    # Stash (or clear) the cached watertight bent mesh for the exporter.
    obj.Proxy.__dict__["bent_mesh"] = _bent[0] if _bent else None

    return shape


def _stand_mesh(mesh_list):
    """Apply the same +90 deg X rotation as `_stand` to a cached mesh in place."""
    if not mesh_list:
        return
    try:
        mtx = App.Matrix()
        mtx.rotateX(math.pi / 2.0)
        mesh_list[0].transform(mtx)
    except Exception:
        pass
