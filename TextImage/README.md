# TextImage — a FreeCAD workbench for 3D text & images

Easily add **3D text** and **images** (SVG / PNG / JPG) to your FreeCAD designs:
drop them straight onto a face, **stand** text up, **bend** it (arc on the face,
wrap around a cylinder, or follow an edge), threshold raster images into clean
outlines, **emboss/engrave** onto a part, **move it with the mouse**, and export
a **print-ready, watertight STL** in one click.

- **FreeCAD:** 1.1+ (developed and verified on 1.1.1)
- **Language:** 100% Python — no compilation
- **Dependencies:** none beyond what ships with FreeCAD (`Part`, `Draft`, `Mesh`,
  `MeshPart`, and the bundled Qt). `numpy` is used only if present, to speed up raster.
- **License:** LGPL-2.1-or-later

---

## Table of contents
- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Property reference](#property-reference)
- [How it works](#how-it-works-architecture)
- [Testing](#testing)
- [Project layout](#project-layout)
- [Limitations & notes](#limitations--notes)
- [Development notes](#development-notes)
- [License](#license)

---

## Features

| Capability | What you get |
|---|---|
| **Add on a face** | Select a face, right-click → *Add Text/Image* — it's created centered on that face, oriented to it. |
| **Add text** | Dialog (text, size, thickness, font, stand-upright) → fully parametric 3D text. |
| **Stand it up** | `Thickness` gives a 3D body; `Style = Standing` stands the letters upright. |
| **Bend — Arch** | Curve text/image like a banner **flat on the face** (no edge needed). |
| **Bend — Cylinder** | Wrap upright around a cylinder of a chosen radius (mugs, rings, tubes). |
| **Bend — Path** | Follow a selected edge/sketch (line, arc, spline). |
| **Image — SVG** | `Outline` mode renders the SVG and traces only the dark line-art (clean logos, ignores background plates); `Vector` mode keeps every fill. |
| **Image — raster (PNG/JPG/BMP)** | Brightness thresholded at **RasterLevel**, outline traced (holes and all) and extruded. |
| **Edit** | Double-click any object → edit dialog (text, size, raster level…). |
| **Move / rotate** | Drag it with the mouse via FreeCAD's transform handles. |
| **Emboss / Engrave** | Raise or cut text/image onto a face (parametric boolean). |
| **Export Printable STL** | Merge everything into one watertight, manifold STL — no slicer "repair" needed. |

Everything is parametric — change the string, font, raster level, bend radius,
etc. in the **Data** panel (or the edit dialog) and the geometry rebuilds.

---

## Installation

Classic Mod-folder workbench → copy + restart.

1. Copy this whole folder into your FreeCAD user `Mod` directory, **named exactly
   `TextImage`**:
   - **Windows:** `%APPDATA%\FreeCAD\<version>\Mod\TextImage`
     (FreeCAD 1.1 uses a versioned dir, e.g. `…\FreeCAD\v1-1\Mod\TextImage`)
   - **Linux:** `~/.local/share/FreeCAD/Mod/TextImage`
   - **macOS:** `~/Library/Application Support/FreeCAD/Mod/TextImage`
2. **Restart FreeCAD.**
3. Pick **TextImage** from the workbench dropdown.

> `package.xml` includes `<subdirectory>./</subdirectory>` so FreeCAD finds the
> root `InitGui.py` (see [Development notes](#development-notes)).

Verify via the Python console (`View → Panels → Python console`):

```python
exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_textimage.py").read())
```
Expect `--- ALL PASS ---`.

---

## Usage

Switch to the **TextImage** workbench. Toolbar: **Add Text · Add Image · Bend ·
Emboss · Move · Export STL** (also in the *TextImage* menu).

### Add text / image onto a face
1. Click a **face** of your part to select it.
2. **Right-click → TextImage → Add Text** (or the toolbar **Add Text**). For images, **Add Image**.
3. It lands centered on that face. *(No face selected → created at the origin.)*

### Edit
**Double-click** the text/image → dialog to change the text, **size**, thickness,
font, raster level, etc. (Or right-click → *Edit…*, or use the **Data** panel.)

### Move & rotate with the mouse
Select it → toolbar **Move** (or right-click → *Move / rotate (drag)*) → drag the
on-screen arrows to move, the ring to rotate.

### Bend
Select the object → **Bend**:
- **Arch** — curves it like a banner, staying flat on the face. Smaller **radius** = more curve; **Reverse** flips the curve. *No edge needed.*
- **Cylinder** — wraps it upright around a cylinder of `BendRadius`.
- **Path** — also select an **edge** first; it follows that curve.

### Emboss / Engrave
Select the object **and** a target face (Ctrl-click the face) → **Emboss** (raise)
or **Engrave** (cut). Creates a parametric `Part::Fuse` / `Part::Cut`.

### Export a printable STL
Select your part + text/image (or nothing, to grab everything visible) →
**Export Printable STL** → choose a filename. It merges everything into one
**watertight, manifold** body and writes the STL — load it in any slicer with no
"non-manifold"/repair warning.

### Scripting
```python
from textimage.text_object import make_text
from textimage.image_object import make_image
from textimage.export_stl import export_printable_stl

t = make_text(string="Hello", size=12); t.Thickness = 3
t.Bend = "Arch"; t.BendRadius = 60
App.ActiveDocument.recompute()

export_printable_stl(App.ActiveDocument.Objects, r"/path/out.stl")
```

---

## Property reference

| Property | Object | Meaning |
|---|---|---|
| `String` | Text | Text to render |
| `FontFile` | Text | TTF / OTF / TTC font |
| `Size` | Text | Cap height |
| `Tracking` | Text | Extra inter-character spacing |
| `MakeFace` | Text | Fill letters (needed for a 3D solid) |
| `ImageFile` | Image | SVG / PNG / JPG / BMP |
| `SvgMode` | Image | `Auto` / `Outline (logo only)` / `Vector (all fills)` |
| `RasterLevel` | Image | Brightness threshold 0–255 (raster & SVG-outline) |
| `Invert` | Image | Swap solid/background |
| `Resolution` | Image | Raster / SVG-outline detail in pixels |
| `Width` | Image | Overall width in mm |
| `Thickness` | both | 3D extrusion depth |
| `Style` | both | `Flat` or `Standing` |
| `Bend` | both | `None` / `Arch` / `Cylinder` / `Path` |
| `BendRadius` | both | Radius for Arch & Cylinder |
| `Path` | both | Edge/wire to follow (`Bend = Path`) |
| `BendReverse` | both | Flip the bend |
| `Refinement` | both | Bend smoothness (smaller = smoother, slower) |

---

## How it works (architecture)

Single-responsibility modules under `textimage/`:

| Module | Responsibility |
|---|---|
| `geometry.py` | Font → 2D faces (`Part.makeWireString` + robust face-maker), extrusion, tessellate ↔ solid round-trip. |
| `bend.py` | Bend engine — **Arch** (in-plane), **Cylinder** (wrap), **Path** (follow edge), by deforming a fine tessellation and rebuilding a solid (works for any glyph topology). |
| `raster.py` | PNG/JPG → outline: Qt `QImage` → threshold → boundary trace → faces (holes via bullseye face maker). |
| `svgimport.py` | SVG → faces. `Outline` mode renders the SVG via QtSvg and reuses the raster tracer (dark line-art only); `Vector` mode imports every fill via Draft `importSVG`. |
| `common.py` | Shared properties + `finalize_shape()` (extrude → bend/stand). |
| `attach.py` | On-face placement + parametric emboss/engrave (`Part::Fuse`/`Part::Cut`). |
| `export_stl.py` | Merge to one watertight body: B-rep `fuse` first, **mesh-union fallback** (`Mesh.unite` + `removeNonManifolds`) → clean STL. |
| `text_object.py` / `image_object.py` | The two parametric `Part::FeaturePython` objects. |
| `viewprovider.py` | Icon, **double-click edit**, **right-click menu**. |
| `commands.py` | GUI commands, dialogs, shared actions. |
| `InitGui.py` / `Init.py` | Workbench registration + context-menu hook. |

**Reuse:** fonts via `Part.makeWireString`, SVG via Draft `importSVG`, raster via
Qt `QImage`, export via `Mesh`/`MeshPart` — no third-party Python packages.

---

## Testing

From the FreeCAD Python console:
```python
# text: flat, standing, cylinder-bent
exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_textimage.py").read())
# images + emboss + engrave (self-generates a test PNG and SVG)
exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_image_emboss.py").read())
```
Each prints `PASS/FAIL` per check and leaves objects in a document to inspect.
The pure-algorithm parts (raster tracer, bend math) are also unit-testable
outside FreeCAD by mocking `FreeCAD`/`Part`.

---

## Project layout

```
TextImage/
├── InitGui.py            # workbench registration (GUI) + context-menu hook
├── Init.py               # console init
├── package.xml           # addon metadata (note: <subdirectory>./</subdirectory>)
├── LICENSE               # LGPL-2.1-or-later
├── README.md
├── Resources/icons/      # workbench + AddText/AddImage/Bend/Attach/Move/ExportSTL
├── tests/                # test_textimage.py, test_image_emboss.py
└── textimage/            # the Python package (see architecture table)
```

---

## Limitations & notes

- **Bending** yields a high-resolution faceted solid (mesh-deform); lower `Refinement` for smoother curves.
- **Cylinder** ignores `Standing` (already upright). **Arch**/**Path** can combine with Standing.
- **Raster** mode targets logos/stencils. Busy photos → many tiny outlines; raise contrast via `RasterLevel` or lower `Resolution`. Raster geometry is heavy, so booleans/STL export on big raster images can be slow.
- **Emboss/Engrave** needs the tool to be a solid (`Thickness > 0`).
- **Export STL** merges into one manifold body; it deliberately skips the slow `removeSplitter` cleanup (no effect on the mesh).

---

## Development notes

FreeCAD-addon gotchas this project ran into, for anyone extending it:

1. **`package.xml` + classic `InitGui.py`** — a Mod-root `InitGui.py` addon that
   also ships `package.xml` with a `<content><workbench>` block **must** include
   `<subdirectory>./</subdirectory>`. Without it FreeCAD looks for the InitGui in
   `Mod/TextImage/<Name>/` and silently skips registration (imports work but the
   workbench never appears).
2. **`InitGui.py` is `exec`'d inside a function** — module-level variables there
   are invisible to the workbench methods. Compute paths inside the methods via
   the normally-imported `textimage` package (whose `__file__` is valid).

---

## License

GNU Lesser General Public License v2.1 or later (LGPL-2.1-or-later) — the same as
FreeCAD. See [LICENSE](LICENSE).
