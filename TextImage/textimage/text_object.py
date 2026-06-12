# SPDX-License-Identifier: LGPL-2.1-or-later
"""The TextBody parametric object - 3D text you can stand up, bend and attach."""

import FreeCAD as App

from . import geometry
from . import common
from .viewprovider import ViewProviderTextImage

TEXT_GROUP = "Text"


class TextBody:
    """Proxy for a Part::FeaturePython that turns a string into 3D geometry."""

    def __init__(self, obj):
        obj.Proxy = self
        self.Type = "TextBody"
        self.add_properties(obj)

    # ------------------------------------------------------------------ #
    def add_properties(self, obj):
        props = obj.PropertiesList
        if "String" not in props:
            obj.addProperty("App::PropertyString", "String", TEXT_GROUP,
                             "The text to create").String = "Text"
        if "FontFile" not in props:
            obj.addProperty("App::PropertyFile", "FontFile", TEXT_GROUP,
                             "TTF/OTF/TTC font file").FontFile = geometry.default_font()
        if "Size" not in props:
            obj.addProperty("App::PropertyLength", "Size", TEXT_GROUP,
                             "Cap height of the text").Size = 10.0
        if "Tracking" not in props:
            obj.addProperty("App::PropertyDistance", "Tracking", TEXT_GROUP,
                            "Extra spacing between characters").Tracking = 0.0
        if "MakeFace" not in props:
            obj.addProperty("App::PropertyBool", "MakeFace", TEXT_GROUP,
                            "Fill the letters (needed for a 3D solid)").MakeFace = True
        common.add_common_properties(obj)

    # ------------------------------------------------------------------ #
    def onDocumentRestored(self, obj):
        self.Type = "TextBody"
        self.add_properties(obj)

    def execute(self, obj):
        font = obj.FontFile
        if not geometry.is_supported_font(font):
            App.Console.PrintError(
                "TextImage: '%s' - set a valid TTF/OTF font in the FontFile "
                "property.\n" % obj.Label)
            return
        make_face = bool(getattr(obj, "MakeFace", True))
        shapes2d = geometry.make_text_faces(
            obj.String, font, float(obj.Size), float(obj.Tracking), make_face)
        if not shapes2d:
            App.Console.PrintWarning("TextImage: nothing to build for '%s'.\n" % obj.Label)
            return
        if not make_face:
            obj.Shape = geometry.compound(shapes2d)
            return
        shape = common.finalize_shape(obj, shapes2d)
        if shape is not None and not shape.isNull():
            obj.Shape = shape

    # ------------------------------------------------------------------ #
    def dumps(self):
        return {"Type": self.Type}

    def loads(self, state):
        self.Type = "TextBody"
        return None

    __getstate__ = dumps
    __setstate__ = loads


# --------------------------------------------------------------------------- #
def make_text(doc=None, string="Text", font=None, size=10.0):
    """Create a TextBody object in `doc` (active document by default)."""
    if doc is None:
        doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument()
    obj = doc.addObject("Part::FeaturePython", "Text")
    TextBody(obj)
    obj.String = string
    if font:
        obj.FontFile = font
    obj.Size = size
    if App.GuiUp:
        ViewProviderTextImage(obj.ViewObject, "TextImage_AddText.svg")
    doc.recompute()
    return obj
