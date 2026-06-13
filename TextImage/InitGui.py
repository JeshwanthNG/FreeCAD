# SPDX-License-Identifier: LGPL-2.1-or-later
"""TextImage workbench - GUI initialisation (run when the FreeCAD GUI starts).

NOTE: FreeCAD loads this file with exec() inside a function, so module-level
names are NOT visible to the workbench methods.  Everything the methods need is
therefore imported/computed locally inside the methods.
"""

import FreeCADGui as Gui


class TextImageWorkbench(Gui.Workbench):
    """Easily add 3D text and images (SVG/PNG/JPG) to your designs."""

    MenuText = "TextImage"
    ToolTip = "Add 3D text and images to your designs - stand, bend, emboss, engrave"

    def __init__(self):
        import os
        icon_dir = ""
        try:
            import textimage
            icon_dir = textimage.ICON_DIR
        except Exception:
            try:
                import FreeCAD
                icon_dir = os.path.join(FreeCAD.getUserAppDataDir(),
                                        "Mod", "TextImage", "Resources", "icons")
            except Exception:
                icon_dir = ""
        self.__class__.Icon = os.path.join(icon_dir, "TextImage_Workbench.svg")

    def Initialize(self):
        from textimage import commands
        commands.register()
        cmds = [
            "TextImage_AddText",
            "TextImage_AddImage",
            "TextImage_Bend",
            "TextImage_Emboss",
            "TextImage_Move",
            "TextImage_ExportSTL",
        ]
        self.appendToolbar("TextImage", cmds)
        self.appendMenu("TextImage", cmds)
        # Right-click in the 3D view (while in this workbench) -> add on selected face
        self.appendContextMenu("TextImage", ["TextImage_AddText", "TextImage_AddImage"])
        import FreeCAD
        FreeCAD.Console.PrintLog("TextImage workbench loaded.\n")

    def Activated(self):
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(TextImageWorkbench())
