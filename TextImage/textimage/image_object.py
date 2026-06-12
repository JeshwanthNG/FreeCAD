# SPDX-License-Identifier: LGPL-2.1-or-later
"""The ImageShape parametric object.

Turns an SVG / PNG / JPG into 3D geometry:
    * SVG          -> clean vector faces (RasterLevel ignored)
    * PNG/JPG/BMP  -> threshold the brightness at RasterLevel, trace the
                      outline, extrude.
Bending / standing / attaching are shared with TextBody.
"""

import os

import FreeCAD as App

from . import common
from . import raster
from . import svgimport
from .viewprovider import ViewProviderTextImage

IMG_GROUP = "Image"
RASTER_EXT = (".png", ".jpg", ".jpeg", ".bmp", ".gif")


class ImageShape:
    def __init__(self, obj):
        obj.Proxy = self
        self.Type = "ImageShape"
        self.add_properties(obj)

    # ------------------------------------------------------------------ #
    def add_properties(self, obj):
        props = obj.PropertiesList
        if "ImageFile" not in props:
            obj.addProperty("App::PropertyFile", "ImageFile", IMG_GROUP,
                            "SVG / PNG / JPG / BMP file")
        if "Width" not in props:
            obj.addProperty("App::PropertyLength", "Width", IMG_GROUP,
                            "Overall width of the result").Width = 50.0
        if "RasterLevel" not in props:
            obj.addProperty("App::PropertyIntegerConstraint", "RasterLevel", IMG_GROUP,
                            "Brightness cutoff for raster images (0-255): "
                            "pixels darker than this become solid")
            obj.RasterLevel = (128, 0, 255, 1)
        if "Invert" not in props:
            obj.addProperty("App::PropertyBool", "Invert", IMG_GROUP,
                            "Swap which side of the raster level is solid").Invert = False
        if "Resolution" not in props:
            obj.addProperty("App::PropertyIntegerConstraint", "Resolution", IMG_GROUP,
                            "Max pixels along the longest side (raster detail)")
            obj.Resolution = (256, 16, 2048, 16)
        common.add_common_properties(obj)

    # ------------------------------------------------------------------ #
    def onDocumentRestored(self, obj):
        self.Type = "ImageShape"
        self.add_properties(obj)

    def execute(self, obj):
        path = obj.ImageFile
        if not path or not os.path.exists(path):
            App.Console.PrintError(
                "TextImage: image file not found for '%s'.\n" % obj.Label)
            return
        ext = os.path.splitext(path)[1].lower()
        width = float(obj.Width)
        try:
            if ext == ".svg":
                faces, _h = svgimport.svg_to_faces(path, width)
            elif ext in RASTER_EXT:
                faces, _h = raster.image_to_faces(
                    path, int(obj.RasterLevel), bool(obj.Invert),
                    int(obj.Resolution), width)
            else:
                App.Console.PrintError(
                    "TextImage: unsupported image type '%s'.\n" % ext)
                return
        except Exception as exc:
            App.Console.PrintError("TextImage: %s\n" % exc)
            return

        shape = common.finalize_shape(obj, faces)
        if shape is not None and not shape.isNull():
            obj.Shape = shape

    # ------------------------------------------------------------------ #
    def dumps(self):
        return {"Type": self.Type}

    def loads(self, state):
        self.Type = "ImageShape"
        return None

    __getstate__ = dumps
    __setstate__ = loads


# --------------------------------------------------------------------------- #
def make_image(doc=None, path="", width=50.0):
    if doc is None:
        doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument()
    label = "Image"
    if path:
        label = os.path.splitext(os.path.basename(path))[0] or "Image"
    obj = doc.addObject("Part::FeaturePython", "Image")
    ImageShape(obj)
    obj.Label = label
    if path:
        obj.ImageFile = path
    obj.Width = width
    if App.GuiUp:
        ViewProviderTextImage(obj.ViewObject, "TextImage_AddImage.svg")
    doc.recompute()
    return obj
