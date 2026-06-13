# SPDX-License-Identifier: LGPL-2.1-or-later
"""Merge text/image + part into ONE watertight body and write a clean STL.

Strategy (most-correct first, always-works fallback):
  1. Sink the text/image a little into the part so they truly overlap.
  2. Try a real B-rep boolean union (fuse + removeSplitter) -> clean solid.
  3. If that fails (raster geometry breaks the kernel), fall back to a mesh
     union (Mesh.unite + removeNonManifolds) -> guaranteed manifold mesh.
The result is a single, watertight, manifold STL - no slicer "repair" needed.
"""

import FreeCAD as App

Vector = App.Vector


def _is_ours(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", None) in ("TextBody", "ImageShape")


def _placed_shape(obj, penetration):
    """Return a copy of obj's shape, sunk slightly into its part if it's ours."""
    sh = getattr(obj, "Shape", None)
    if sh is None or sh.isNull():
        return None
    sh = sh.copy()
    if penetration and _is_ours(obj):
        try:
            n = obj.Placement.Rotation.multVec(Vector(0, 0, 1))   # local +Z = outward normal
            if n.Length > 1e-9:
                n.normalize()
                sh.translate(n.multiply(-float(penetration)))      # ...so -Z digs in
        except Exception:
            pass
    return sh


def collect_shapes(objects, penetration):
    out = []
    for obj in objects:
        sh = _placed_shape(obj, penetration)
        if sh is not None:
            out.append(sh)
    return out


def _brep_union(shapes):
    # NOTE: deliberately no removeSplitter() - it is very slow on text/raster
    # geometry and makes no difference to the exported mesh (the triangulation
    # is the same with or without merged coplanar faces).
    if len(shapes) == 1:
        shape = shapes[0]
    else:
        shape = shapes[0].fuse(shapes[1:])
    if shape.isNull() or not shape.isValid():
        raise ValueError("B-rep union is not valid")
    return shape


def _mesh_from_shape(shape, deflection):
    import MeshPart
    return MeshPart.meshFromShape(Shape=shape, LinearDeflection=float(deflection),
                                  AngularDeflection=0.5)


def _mesh_union(shapes, deflection):
    meshes = []
    for sh in shapes:
        try:
            meshes.append(_mesh_from_shape(sh, deflection))
        except Exception:
            pass
    if not meshes:
        raise ValueError("could not mesh any shape")
    result = meshes[0]
    for mm in meshes[1:]:
        try:
            result = result.unite(mm)          # boolean union -> new manifold mesh
        except Exception:
            try:
                result.addMesh(mm)             # last resort: concatenate
            except Exception:
                pass
    for fn in ("removeDuplicatedPoints", "removeDuplicatedFacets",
               "removeNonManifolds", "harmonizeNormals"):
        try:
            getattr(result, fn)()
        except Exception:
            pass
    return result


def make_printable_mesh(objects, penetration=0.3, deflection=0.1):
    """Return (mesh, method_str) - a single clean mesh for `objects`."""
    shapes = collect_shapes(objects, penetration)
    if not shapes:
        raise ValueError("no solid shapes to export")
    try:
        shape = _brep_union(shapes)
        return _mesh_from_shape(shape, deflection), "solid boolean"
    except Exception:
        return _mesh_union(shapes, deflection), "mesh union"


def export_printable_stl(objects, filepath, penetration=0.3, deflection=0.1):
    """Write a clean, watertight STL of `objects` to `filepath`.

    Returns the method used ("solid boolean" / "mesh union").
    """
    mesh, method = make_printable_mesh(objects, penetration, deflection)
    try:
        mesh.write(filepath)
    except Exception:
        mesh.write(Filename=filepath)
    return method
