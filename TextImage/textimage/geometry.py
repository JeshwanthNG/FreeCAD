# SPDX-License-Identifier: LGPL-2.1-or-later
"""Low-level geometry helpers shared by the TextImage objects.

Nothing here depends on the FreeCAD GUI, so the module can be imported and
unit-tested from the console as well.
"""

import os

import FreeCAD as App
import Part

Vector = App.Vector


# --------------------------------------------------------------------------- #
# Fonts
# --------------------------------------------------------------------------- #
def default_font():
    """Return a reasonable default font file for the current platform."""
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\ARIAL.TTF",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return ""


def is_supported_font(path):
    return bool(path) and os.path.splitext(path)[1].lower() in (
        ".ttf",
        ".ttc",
        ".otf",
        ".pfb",
    )


# --------------------------------------------------------------------------- #
# Text -> 2D faces
# --------------------------------------------------------------------------- #
def _wires_to_faces(wire_char):
    """Turn the wires of a single glyph into filled faces.

    Mirrors the robust face-maker fallback used by Draft ShapeString so that
    nested wires (the hole in 'O', 'A', 'e', ...) are handled correctly.
    """
    wirelist = []
    for w in wire_char:
        comp = Part.Compound(w.Edges).connectEdgesToWires()
        if comp.Wires and comp.Wires[0].isClosed():
            wirelist.append(comp.Wires[0])
    if not wirelist:
        return []

    for maker in ("Part::FaceMakerBullseye", "Part::FaceMakerCheese", "Part::FaceMakerSimple"):
        try:
            faces = Part.makeFace(wirelist, maker).Faces
            for face in faces:
                face.validate()
            break
        except Part.OCCError:
            faces = []
    if not faces:
        return []

    for face in faces:
        try:
            if face.normalAt(0, 0).z < 0:
                face.reverse()
        except Exception:
            pass
    return faces


def make_text_faces(string, font_file, size, tracking=0.0, make_face=True):
    """Return a list of Part shapes (faces if make_face else wires) for `string`.

    Uses Part.makeWireString - the same font engine Draft ShapeString relies
    on - so any installed TTF/OTF/TTC works.
    """
    if not string or not font_file:
        return []
    chars = Part.makeWireString(string, font_file, size, tracking)
    shapes = []
    for char in chars:
        if not char:
            continue
        if make_face:
            shapes.extend(_wires_to_faces(char))
        else:
            shapes.extend(char)
    return shapes


# --------------------------------------------------------------------------- #
# Extrude
# --------------------------------------------------------------------------- #
def extrude_faces(faces, thickness):
    """Extrude a list of planar faces by `thickness` along +Z.

    thickness == 0 keeps the flat faces (useful for pure 2D output).
    Returns a list of solids (or faces when flat).
    """
    if thickness <= 1e-9:
        return list(faces)
    direction = Vector(0, 0, thickness)
    solids = []
    for face in faces:
        try:
            solids.append(face.extrude(direction))
        except Exception:
            pass
    return solids


def compound(shapes):
    """Safe Part.Compound wrapper."""
    return Part.Compound([s for s in shapes if s is not None and not s.isNull()])


# --------------------------------------------------------------------------- #
# Mesh round-trip (used by the bend engine)
# --------------------------------------------------------------------------- #
def tessellate(shape, deflection):
    """Return (points, facets) for `shape`.

    points: list of (x, y, z) tuples
    facets: list of (i, j, k) integer index triples
    """
    verts, facets = shape.tessellate(max(1e-4, float(deflection)))
    points = [(v.x, v.y, v.z) for v in verts]
    return points, facets


def solid_from_mesh(points, facets, tol=1.0e-3):
    """Rebuild a Part solid from deformed (points, facets) mesh data.

    Falls back to a shell if a watertight solid cannot be made, so the result
    is always displayable.  `tol` (1 micron) is loose enough to weld the
    tessellation seams the bend introduces, so the result is more often a
    closed solid rather than an open shell.

    NOTE: this B-rep round-trip is LOSSY - `makeShapeFromMesh` re-sews edges by
    geometric tolerance and leaves free boundary edges on a bent (non-coplanar)
    mesh, so the resulting .Shape is no longer watertight.  It is kept only so
    the live object keeps a `Part.Shape`; the EXPORT path must not use it.  Use
    `mesh_from_mesh` to carry the genuinely-closed deformed mesh to the STL.
    """
    shell = Part.Shape()
    shell.makeShapeFromMesh((points, facets), tol)
    try:
        solid = Part.makeSolid(shell)
        if solid.isNull():
            return shell
        return solid
    except Exception:
        return shell


def mesh_from_mesh(points, facets):
    """Build a CLOSED `Mesh.Mesh` straight from indexed (points, facets) data.

    The bend engine deforms a closed, manifold tessellation by moving vertices
    only; facet connectivity is untouched, so this mesh is watertight by
    construction (no B-rep round-trip, no re-sewing, no open edges).  This is
    the fast, lossless sibling of `solid_from_mesh` and is what the exporter
    should consume for bent objects.

    `points` : list of (x, y, z) tuples
    `facets` : list of (i, j, k) integer index triples
    Feeds the fast indexed `addFacets` overload (no per-facet normal calc, no
    re-welding).  `False` skips the manifold check for speed - the input is
    already a closed manifold by construction.

    The indexed overload requires the points list to hold `Base.Vector`
    objects (plain (x, y, z) tuples are silently skipped by the C++ binding),
    so the deformed tuples are coerced to Vector here.
    """
    import Mesh
    verts = [Vector(p[0], p[1], p[2]) for p in points]
    mesh = Mesh.Mesh()
    mesh.addFacets((verts, facets), False)
    return mesh
