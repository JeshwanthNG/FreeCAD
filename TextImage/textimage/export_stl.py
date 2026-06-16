# SPDX-License-Identifier: LGPL-2.1-or-later
"""Merge text/image + part into ONE printable STL - FAST and warning-free.

Strategy (no B-rep boolean, no global repair):
  1. Sink each text/image a little into its part so the bodies truly overlap.
  2. Mesh every object INDEPENDENTLY with the cheapest correct method:
       - bent objects reuse the closed mesh the bend engine already built
         (watertight by construction - no makeShapeFromMesh, no open edges);
       - everything else is tessellated straight to an indexed mesh.
  3. CONCATENATE the per-object meshes (addMesh) into one multi-shell mesh.
     Slicers union overlapping closed shells per slice layer, so a single
     fused B-rep is NOT needed - and the overlap from step 1 bonds the bodies.
  4. Guarantee true-millimetre output.

Why this is fast: it does the single most expensive thing exactly once per
object (one tessellation - which the live object already paid for), and nothing
else.  The old path's two dominant costs (an OCCT boolean `fuse` on thousands
of tiny bent-triangle faces, then re-meshing the fused result) and its global
`fillupHoles`/`removeNonManifolds` repair pass are all gone.

Why it is warty-free for slicers:
  - Each input mesh is individually closed (extruded solids tessellate closed;
    bent meshes are closed by construction), so there are NO open edges.
  - Concatenation keeps the bodies' vertex sets disjoint, so every edge still
    has exactly 2 incident facets - NO non-manifold edges.  The only overlap is
    geometric self-intersection, which every slicer (Bambu/Orca/Prusa/Cura)
    unions away at slice time.
  - `_ensure_mm_scale` keeps the model out of "object too small".
"""

import FreeCAD as App

Vector = App.Vector


# --------------------------------------------------------------------------- #
# Object collection
# --------------------------------------------------------------------------- #
def _is_ours(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", None) in ("TextBody", "ImageShape")


def _sink_vector(obj, penetration):
    """World-space translation that digs `obj` slightly into its part (-local Z),
    or None if no penetration should be applied."""
    if not penetration or not _is_ours(obj):
        return None
    try:
        n = obj.Placement.Rotation.multVec(Vector(0, 0, 1))   # local +Z = outward
        if n.Length <= 1e-9:
            return None
        n.normalize()
        return n.multiply(-float(penetration))                # -Z digs in
    except Exception:
        return None


def _cached_bent_mesh(obj):
    """Return the closed bent `Mesh.Mesh` cached by finalize_shape, or None.

    This mesh is watertight by construction and lives in the object's LOCAL
    frame (like obj.Shape), so the object's Placement is baked in by the caller.
    """
    proxy = getattr(obj, "Proxy", None)
    if proxy is None:
        return None
    return getattr(proxy, "bent_mesh", None) or proxy.__dict__.get("bent_mesh")


def _placed_shape(obj, penetration):
    """Return a copy of obj's shape, sunk slightly into its part if it's ours."""
    sh = getattr(obj, "Shape", None)
    if sh is None or sh.isNull():
        return None
    sh = sh.copy()
    sink = _sink_vector(obj, penetration)
    if sink is not None:
        try:
            sh.translate(sink)
        except Exception:
            pass
    return sh


def collect_shapes(objects, penetration):
    """Back-compat: return the penetration-sunk B-rep shapes (kept for callers
    that still want shapes).  The fast exporter uses `collect_meshes`."""
    out = []
    for obj in objects:
        sh = _placed_shape(obj, penetration)
        if sh is not None:
            out.append(sh)
    return out


# --------------------------------------------------------------------------- #
# Per-object meshing (the fast path)
# --------------------------------------------------------------------------- #
def _shape_to_mesh(shape, deflection):
    """Tessellate a Part shape straight into an indexed `Mesh.Mesh`.

    `shape.tessellate` runs OCCT's PARALLEL incremental mesher with no
    BRepTools::Clean and no mesh-segment construction, and returns an
    already-welded (points, facets) tuple.  Feeding that tuple to the indexed
    `addFacets` overload is the fastest pure-Python shape -> mesh route; an
    extruded closed solid tessellates to a CLOSED mesh, so no repair is needed.
    """
    import Mesh
    tess = shape.tessellate(max(1e-4, float(deflection)))     # (points, facets)
    mesh = Mesh.Mesh()
    mesh.addFacets(tess, False)                               # fast indexed overload
    return mesh


def _object_mesh(obj, deflection, penetration):
    """Return one closed `Mesh.Mesh` for `obj` in WORLD coordinates (Placement
    baked in, penetration applied), or None.

    Prefers the watertight bent mesh the bend engine already produced; falls
    back to tessellating the live .Shape.
    """
    mesh = None

    cached = _cached_bent_mesh(obj)
    if cached is not None:
        try:
            mesh = cached.copy()                              # don't mutate the cache
            plc = getattr(obj, "Placement", None)
            if plc is not None:
                mesh.transform(plc.Matrix)                    # local -> world
        except Exception:
            mesh = None

    if mesh is None:
        sh = getattr(obj, "Shape", None)                      # .Shape is already world-placed
        if sh is None or sh.isNull():
            return None
        try:
            mesh = _shape_to_mesh(sh, deflection)
        except Exception:
            return None

    # Penetration: dig the body into its part so the slicer bonds them.
    sink = _sink_vector(obj, penetration)
    if sink is not None:
        try:
            mtx = App.Matrix()
            mtx.move(sink)
            mesh.transform(mtx)
        except Exception:
            pass

    # Cheap, LOCAL cleanup only (all O(n), no hole-filling on a closed mesh).
    for name in ("removeDuplicatedPoints", "removeDuplicatedFacets",
                 "fixDegenerations", "harmonizeNormals"):
        try:
            getattr(mesh, name)()
        except Exception:
            pass

    # Safety net: bending can squash a few triangles; only if THIS mesh is NOT
    # already closed (isSolid == no open/border edges) do we close it, bounded
    # and on this mesh alone (never on the merged mega-mesh).  A closed mesh -
    # every extruded solid and every bent shell - skips this entirely.
    try:
        if mesh.isSolid():
            return mesh
    except Exception:
        return mesh
    for budget in (10, 30):
        try:
            mesh.fillupHoles(budget)
            if mesh.isSolid():
                break
        except Exception:
            break
    try:
        mesh.harmonizeNormals()
    except Exception:
        pass
    return mesh


def collect_meshes(objects, deflection, penetration):
    """Return a list of closed, world-placed per-object meshes."""
    out = []
    for obj in objects:
        m = _object_mesh(obj, deflection, penetration)
        if m is not None and m.CountFacets > 0:
            out.append(m)
    return out


# --------------------------------------------------------------------------- #
# Combine - concatenate, never boolean
# --------------------------------------------------------------------------- #
def _concatenate(meshes):
    """Merge per-object meshes into one multi-shell mesh via O(n) append.

    `addMesh` is a pure copy+offset (MeshKernel::Merge): it keeps each body's
    vertices disjoint, so the result stays open-edge-free and manifold-edged.
    No boolean `unite` (slow + float-fragile on coplanar seams), no `fuse`.
    """
    result = meshes[0]
    for m in meshes[1:]:
        try:
            result.addMesh(m)
        except Exception:
            pass
    return result


# --------------------------------------------------------------------------- #
# Millimetre safety net
# --------------------------------------------------------------------------- #
def _longest_dim(objects):
    """Longest world bbox dimension across the objects' Part shapes.

    Uses Part.Shape.BoundBox - Mesh.Mesh has NO BoundBox attribute, so the
    scale check must come from the source shapes, not the mesh.
    """
    longest = 0.0
    for obj in objects:
        sh = getattr(obj, "Shape", None)
        if sh is None or sh.isNull():
            continue
        try:
            bb = sh.BoundBox
            longest = max(longest, bb.XLength, bb.YLength, bb.ZLength)
        except Exception:
            pass
    return longest


def _ensure_mm_scale(mesh, objects, expected_size_mm=20.0, ratio_trigger=100.0):
    """Guarantee the mesh is in millimetres before writing.

    The Mesh writer never rescales, so if the upstream shapes arrived ~1000x
    too small (metres-as-mm), the STL is tiny and slicers reject it ("object
    too small"). Detect that from the SOURCE SHAPES' bounding box and scale
    x1000. No-op when the geometry is already a sensible printable size.
    """
    try:
        longest = _longest_dim(objects)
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


# --------------------------------------------------------------------------- #
# Public API (unchanged signatures)
# --------------------------------------------------------------------------- #
def make_printable_mesh(objects, penetration=0.3, deflection=0.1):
    """Return (mesh, method_str) - a single mm-scale, slicer-ready mesh.

    Fast path: one tessellation per object (or the cached watertight bent mesh),
    concatenated into one multi-shell mesh.  No B-rep boolean, no global repair.
    """
    meshes = collect_meshes(objects, deflection, penetration)
    if not meshes:
        raise ValueError("no solid shapes to export")
    mesh = _concatenate(meshes)
    _ensure_mm_scale(mesh, objects)         # guarantee true-millimetre output
    method = "mesh concatenation (overlap)"
    return mesh, method


def export_printable_stl(objects, filepath, penetration=0.3, deflection=0.1):
    """Write a clean, mm-scale STL of `objects` to `filepath`.

    Returns the method string ("mesh concatenation (overlap)").
    """
    mesh, method = make_printable_mesh(objects, penetration, deflection)
    try:
        mesh.write(Filename=filepath, Format="STL")   # raw mm, binary STL
    except Exception:
        mesh.write(filepath)
    return method
