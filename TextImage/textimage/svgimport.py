# SPDX-License-Identifier: LGPL-2.1-or-later
"""SVG -> vector faces, reusing Draft's importSVG parser.

The SVG is loaded into a temporary (hidden) document so we can harvest clean
B-rep wires/faces, then that document is discarded.  This is the high quality
path for logos: no rasterisation, fully scalable.
"""

import FreeCAD as App
import Part

Vector = App.Vector


def _faces_from_doc(doc):
    shapes = []
    for o in doc.Objects:
        sh = getattr(o, "Shape", None)
        if sh is not None and not sh.isNull():
            shapes.append(sh)
    if not shapes:
        return []
    comp = Part.Compound(shapes)
    faces = list(comp.Faces)
    if not faces:
        try:
            wires = Part.Compound(comp.Edges).connectEdgesToWires().Wires
        except Exception:
            wires = comp.Wires
        closed = [w for w in wires if w.isClosed()]
        if closed:
            try:
                faces = Part.makeFace(closed, "Part::FaceMakerBullseye").Faces
            except Part.OCCError:
                faces = [Part.Face(w) for w in closed]
    return [f.copy() for f in faces]


def svg_to_faces(path, width=0.0):
    """Return (faces, height): SVG filled paths as XY faces, +Y up.

    If `width` > 0 the result is scaled so its overall width equals `width` mm.
    """
    import importSVG

    try:
        tmp = App.newDocument("TextImage_SVGTmp", hidden=True)
    except TypeError:
        tmp = App.newDocument("TextImage_SVGTmp")
    name = tmp.Name
    try:
        importSVG.insert(path, name)
        faces = _faces_from_doc(App.getDocument(name))
    finally:
        try:
            App.closeDocument(name)
        except Exception:
            pass

    if not faces:
        raise ValueError("SVG has no closed/fillable paths to extrude")

    bb = Part.Compound(faces).BoundBox
    for f in faces:
        f.translate(Vector(-bb.XMin, -bb.YMin, 0.0))

    height = bb.YLength
    if width and bb.XLength > 1e-9:
        s = float(width) / bb.XLength
        mtx = App.Matrix()
        mtx.scale(s, s, s)
        faces = [f.transformGeometry(mtx) for f in faces]
        height = bb.YLength * s
    return faces, height
