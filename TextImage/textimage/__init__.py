# SPDX-License-Identifier: LGPL-2.1-or-later
"""TextImage workbench - easily add 3D text and images to FreeCAD designs.

Sub-modules:
    geometry  - low level shape helpers (font -> faces, extrude, mesh convert)
    bend      - cylinder-wrap and arch/text-on-path deformation
    common    - shared parametric property setup + shape assembly
    raster    - PNG/JPG -> threshold outline (marching squares)
    svgimport - SVG -> vector faces
    attach    - emboss / engrave onto a selected face (parametric boolean)
    text_object  - the TextBody parametric object
    image_object - the ImageShape parametric object
    viewprovider - shared view provider (icons)
    commands  - GUI command classes
"""

import os

__version__ = "0.1.0"

# Resolved from this file's real location, so it is correct no matter where the
# addon is installed (and works even when InitGui.py is run via exec, where
# __file__ is not defined).
ADDON_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_DIR = os.path.join(ADDON_DIR, "Resources", "icons")
