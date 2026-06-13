# SPDX-License-Identifier: LGPL-2.1-or-later
"""Shared view provider.

Supplies the tree/3D icon, opens the edit dialog on double-click, and builds the
per-object right-click menu (Edit / Move / Bend / Emboss / Engrave).  Shape
display itself is handled by the built-in Part::FeaturePython view provider.
"""

import os

ICON_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "Resources", "icons")


class ViewProviderTextImage:
    def __init__(self, vobj, icon="TextImage_AddText.svg"):
        self.icon_name = icon
        self.Object = vobj.Object
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        path = os.path.join(ICON_DIR, getattr(self, "icon_name", "TextImage_AddText.svg"))
        if os.path.exists(path):
            return path
        return os.path.join(ICON_DIR, "TextImage_AddText.svg")

    def claimChildren(self):
        return []

    # ------------------------------------------------------------------ #
    # Interaction
    # ------------------------------------------------------------------ #
    def doubleClicked(self, vobj):
        from . import commands
        commands.edit_object(vobj.Object)
        return True

    def setupContextMenu(self, vobj, menu):
        self.Object = vobj.Object
        menu.addAction("Edit…").triggered.connect(self._edit)
        menu.addAction("Move / rotate (drag)").triggered.connect(self._move)
        menu.addAction("Bend…").triggered.connect(self._bend)
        menu.addSeparator()
        menu.addAction("Emboss on selected face").triggered.connect(self._emboss)
        menu.addAction("Engrave on selected face").triggered.connect(self._engrave)
        menu.addSeparator()
        menu.addAction("Export printable STL…").triggered.connect(self._export_stl)

    # bound-method slots (avoid lambda garbage-collection issues in PySide)
    def _edit(self, *a):
        from . import commands
        commands.edit_object(self.Object)

    def _move(self, *a):
        from . import commands
        commands.move_object(self.Object)

    def _bend(self, *a):
        from . import commands
        commands.bend_object(self.Object)

    def _emboss(self, *a):
        from . import commands
        commands.attach_object(self.Object, "Emboss")

    def _engrave(self, *a):
        from . import commands
        commands.attach_object(self.Object, "Engrave")

    def _export_stl(self, *a):
        from . import commands
        commands.export_stl_action()

    # ------------------------------------------------------------------ #
    # persistence
    # ------------------------------------------------------------------ #
    def dumps(self):
        return {"icon": getattr(self, "icon_name", "TextImage_AddText.svg")}

    def loads(self, state):
        if isinstance(state, dict):
            self.icon_name = state.get("icon", "TextImage_AddText.svg")
        return None

    __getstate__ = dumps
    __setstate__ = loads
