# SPDX-License-Identifier: LGPL-2.1-or-later
"""GUI commands for the TextImage workbench."""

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
    doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument()
    return doc


def _is_ours(obj):
    proxy = getattr(obj, "Proxy", None)
    return getattr(proxy, "Type", None) in ("TextBody", "ImageShape")


# --------------------------------------------------------------------------- #
# Add Text
# --------------------------------------------------------------------------- #
class _TextDialog(QtWidgets.QDialog):
    def __init__(self):
        super().__init__(Gui.getMainWindow())
        self.setWindowTitle("Add Text")
        form = QtWidgets.QFormLayout(self)

        self.text = QtWidgets.QLineEdit("Text")
        form.addRow("Text:", self.text)

        self.size = QtWidgets.QDoubleSpinBox()
        self.size.setRange(0.1, 100000.0)
        self.size.setValue(10.0)
        form.addRow("Size (height):", self.size)

        self.thick = QtWidgets.QDoubleSpinBox()
        self.thick.setRange(0.0, 100000.0)
        self.thick.setValue(2.0)
        form.addRow("Thickness:", self.thick)

        self.standing = QtWidgets.QCheckBox("Stand upright")
        form.addRow("", self.standing)

        font_row = QtWidgets.QHBoxLayout()
        self.font = QtWidgets.QLineEdit(geometry.default_font())
        browse = QtWidgets.QPushButton("...")
        browse.setMaximumWidth(30)
        browse.clicked.connect(self._browse)
        font_row.addWidget(self.font)
        font_row.addWidget(browse)
        form.addRow("Font file:", font_row)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select font", os.path.dirname(self.font.text() or ""),
            "Fonts (*.ttf *.otf *.ttc *.pfb)")
        if fn:
            self.font.setText(fn)


class CommandAddText:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_AddText.svg"),
                "MenuText": "Add Text",
                "ToolTip": "Create 3D text you can stand up, bend and emboss"}

    def IsActive(self):
        return True

    def Activated(self):
        dlg = _TextDialog()
        if not dlg.exec_():
            return
        doc = _active_doc()
        doc.openTransaction("Add Text")
        obj = text_object.make_text(doc, dlg.text.text(), dlg.font.text(), dlg.size.value())
        obj.Thickness = dlg.thick.value()
        if dlg.standing.isChecked():
            obj.Style = "Standing"
        doc.commitTransaction()
        doc.recompute()
        if App.GuiUp:
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(obj)
            try:
                Gui.SendMsgToActiveView("ViewFit")
            except Exception:
                pass


# --------------------------------------------------------------------------- #
# Add Image
# --------------------------------------------------------------------------- #
class CommandAddImage:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_AddImage.svg"),
                "MenuText": "Add Image",
                "ToolTip": "Turn an SVG / PNG / JPG into 3D geometry"}

    def IsActive(self):
        return True

    def Activated(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            Gui.getMainWindow(), "Select image", "",
            "Images (*.svg *.png *.jpg *.jpeg *.bmp *.gif)")
        if not fn:
            return
        doc = _active_doc()
        doc.openTransaction("Add Image")
        obj = image_object.make_image(doc, fn, 50.0)
        doc.commitTransaction()
        doc.recompute()
        if obj.Shape.isNull():
            QtWidgets.QMessageBox.information(
                Gui.getMainWindow(), "TextImage",
                "Nothing was generated. For raster images try adjusting the "
                "RasterLevel / Invert properties.")
        if App.GuiUp:
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(obj)
            try:
                Gui.SendMsgToActiveView("ViewFit")
            except Exception:
                pass


# --------------------------------------------------------------------------- #
# Bend
# --------------------------------------------------------------------------- #
class _BendDialog(QtWidgets.QDialog):
    def __init__(self, has_edge):
        super().__init__(Gui.getMainWindow())
        self.setWindowTitle("Bend")
        form = QtWidgets.QFormLayout(self)

        self.mode = QtWidgets.QComboBox()
        self.mode.addItems(["Cylinder (wrap)", "Path (arch along edge)", "None (flatten)"])
        if has_edge:
            self.mode.setCurrentIndex(1)
        form.addRow("Mode:", self.mode)

        self.radius = QtWidgets.QDoubleSpinBox()
        self.radius.setRange(0.1, 100000.0)
        self.radius.setValue(20.0)
        form.addRow("Cylinder radius:", self.radius)

        self.reverse = QtWidgets.QCheckBox("Reverse direction")
        form.addRow("", self.reverse)

        if not has_edge:
            note = QtWidgets.QLabel("Tip: select the object AND an edge to arch along a path.")
            note.setWordWrap(True)
            form.addRow(note)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def selected_mode(self):
        return ["Cylinder", "Path", "None"][self.mode.currentIndex()]


class CommandBend:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_Bend.svg"),
                "MenuText": "Bend",
                "ToolTip": "Wrap the selected text/image around a cylinder or arch it along an edge"}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        target = None
        edge_link = None
        for selobj in Gui.Selection.getSelectionEx():
            obj = selobj.Object
            if _is_ours(obj) and target is None:
                target = obj
            elif selobj.SubElementNames:
                for sub in selobj.SubElementNames:
                    if sub.startswith("Edge"):
                        edge_link = (obj, [sub])
                        break
        if target is None:
            QtWidgets.QMessageBox.information(
                Gui.getMainWindow(), "Bend",
                "Select a Text or Image object first (optionally also an edge "
                "to arch the text along).")
            return

        dlg = _BendDialog(edge_link is not None)
        if not dlg.exec_():
            return
        mode = dlg.selected_mode()
        doc = target.Document
        doc.openTransaction("Bend")
        target.Bend = mode
        target.BendReverse = dlg.reverse.isChecked()
        if mode == "Cylinder":
            target.BendRadius = dlg.radius.value()
        elif mode == "Path":
            if edge_link is None:
                QtWidgets.QMessageBox.information(
                    Gui.getMainWindow(), "Bend",
                    "Path mode needs an edge - select the object and an edge, then retry.")
                doc.abortTransaction()
                return
            target.Path = edge_link
        doc.commitTransaction()
        doc.recompute()


# --------------------------------------------------------------------------- #
# Emboss / Engrave onto a face
# --------------------------------------------------------------------------- #
class CommandEmboss:
    def GetResources(self):
        return {"Pixmap": icon("TextImage_Attach.svg"),
                "MenuText": "Emboss / Engrave on Face",
                "ToolTip": "Raise (emboss) or cut (engrave) the selected text/image onto a face"}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        tool = None
        target = None
        face = None
        point = None
        for selobj in Gui.Selection.getSelectionEx():
            obj = selobj.Object
            if _is_ours(obj) and tool is None:
                tool = obj
                continue
            for i, sub in enumerate(selobj.SubElementNames or []):
                if sub.startswith("Face") and target is None:
                    target = obj
                    face = obj.Shape.getElement(sub)
                    pts = selobj.PickedPoints
                    point = pts[i] if i < len(pts) else face.CenterOfMass
                    break

        if tool is None or target is None or face is None:
            QtWidgets.QMessageBox.information(
                Gui.getMainWindow(), "Emboss / Engrave",
                "Select one Text/Image object and one face of the target solid.")
            return

        mode, ok = QtWidgets.QInputDialog.getItem(
            Gui.getMainWindow(), "Emboss / Engrave", "Operation:",
            ["Emboss (raise)", "Engrave (cut)"], 0, False)
        if not ok:
            return
        mode = "Engrave" if mode.startswith("Engrave") else "Emboss"

        doc = target.Document
        doc.openTransaction(mode)
        try:
            attach.attach_to_face(doc, tool, target, face, point, mode)
            doc.commitTransaction()
        except Exception as exc:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Emboss / Engrave", "Failed: %s" % exc)
        doc.recompute()


# --------------------------------------------------------------------------- #
def register():
    Gui.addCommand("TextImage_AddText", CommandAddText())
    Gui.addCommand("TextImage_AddImage", CommandAddImage())
    Gui.addCommand("TextImage_Bend", CommandBend())
    Gui.addCommand("TextImage_Emboss", CommandEmboss())
