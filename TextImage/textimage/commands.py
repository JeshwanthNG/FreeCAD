# SPDX-License-Identifier: LGPL-2.1-or-later
"""GUI commands + shared actions for the TextImage workbench.

The same action functions are reused by the toolbar commands, the right-click
context menus and the double-click handler, so behaviour stays consistent.
"""

import os

import FreeCAD as App
import FreeCADGui as Gui

from PySide import QtCore, QtGui
try:
    from PySide import QtWidgets
except Exception:                       # pragma: no cover
    QtWidgets = QtGui

from . import geometry
from . import text_object
from . import image_object
from . import attach

ICON_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "Resources", "icons")


def icon(name):
    return os.path.join(ICON_DIR, name)


def _active_doc():
    return App.ActiveDocument or App.newDocument()


def _is_ours(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", None) in ("TextBody", "ImageShape")


def _main():
    return Gui.getMainWindow()


def _info(msg):
    QtWidgets.QMessageBox.information(_main(), "TextImage", msg)


def _select(obj, fit=False):
    if not App.GuiUp:
        return
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(obj)
    if fit:
        try:
            Gui.SendMsgToActiveView("ViewFit")
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Selection helpers
# --------------------------------------------------------------------------- #
def _selected_face():
    """First selected face on a non-TextImage object -> (obj, face, point, subname)."""
    for selobj in Gui.Selection.getSelectionEx():
        obj = selobj.Object
        if _is_ours(obj):
            continue
        for i, sub in enumerate(selobj.SubElementNames or []):
            if sub.startswith("Face"):
                try:
                    face = obj.Shape.getElement(sub)
                except Exception:
                    continue
                pts = selobj.PickedPoints
                point = pts[i] if i < len(pts) else face.CenterOfMass
                return obj, face, point, sub
    return None, None, None, None


def _resolve_attach(obj):
    """The part + face this object remembers sitting on -> (target, face, point)."""
    link = getattr(obj, "AttachTo", None)
    if not link:
        return None, None, None
    base, subs = link
    if base is None:
        return None, None, None
    try:
        sub = subs[0] if subs else ""
        if sub:
            face = base.Shape.getElement(sub)
        elif base.Shape.Faces:
            face = base.Shape.Faces[0]
        else:
            return None, None, None
        return base, face, obj.Placement.Base
    except Exception:
        return None, None, None


def _selected_edge(exclude=None):
    """First selected edge -> (obj, [subname]) for a Path bend."""
    for selobj in Gui.Selection.getSelectionEx():
        if exclude is not None and selobj.Object is exclude:
            continue
        for sub in selobj.SubElementNames or []:
            if sub.startswith("Edge"):
                return (selobj.Object, [sub])
    return None


def _selected_ours():
    for selobj in Gui.Selection.getSelectionEx():
        if _is_ours(selobj.Object):
            return selobj.Object
    return None


# --------------------------------------------------------------------------- #
# Dialogs
# --------------------------------------------------------------------------- #
class _TextDialog(QtWidgets.QDialog):
    def __init__(self, obj=None):
        super().__init__(_main())
        self.setWindowTitle("Edit Text" if obj else "Add Text")
        form = QtWidgets.QFormLayout(self)

        self.text = QtWidgets.QLineEdit(obj.String if obj else "Text")
        form.addRow("Text:", self.text)

        self.size = QtWidgets.QDoubleSpinBox()
        self.size.setRange(0.1, 100000.0)
        self.size.setValue(float(obj.Size) if obj else 10.0)
        form.addRow("Size (height):", self.size)

        self.thick = QtWidgets.QDoubleSpinBox()
        self.thick.setRange(0.0, 100000.0)
        self.thick.setValue(float(obj.Thickness) if obj else 2.0)
        form.addRow("Thickness:", self.thick)

        self.standing = QtWidgets.QCheckBox("Stand upright")
        if obj and getattr(obj, "Style", "Flat") == "Standing":
            self.standing.setChecked(True)
        form.addRow("", self.standing)

        row = QtWidgets.QHBoxLayout()
        self.font = QtWidgets.QLineEdit(obj.FontFile if obj else geometry.default_font())
        browse = QtWidgets.QPushButton("...")
        browse.setMaximumWidth(30)
        browse.clicked.connect(self._browse)
        row.addWidget(self.font)
        row.addWidget(browse)
        form.addRow("Font file:", row)

        bb = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _browse(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select font", os.path.dirname(self.font.text() or ""),
            "Fonts (*.ttf *.otf *.ttc *.pfb)")
        if fn:
            self.font.setText(fn)


class _ImageDialog(QtWidgets.QDialog):
    def __init__(self, obj):
        super().__init__(_main())
        self.setWindowTitle("Edit Image")
        form = QtWidgets.QFormLayout(self)

        row = QtWidgets.QHBoxLayout()
        self.file = QtWidgets.QLineEdit(obj.ImageFile)
        browse = QtWidgets.QPushButton("...")
        browse.setMaximumWidth(30)
        browse.clicked.connect(self._browse)
        row.addWidget(self.file)
        row.addWidget(browse)
        form.addRow("Image file:", row)

        self.width = QtWidgets.QDoubleSpinBox()
        self.width.setRange(0.1, 100000.0)
        self.width.setValue(float(obj.Width))
        form.addRow("Width:", self.width)

        self.thick = QtWidgets.QDoubleSpinBox()
        self.thick.setRange(0.0, 100000.0)
        self.thick.setValue(float(obj.Thickness))
        form.addRow("Thickness:", self.thick)

        self.level = QtWidgets.QSpinBox()
        self.level.setRange(0, 255)
        self.level.setValue(int(obj.RasterLevel))
        form.addRow("Raster level (PNG/JPG):", self.level)

        self.invert = QtWidgets.QCheckBox("Invert (raster)")
        self.invert.setChecked(bool(obj.Invert))
        form.addRow("", self.invert)

        self.resolution = QtWidgets.QSpinBox()
        self.resolution.setRange(16, 2048)
        self.resolution.setValue(int(obj.Resolution))
        form.addRow("Resolution (raster):", self.resolution)

        self.standing = QtWidgets.QCheckBox("Stand upright")
        self.standing.setChecked(getattr(obj, "Style", "Flat") == "Standing")
        form.addRow("", self.standing)

        bb = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _browse(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select image", os.path.dirname(self.file.text() or ""),
            "Images (*.svg *.png *.jpg *.jpeg *.bmp *.gif)")
        if fn:
            self.file.setText(fn)


class _BendDialog(QtWidgets.QDialog):
    def __init__(self, has_edge, obj=None):
        super().__init__(_main())
        self.setWindowTitle("Bend")
        form = QtWidgets.QFormLayout(self)
        self.mode = QtWidgets.QComboBox()
        self.mode.addItems(["Arch (curve flat on the face)",
                            "Cylinder (wrap upright in 3D)",
                            "Path (follow a selected edge)",
                            "None (flatten)"])
        if obj is not None:
            self.mode.setCurrentIndex(
                {"Arch": 0, "Cylinder": 1, "Path": 2, "None": 3}.get(obj.Bend, 0))
        elif has_edge:
            self.mode.setCurrentIndex(2)
        form.addRow("Mode:", self.mode)

        self.radius = QtWidgets.QDoubleSpinBox()
        self.radius.setRange(0.1, 100000.0)
        self.radius.setValue(float(obj.BendRadius) if obj else 20.0)
        form.addRow("Radius (Arch / Cylinder):", self.radius)

        self.reverse = QtWidgets.QCheckBox("Reverse direction (flip the curve)")
        if obj is not None:
            self.reverse.setChecked(bool(obj.BendReverse))
        form.addRow("", self.reverse)

        note = QtWidgets.QLabel(
            "Arch = curve the text/image like a banner, staying flat on the face "
            "(smaller radius = more curve). Path needs an edge selected too.")
        note.setWordWrap(True)
        form.addRow(note)

        bb = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def selected_mode(self):
        return ["Arch", "Cylinder", "Path", "None"][self.mode.currentIndex()]


# --------------------------------------------------------------------------- #
# Shared actions (used by commands, context menus and double-click)
# --------------------------------------------------------------------------- #
def add_text():
    target, face, point, subname = _selected_face()   # capture before the dialog
    dlg = _TextDialog()
    if not dlg.exec_():
        return
    doc = _active_doc()
    doc.openTransaction("Add Text")
    obj = text_object.make_text(doc, dlg.text.text(), dlg.font.text(), dlg.size.value())
    obj.Thickness = dlg.thick.value()
    if dlg.standing.isChecked():
        obj.Style = "Standing"
    doc.recompute()
    if face is not None:
        attach.place_centered_on_face(obj, face, point)
        try:
            obj.AttachTo = (target, [subname])       # remember the face for Emboss/Engrave
        except Exception:
            pass
    doc.commitTransaction()
    doc.recompute()
    _select(obj, fit=face is None)


def add_image():
    target, face, point, subname = _selected_face()
    fn, _f = QtWidgets.QFileDialog.getOpenFileName(
        _main(), "Select image", "",
        "Images (*.svg *.png *.jpg *.jpeg *.bmp *.gif)")
    if not fn:
        return
    doc = _active_doc()
    doc.openTransaction("Add Image")
    obj = image_object.make_image(doc, fn, 50.0)
    doc.recompute()
    if face is not None:
        attach.place_centered_on_face(obj, face, point)
        try:
            obj.AttachTo = (target, [subname])
        except Exception:
            pass
    doc.commitTransaction()
    doc.recompute()
    if obj.Shape.isNull():
        _info("Nothing was generated. For raster images, double-click to adjust "
              "the Raster level / Invert.")
    _select(obj, fit=face is None)


def edit_text(obj):
    dlg = _TextDialog(obj)
    if not dlg.exec_():
        return
    doc = obj.Document
    doc.openTransaction("Edit Text")
    obj.String = dlg.text.text()
    obj.Size = dlg.size.value()
    obj.Thickness = dlg.thick.value()
    obj.FontFile = dlg.font.text()
    obj.Style = "Standing" if dlg.standing.isChecked() else "Flat"
    doc.commitTransaction()
    doc.recompute()


def edit_image(obj):
    dlg = _ImageDialog(obj)
    if not dlg.exec_():
        return
    doc = obj.Document
    doc.openTransaction("Edit Image")
    obj.ImageFile = dlg.file.text()
    obj.Width = dlg.width.value()
    obj.Thickness = dlg.thick.value()
    obj.RasterLevel = dlg.level.value()
    obj.Invert = dlg.invert.isChecked()
    obj.Resolution = dlg.resolution.value()
    obj.Style = "Standing" if dlg.standing.isChecked() else "Flat"
    doc.commitTransaction()
    doc.recompute()


def edit_object(obj):
    kind = getattr(getattr(obj, "Proxy", None), "Type", None)
    if kind == "TextBody":
        edit_text(obj)
    elif kind == "ImageShape":
        edit_image(obj)


def move_object(obj):
    """Start FreeCAD's interactive transform dragger (mouse move/rotate)."""
    _select(obj)
    try:
        Gui.runCommand("Std_TransformManip", 0)
    except Exception:
        Gui.runCommand("Std_TransformManip")


def bend_object(obj):
    edge_link = _selected_edge(exclude=obj)
    dlg = _BendDialog(edge_link is not None, obj)
    if not dlg.exec_():
        return
    mode = dlg.selected_mode()
    doc = obj.Document
    doc.openTransaction("Bend")
    obj.Bend = mode
    obj.BendReverse = dlg.reverse.isChecked()
    if mode in ("Arch", "Cylinder"):
        obj.BendRadius = dlg.radius.value()
    elif mode == "Path":
        if edge_link is None:
            doc.abortTransaction()
            _info("Path mode needs an edge: select the object AND an edge, then Bend again.")
            return
        obj.Path = edge_link
    doc.commitTransaction()
    doc.recompute()


def attach_object(obj, mode):
    # Prefer an explicitly Ctrl-clicked face; otherwise use the face the object
    # remembers sitting on (set by 'Add on face') so we don't ask again.
    sel_t, sel_f, sel_p, _sub = _selected_face()
    att_t, att_f, att_p = _resolve_attach(obj)
    if sel_f is not None:
        target, face, point = sel_t, sel_f, sel_p
        reposition = (att_f is None) or (sel_t is not att_t)   # new/different target
    elif att_f is not None:
        target, face, point = att_t, att_f, att_p
        reposition = False                                     # already placed there
    else:
        _info("This text/image isn't on a part yet. Ctrl-click the target face "
              "on the part, then choose %s." % mode)
        return
    doc = target.Document
    doc.openTransaction(mode)
    try:
        attach.attach_boolean(doc, obj, target, face, point, mode, reposition)
        doc.commitTransaction()
    except Exception as exc:
        doc.abortTransaction()
        QtWidgets.QMessageBox.warning(_main(), "TextImage", "Failed: %s" % exc)
    doc.recompute()


def _export_objects():
    """Objects to export: the selection, or all visible shapes if nothing picked."""
    objs = [o for o in Gui.Selection.getSelection()
            if getattr(o, "Shape", None) is not None and not o.Shape.isNull()]
    if objs:
        return objs
    doc = App.ActiveDocument
    if doc is None:
        return []
    out = []
    for o in doc.Objects:
        sh = getattr(o, "Shape", None)
        if sh is None or sh.isNull():
            continue
        vo = getattr(o, "ViewObject", None)
        if vo is not None and not vo.Visibility:      # skip hidden boolean children
            continue
        out.append(o)
    return out


def export_stl_action():
    objs = _export_objects()
    if not objs:
        _info("Nothing to export. Add/select your part and text/image first.")
        return
    fn, _f = QtWidgets.QFileDialog.getSaveFileName(
        _main(), "Export Printable STL", "", "STL mesh (*.stl)")
    if not fn:
        return
    if not fn.lower().endswith(".stl"):
        fn += ".stl"
    from . import export_stl
    App.setActiveTransaction("Export STL")
    QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    try:
        method = export_stl.export_printable_stl(objs, fn)
    except Exception as exc:
        QtWidgets.QMessageBox.warning(_main(), "TextImage", "Export failed: %s" % exc)
        return
    finally:
        QtWidgets.QApplication.restoreOverrideCursor()
        App.closeActiveTransaction()
    _info("Saved a clean, watertight STL (%s):\n\n%s\n\n"
          "%d object(s) merged - ready to print, no repair needed."
          % (method, fn, len(objs)))


# --------------------------------------------------------------------------- #
# Command classes (toolbar / menu / context menu)
# --------------------------------------------------------------------------- #
class CommandAddText:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_AddText.svg"), "MenuText": "Add Text",
                "ToolTip": "Create 3D text (select a face first to place it on that face)"}

    def IsActive(self):
        return True

    def Activated(self):
        add_text()


class CommandAddImage:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_AddImage.svg"), "MenuText": "Add Image",
                "ToolTip": "Turn an SVG/PNG/JPG into 3D (select a face first to place it there)"}

    def IsActive(self):
        return True

    def Activated(self):
        add_image()


class CommandBend:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_Bend.svg"), "MenuText": "Bend",
                "ToolTip": "Wrap around a cylinder or arch along an edge"}

    def IsActive(self):
        return _selected_ours() is not None

    def Activated(self):
        obj = _selected_ours()
        if obj is None:
            _info("Select a Text or Image object first.")
            return
        bend_object(obj)


class CommandEmboss:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_Attach.svg"),
                "MenuText": "Emboss / Engrave on Face",
                "ToolTip": "Raise (emboss) or cut (engrave) onto a selected face"}

    def IsActive(self):
        return _selected_ours() is not None

    def Activated(self):
        obj = _selected_ours()
        if obj is None:
            _info("Select one Text/Image object and one target face.")
            return
        mode, ok = QtWidgets.QInputDialog.getItem(
            _main(), "Emboss / Engrave", "Operation:",
            ["Emboss (raise)", "Engrave (cut)"], 0, False)
        if not ok:
            return
        attach_object(obj, "Engrave" if mode.startswith("Engrave") else "Emboss")


class CommandMove:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_Move.svg"), "MenuText": "Move / Rotate",
                "ToolTip": "Drag the selected text/image with the mouse to move and rotate it"}

    def IsActive(self):
        return _selected_ours() is not None

    def Activated(self):
        obj = _selected_ours()
        if obj is not None:
            move_object(obj)


class CommandExportSTL:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_ExportSTL.svg"),
                "MenuText": "Export Printable STL",
                "ToolTip": "Merge the selected (or all visible) parts + text/image into "
                           "one watertight body and save a clean STL for 3D printing"}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        export_stl_action()


# --------------------------------------------------------------------------- #
def register():
    Gui.addCommand("TextImage_AddText", CommandAddText())
    Gui.addCommand("TextImage_AddImage", CommandAddImage())
    Gui.addCommand("TextImage_Bend", CommandBend())
    Gui.addCommand("TextImage_Emboss", CommandEmboss())
    Gui.addCommand("TextImage_Move", CommandMove())
    Gui.addCommand("TextImage_ExportSTL", CommandExportSTL())
