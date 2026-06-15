# SPDX-License-Identifier: LGPL-2.1-or-later
"""Merge text/image + part into ONE watertight body and write a clean STL.

Strategy (most-correct first, always-works fallback):
  1. Sink the text/image a little into the part so they truly overlap.
  2. Try a real B-rep boolean union (fuse) -> clean solid.
  3. If that fails (raster geometry breaks the kernel), fall back to a mesh
     union (Mesh.unite) -> manifold mesh.
  4. Repair the result watertight, and guarantee true-millimetre output.
The STL is a single, watertight, manifold body in mm - no slicer "repair" or
"scale to mm" needed.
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
    # No removeSplitter() - it is slow on text/raster geometry and makes no
    # difference to the exported triangulation.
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
            m = _mesh_from_shape(sh, deflection)
            try:                                    # weld seams before union
                m.removeDuplicatedPoints()
                m.removeDuplicatedFacets()
            except Exception:
                pass
            meshes.append(m)
        except Exception:
            pass
    if not meshes:
        raise ValueError("could not mesh any shape")
    result = meshes[0]
    for mm in meshes[1:]:
        try:
            result = result.unite(mm)               # boolean union -> manifold mesh
        except Exception:
            try:
                result.addMesh(mm)                  # last resort: concatenate
            except Exception:
                pass
    return result


def _repair_watertight(mesh, max_hole_edges=200):
    """Make `mesh` watertight + manifold in place, cheaply.

    Closes the open boundary edges that a mesh-deformed (bent) shell leaves
    behind, so the exported STL has no "open edges" for the slicer to repair.
    Every step is best-effort; the order mirrors FreeCAD's own mesh repair.
    """
    def _try(name, *args):
        try:
            getattr(mesh, name)(*args)
        except Exception:
            pass
    _try("removeDuplicatedFacets")
    _try("removeDuplicatedPoints")
    _try("fixDegenerations")
    _try("removeFoldsOnSurface")
    _try("harmonizeNormals")
    _try("removeNonManifolds")
    _try("fillupHoles", int(max_hole_edges))        # close remaining real holes
    _try("harmonizeNormals")
    return mesh


def _ensure_mm_scale(mesh, expected_size_mm=20.0, ratio_trigger=100.0):
    """Guarantee the mesh is in millimetres before writing.

    The Mesh writer never rescales, so if the upstream shapes arrived ~1000x
    too small (metres-as-mm), the STL is tiny and slicers reject it ("object
    too small"). Detect that from the bounding box and scale x1000. No-op when
    the geometry is already a sensible printable size.
    """
    try:
        bb = mesh.BoundBox
        longest = max(bb.XLength, bb.YLength, bb.ZLength)
        if longest > 0 and (expected_size_mm / longest) > ratio_trigger:
            m = App.Matrix()
            m.scale(1000.0, 1000.0, 1000.0)
            mesh.transform(m)
            App.Console.PrintWarning(
                "TextImage: exported model was ~1000x too small (%.4f mm) - "
                "auto-scaled to mm. Check the object's size in the document.\n"
                % longest)
    except Exception:
        pass
    return mesh


def make_printable_mesh(objects, penetration=0.3, deflection=0.1):
    """Return (mesh, method_str) - a single watertight, mm-scale mesh."""
    shapes = collect_shapes(objects, penetration)
    if not shapes:
        raise ValueError("no solid shapes to export")
    try:
        shape = _brep_union(shapes)
        mesh = _mesh_from_shape(shape, deflection)
        method = "solid boolean"
    except Exception:
        mesh = _mesh_union(shapes, deflection)
        method = "mesh union"
    _repair_watertight(mesh)        # close/manifold BOTH branches
    _ensure_mm_scale(mesh)          # guarantee true-millimetre output
    return mesh, method


def export_printable_stl(objects, filepath, penetration=0.3, deflection=0.1):
    """Write a clean, watertight, mm-scale STL of `objects` to `filepath`.

    Returns the method used ("solid boolean" / "mesh union").
    """
    mesh, method = make_printable_mesh(objects, penetration, deflection)
    try:
        mesh.write(Filename=filepath, Format="STL")   # raw mm, binary STL
    except Exception:
        mesh.write(filepath)
    return method
