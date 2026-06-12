# SPDX-License-Identifier: LGPL-2.1-or-later
"""Shared view provider - just supplies the tree/3D icon.

Shape display itself is handled by the built-in Part::FeaturePython view
provider; this only customises the icon and persists which icon to use.
"""

import os

ICON_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "Resources", "icons")


class ViewProviderTextImage:
    def __init__(self, vobj, icon="TextImage_AddText.svg"):
        self.icon_name = icon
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
    # persistence (FreeCAD 1.x prefers dumps/loads, older uses get/set)
    # ------------------------------------------------------------------ #
    def dumps(self):
        return {"icon": getattr(self, "icon_name", "TextImage_AddText.svg")}

    def loads(self, state):
        if isinstance(state, dict):
            self.icon_name = state.get("icon", "TextImage_AddText.svg")
        return None

    __getstate__ = dumps
    __setstate__ = loads
