# SPDX-License-Identifier: LGPL-2.1-or-later
"""Text / image bending.

Two modes, both implemented by deforming a fine tessellation of the flat
extruded shape and rebuilding a solid.  Mesh deformation is used because it
works for any glyph topology and any font, where a closed-form B-rep remap
would fail on holes and curved edges.

Local frame convention (matches the flat extruded shape):
    x -> horizontal advance of the text (gets consumed by the bend)
    y -> letter height (stays "up")
    z -> extrusion thickness (goes outward / off the surface)
"""

import math

import FreeCAD as App

from . import geometry

Vector = App.Vector


# --------------------------------------------------------------------------- #
# Per-vertex mappings
# --------------------------------------------------------------------------- #
def _bend_cylinder_point(p, radius, center_x, reverse):
    """Wrap a flat point around a vertical cylinder of `radius`.

    The text is centred on `center_x` so it sits symmetrically on the front of
    the cylinder; thickness (z) grows radially outward; height (y) stays
    vertical.
    """
    sign = -1.0 if reverse else 1.0
    r = radius + p[2]
    phi = sign * (p[0] - center_x) / radius
    x = r * math.sin(phi)
    y = r * math.cos(phi) - radius
    z = p[1]
    return (x, y, z)


def _bend_arch_point(p, radius, center_x, reverse):
    """Arc the text within its own plane - it stays flat on the face, the
    baseline just curves like a banner.  Thickness (z) is left untouched so the
    result lies on the surface; only x/y (the face plane) are bent.
    """
    r = radius + p[1]                       # letter height extends out from arc centre
    phi = (p[0] - center_x) / radius
    x = center_x + r * math.sin(phi)
    y = r * math.cos(phi) - radius
    if reverse:
        y = -y
    return (x, y, p[2])


def _arc_length_sampler(edge_or_wire, samples):
    """Discretise a path edge/wire and return a function s -> (point, tangent).

    Robust for lines, arcs, b-splines and multi-edge wires.
    """
    pts = edge_or_wire.discretize(Number=max(2, int(samples)))
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + pts[i].sub(pts[i - 1]).Length)
    total = cum[-1] if cum[-1] > 1e-9 else 1e-9

    def sample(s):
        s = min(max(s, 0.0), total)
        # locate segment
        lo, hi = 0, len(cum) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if cum[mid] < s:
                lo = mid + 1
            else:
                hi = mid
        i = max(1, lo)
        seg = cum[i] - cum[i - 1]
        t = 0.0 if seg < 1e-9 else (s - cum[i - 1]) / seg
        a, b = pts[i - 1], pts[i]
        pos = a.add(b.sub(a).multiply(t))
        tan = b.sub(a)
        if tan.Length < 1e-9:
            tan = Vector(1, 0, 0)
        else:
            tan.normalize()
        return pos, tan

    return sample, total


def _bend_path_point(p, sampler, x_min, reverse, up):
    """Place a flat point along a path: x -> arc length, y -> in-plane normal,
    z -> out-of-plane (thickness)."""
    s = p[0] - x_min
    pos, tan = sampler(s)
    # in-plane normal (rotate tangent +90 deg in XY)
    n = Vector(-tan.y, tan.x, 0.0)
    if n.Length < 1e-9:
        n = Vector(0, 1, 0)
    else:
        n.normalize()
    if reverse:
        n = n.multiply(-1.0)
    b = Vector(0, 0, 1) if up else Vector(0, 0, -1)
    out = pos.add(n.multiply(p[1])).add(b.multiply(p[2]))
    return (out.x, out.y, out.z)


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #
def apply_bend(shape, mode, params, deflection, mesh_out=None):
    """Return a bent copy of `shape`.

    mode    : "Cylinder" or "Path"  (anything else returns shape unchanged)
    params  : dict, see below
    deflection: tessellation fineness (smaller = smoother, heavier)
    mesh_out: optional list; if given, the CLOSED deformed `Mesh.Mesh` is
              appended to it.  The bend deforms a closed tessellation by moving
              vertices only, so this mesh is watertight by construction - the
              exporter consumes it directly and skips the lossy B-rep round-trip
              (no `makeShapeFromMesh`, no fuse, no open edges).

    Cylinder params: radius, reverse
    Path params:     edge (Part.Edge / Part.Wire), reverse
    """
    if mode not in ("Cylinder", "Arch", "Path"):
        return shape
    if shape is None or shape.isNull():
        return shape

    points, facets = geometry.tessellate(shape, deflection)
    if not points or not facets:
        return shape

    bb = shape.BoundBox
    x_min = bb.XMin
    center_x = (bb.XMin + bb.XMax) / 2.0

    if mode == "Cylinder":
        radius = max(1e-3, float(params.get("radius", 20.0)))
        reverse = bool(params.get("reverse", False))
        new_points = [_bend_cylinder_point(p, radius, center_x, reverse) for p in points]
    elif mode == "Arch":
        radius = max(1e-3, float(params.get("radius", 20.0)))
        reverse = bool(params.get("reverse", False))
        new_points = [_bend_arch_point(p, radius, center_x, reverse) for p in points]
    else:  # Path
        edge = params.get("edge")
        if edge is None:
            return shape
        reverse = bool(params.get("reverse", False))
        up = bool(params.get("up", True))
        n = max(64, int(bb.XLength / max(1e-3, deflection)))
        sampler, _total = _arc_length_sampler(edge, n)
        new_points = [_bend_path_point(p, sampler, x_min, reverse, up) for p in points]

    # Capture the genuinely-closed deformed mesh for the exporter (lossless,
    # watertight by construction) before the lossy B-rep round-trip below.
    if mesh_out is not None:
        try:
            mesh_out.append(geometry.mesh_from_mesh(new_points, facets))
        except Exception:
            pass

    return geometry.solid_from_mesh(new_points, facets)
