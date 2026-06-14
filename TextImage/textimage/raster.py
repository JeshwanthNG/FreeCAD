# SPDX-License-Identifier: LGPL-2.1-or-later
"""PNG / JPG / BMP raster image -> crisp extrudable outlines.

The image is read with Qt (always available inside FreeCAD, no extra
dependency), thresholded at `level` (the "raster level"), and the boundary
between solid and background pixels is traced into closed polygons.  Holes are
handled automatically by the bullseye face maker, exactly like text glyphs.
"""

import FreeCAD as App
import Part

Vector = App.Vector


# --------------------------------------------------------------------------- #
def _field_from_qimage(img, level, invert, max_pixels):
    """Build (field, W, H) from an already-loaded QImage.

    field[r][c] is True where the pixel is solid (dark and opaque) after the
    `level`/`invert` threshold.  Shared by the PNG path and the SVG-raster path.
    """
    from PySide import QtCore, QtGui

    w, h = img.width(), img.height()
    longest = max(w, h)
    if longest > max_pixels:
        scale = float(max_pixels) / float(longest)
        img = img.scaled(max(1, int(w * scale)), max(1, int(h * scale)),
                         QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
        w, h = img.width(), img.height()

    qgray = QtGui.qGray
    qalpha = QtGui.qAlpha
    field = []
    for r in range(h):
        row = []
        for c in range(w):
            rgb = img.pixel(c, r)
            if qalpha(rgb) < 128:
                solid = False                       # transparent = background
            else:
                dark = qgray(rgb) <= level          # dark pixels are solid...
                solid = (not dark) if invert else dark
            row.append(solid)
        field.append(row)
    return field, w, h


def _read_field(path, level, invert, max_pixels):
    """Return (field, W, H): field[r][c] is True where the pixel is solid."""
    from PySide import QtGui

    img = QtGui.QImage(path)
    if img.isNull():
        raise ValueError("could not read image: %s" % path)
    return _field_from_qimage(img, level, invert, max_pixels)


def _boundary_edges(field, W, H):
    """Collect unit edges separating solid from non-solid pixels.

    Corner coordinates are integers in [0..W] x [0..H], with image row 0 at the
    top (flipped to a proper +Y-up plane later).
    """
    def inside(c, r):
        return 0 <= c < W and 0 <= r < H and field[r][c]

    edges = []
    for r in range(H):
        for c in range(W):
            if not field[r][c]:
                continue
            a = (c, r)
            b = (c + 1, r)
            cc = (c + 1, r + 1)
            d = (c, r + 1)
            if not inside(c, r - 1):
                edges.append((a, b))     # top
            if not inside(c, r + 1):
                edges.append((d, cc))    # bottom
            if not inside(c - 1, r):
                edges.append((a, d))     # left
            if not inside(c + 1, r):
                edges.append((b, cc))    # right
    return edges


def _trace_loops(edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    used = set()
    loops = []
    for start in list(adj.keys()):
        for first in adj[start]:
            if frozenset((start, first)) in used:
                continue
            used.add(frozenset((start, first)))
            loop = [start]
            prev, cur = start, first
            guard = 0
            while cur != start and guard < 10 ** 7:
                guard += 1
                loop.append(cur)
                nxt = None
                for cand in adj[cur]:
                    if frozenset((cur, cand)) not in used:
                        nxt = cand
                        break
                if nxt is None:
                    break
                used.add(frozenset((cur, nxt)))
                prev, cur = cur, nxt
            if len(loop) >= 3:
                loops.append(loop)
    return loops


def _simplify(points):
    """Drop colinear corners from a staircase loop."""
    n = len(points)
    if n < 3:
        return points
    out = []
    for i in range(n):
        a = points[i - 1]
        b = points[i]
        c = points[(i + 1) % n]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cross) > 1e-9:
            out.append(b)
    return out if len(out) >= 3 else points


# --------------------------------------------------------------------------- #
def image_to_faces(path, level=128, invert=False, max_pixels=256, width=50.0):
    """Return (faces, height) for a raster image.

    faces  : list of Part.Face lying in the XY plane, the image's full width
             scaled to `width` mm, +Y up.
    height : resulting height in mm (keeps the image aspect ratio).
    """
    field, W, H = _read_field(path, int(level), bool(invert), int(max_pixels))
    return _faces_from_field(field, W, H, width)


def _faces_from_field(field, W, H, width):
    """Trace a boolean pixel field into Part faces (shared by raster + SVG)."""
    edges = _boundary_edges(field, W, H)
    if not edges:
        raise ValueError("threshold produced an empty outline - adjust the level / invert")

    scale = float(width) / float(W)
    wires = []
    for loop in _trace_loops(edges):
        simple = _simplify(loop)
        pts = [Vector(c * scale, (H - r) * scale, 0.0) for (c, r) in simple]
        if len(pts) < 3:
            continue
        pts.append(pts[0])
        try:
            wires.append(Part.makePolygon(pts))
        except Exception:
            pass
    if not wires:
        raise ValueError("could not build outline wires")

    try:
        faces = Part.makeFace(wires, "Part::FaceMakerBullseye").Faces
    except Part.OCCError:
        faces = [Part.Face(w) for w in wires if w.isClosed()]
    return list(faces), H * scale


# --------------------------------------------------------------------------- #
# SVG -> high-resolution raster -> outline (logo line-art only, no block)
# --------------------------------------------------------------------------- #
def render_svg_to_qimage(path, longest_side):
    """Render an SVG to a transparent ARGB32 QImage whose longest side is
    `longest_side` px, preserving the viewBox aspect ratio.

    Returns None if QtSvg is unavailable or the SVG cannot be rendered, so the
    caller can fall back to the vector importer.
    """
    try:
        from PySide.QtSvg import QSvgRenderer
        from PySide import QtCore, QtGui
    except Exception:
        try:
            from PySide6.QtSvg import QSvgRenderer
            from PySide6 import QtCore, QtGui
        except Exception:
            return None
    try:
        renderer = QSvgRenderer(path)
        if not renderer.isValid():
            return None
        vb = renderer.viewBoxF()
        src_w = vb.width() if vb.width() > 0 else float(renderer.defaultSize().width())
        src_h = vb.height() if vb.height() > 0 else float(renderer.defaultSize().height())
        if src_w <= 0 or src_h <= 0:
            src_w = src_h = float(longest_side)
        scale = float(longest_side) / max(src_w, src_h)
        out_w = max(1, int(round(src_w * scale)))
        out_h = max(1, int(round(src_h * scale)))
        image = QtGui.QImage(QtCore.QSize(out_w, out_h), QtGui.QImage.Format_ARGB32)
        image.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(image)
        try:
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
            renderer.render(painter, QtCore.QRectF(0, 0, out_w, out_h))
        finally:
            painter.end()
        return image
    except Exception:
        return None


def svg_outline_to_faces(path, level=128, invert=False, max_pixels=600, width=50.0):
    """Rasterise an SVG with QtSvg, then trace the dark line-art into faces.

    Light background plates render light (dropped by the dark<=level threshold)
    and fill:none areas render nothing, so only the logo line-art survives.
    Raises ValueError if the SVG could not be rendered (caller may fall back).
    """
    img = render_svg_to_qimage(path, int(max_pixels))
    if img is None or img.isNull():
        raise ValueError("QtSvg unavailable or SVG could not be rendered")
    field, W, H = _field_from_qimage(img, int(level), bool(invert), int(max_pixels))
    return _faces_from_field(field, W, H, width)
