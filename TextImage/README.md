# TextImage — a FreeCAD workbench for 3D text & images

Easily add **3D text** and **images** (SVG / PNG / JPG) to your FreeCAD designs:
stand text upright, **bend** it around a cylinder or **arch** it along a path,
threshold raster images into clean outlines, and **emboss** or **engrave** any of
it directly onto a face of an existing part.

- **FreeCAD:** 1.1+ (developed and verified on 1.1.1)
- **Language:** 100% Python — no compilation
- **Dependencies:** none beyond what ships with FreeCAD (uses `Part`, `Draft`,
  and the bundled Qt). `numpy` is used only if present, purely to speed up raster
  processing.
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
- [Limitations & roadmap](#limitations--roadmap)
- [Development notes](#development-notes)
- [License](#license)

---

## Features

| Capability | What you get |
|---|---|
| **Add text** | A dialog (text, size, thickness, font, stand-upright) that creates a fully parametric 3D text object. Re-edit any property later. |
| **Stand it up** | `Thickness` gives the letters a 3D body; `Style = Standing` rotates them upright so they stand on the working plane. |
| **Bend — cylinder** | Wrap text/image around a vertical cylinder of a chosen radius (mugs, rings, tubes). |
| **Bend — path** | Arch text/image along any selected edge or sketch (line, arc, spline) — "text on a path". |
| **Add image — SVG** | Imported as clean vector outlines and extruded. Best quality for logos. |
| **Add image — raster (PNG/JPG/BMP)** | Brightness is thresholded at an adjustable **RasterLevel**, the outline is traced (holes and all) and extruded. |
| **Emboss / Engrave** | Raise (fuse) or cut (boolean-subtract) the text/image directly onto a selected face of another solid. Stays parametric. |

Everything is a parametric object — change the string, font, raster level, bend
radius, etc. in the **Data** panel and the geometry rebuilds.

---

## Installation

This is a classic Mod-folder workbench, so installation is a copy + restart.

1. Copy this whole folder into your FreeCAD user `Mod` directory, **named
   exactly `TextImage`**:
   - **Windows:** `%APPDATA%\FreeCAD\<version>\Mod\TextImage`
     (FreeCAD 1.1 uses a versioned config dir, e.g. `…\FreeCAD\v1-1\Mod\TextImage`)
   - **Linux:** `~/.local/share/FreeCAD/Mod/TextImage`
   - **macOS:** `~/Library/Application Support/FreeCAD/Mod/TextImage`
2. **Restart FreeCAD.**
3. Pick **TextImage** from the workbench dropdown.

> The `package.xml` includes `<subdirectory>./</subdirectory>`, which tells
> FreeCAD the `InitGui.py` lives in the addon root — required for the workbench
> to register. (See [Development notes](#development-notes).)

To verify, open `View → Panels → Python console` and run the smoke test:

```python
exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_textimage.py").read())
```

You should see `--- ALL PASS ---`.

---

## Usage

Switch to the **TextImage** workbench — four toolbar buttons:

### 1. Add Text
Type your text, set size / thickness / font, optionally tick **Stand upright**.
Tune the rest in the **Data** panel (`String`, `FontFile`, `Size`, `Tracking`,
`Style`, `Thickness`…). Any TTF/OTF/TTC font works.

### 2. Add Image
Pick an `.svg`, `.png`, `.jpg`, `.jpeg` or `.bmp`.
- **SVG** → clean vector extrusion.
- **Raster** → tune in the Data panel:
  - **RasterLevel** (0–255) — brightness cutoff; pixels darker than this become solid.
  - **Invert** — swap which side is solid.
  - **Resolution** — detail (max pixels along the longest side).
  - **Width** — overall width in mm (height follows the aspect ratio).

### 3. Bend
Select a Text/Image object, click **Bend**:
- **Cylinder** — wraps around a vertical cylinder of `BendRadius`.
- **Path** — also select an **edge** first; the shape arches along it.
- **Reverse** — flips the bend direction.

### 4. Emboss / Engrave on Face
Select **one** Text/Image object **and** a **face** of another solid (Ctrl-click
the face), click the button, choose **Emboss** (raise) or **Engrave** (cut). This
creates a parametric `Part::Fuse` / `Part::Cut`, so editing the text or raster
level updates the embossed/engraved result automatically.

### Scripting

```python
from textimage.text_object import make_text
from textimage.image_object import make_image

t = make_text(string="Hello", size=12)
t.Thickness = 3
t.Bend = "Cylinder"; t.BendRadius = 20
App.ActiveDocument.recompute()

img = make_image(path=r"/path/logo.png", width=40)
img.RasterLevel = 110
App.ActiveDocument.recompute()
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
| `RasterLevel` | Image | Brightness threshold 0–255 (raster only) |
| `Invert` | Image | Swap solid/background (raster only) |
| `Resolution` | Image | Raster detail in pixels |
| `Width` | Image | Overall width in mm |
| `Thickness` | both | 3D extrusion depth |
| `Style` | both | `Flat` or `Standing` |
| `Bend` | both | `None` / `Cylinder` / `Path` |
| `BendRadius` | both | Cylinder radius |
| `Path` | both | Edge/wire to arch along (`Bend = Path`) |
| `BendReverse` | both | Flip the bend |
| `Refinement` | both | Bend smoothness (smaller = smoother, slower) |

---

## How it works (architecture)

The code is split into small, single-responsibility modules under `textimage/`:

| Module | Responsibility |
|---|---|
| `geometry.py` | Font → 2D faces (`Part.makeWireString` + a robust face-maker mirroring Draft ShapeString), extrusion, and the tessellate ↔ solid round-trip used for bending. |
| `bend.py` | The bend engine. Cylinder wrap and arch-on-path, implemented by **deforming a fine tessellation** of the flat extruded shape and rebuilding a solid. Mesh deformation is used because it works for *any* glyph topology (holes, curved edges) where a closed-form B-rep remap would fail. |
| `raster.py` | PNG/JPG → outline. Reads pixels with Qt's `QImage` (no extra deps), thresholds at `RasterLevel`, traces the solid/background boundary into closed polygons (boundary-edge extraction + loop chaining + collinear simplification), and builds faces — holes handled automatically by the bullseye face maker. |
| `svgimport.py` | SVG → faces, by importing into a temporary hidden document via Draft's `importSVG`, harvesting the wires/faces, and discarding the temp doc. |
| `common.py` | Shared parametric plumbing: defines the `Thickness` / `Style` / `Bend` / `Refinement` properties and `finalize_shape()`, which turns 2D faces into the final extruded, bent or stood-up `Shape`. |
| `attach.py` | Emboss/engrave: orients the tool onto the picked face and creates a **parametric** `Part::Fuse` / `Part::Cut` (not a one-off boolean), so the result stays editable. |
| `text_object.py` / `image_object.py` | The two parametric objects (`Part::FeaturePython`) — `TextBody` and `ImageShape` — with their properties and `execute()`. |
| `viewprovider.py` | Shared view provider (tree/3D icon). |
| `commands.py` | The four GUI commands and their dialogs. |
| `InitGui.py` / `Init.py` | Workbench registration (GUI) and console init. |

**Key reuse:** font handling rides on `Part.makeWireString` (the same engine as
Draft ShapeString), SVG on Draft's `importSVG`, and raster reading on Qt's
`QImage` — so there are no third-party Python dependencies.

---

## Testing

Two self-contained test scripts (run from the FreeCAD Python console):

```python
# text: flat, standing, cylinder-bent
exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_textimage.py").read())

# images + emboss + engrave (generates its own test PNG and SVG)
exec(open(r"<your-FreeCAD-Mod-folder>/TextImage/tests/test_image_emboss.py").read())
```

Each prints a `PASS/FAIL` per check and leaves its objects in a document so you
can inspect them. All checks pass on FreeCAD 1.1.1.

The pure-algorithm parts (raster boundary tracer, bend math) are also designed to
be testable outside FreeCAD by mocking `FreeCAD`/`Part`.

---

## Project layout

```
TextImage/
├── InitGui.py            # workbench registration (GUI)
├── Init.py               # console init (importable package note)
├── package.xml           # addon metadata (note: <subdirectory>./</subdirectory>)
├── LICENSE               # LGPL-2.1-or-later
├── README.md
├── Resources/
│   └── icons/            # 5 SVG icons (workbench + 4 commands)
├── tests/
│   ├── test_textimage.py
│   └── test_image_emboss.py
└── textimage/            # the Python package
    ├── geometry.py  bend.py  common.py
    ├── raster.py    svgimport.py  attach.py
    ├── text_object.py  image_object.py
    ├── viewprovider.py  commands.py
    └── __init__.py
```

---

## Limitations & roadmap

- **Bending** produces a high-resolution faceted solid (mesh-deform). Great for
  curved surfaces; lower `Refinement` for smoother results.
- **Cylinder** bend ignores `Standing` (already upright). **Path** + Standing gives
  a vertical arch.
- **Raster** mode targets logos / stencils / silhouettes. Busy photos generate
  many tiny outlines — raise contrast via `RasterLevel` or lower `Resolution`.
- **Emboss/Engrave** needs the tool to be a solid (`Thickness > 0`).

Possible future work: in-plane rotation control when embossing, multi-edge path
wrapping, JPG quality tuning, and a **photo-relief / lithophane** raster mode
(brightness → height map).

---

## Development notes

A couple of FreeCAD-addon gotchas that shaped this project, recorded for anyone
extending it:

1. **`package.xml` + classic `InitGui.py`** — when a Mod-root `InitGui.py`
   addon also ships a `package.xml` with a `<content><workbench>` block, that
   block **must** include `<subdirectory>./</subdirectory>`. Without it, FreeCAD
   derives the InitGui location from the workbench `<name>` and looks in
   `Mod/TextImage/TextImage/InitGui.py` — the wrong place — and silently skips
   registration (no error). Symptom: `import textimage` works but the workbench
   never appears in the dropdown.

2. **`InitGui.py` is `exec`'d inside a function** — so module-level variables in
   `InitGui.py` are *not* visible to the workbench methods (they resolve names
   through module globals, not the exec's locals). All paths the methods need are
   therefore computed locally, via the normally-imported `textimage` package
   (whose `__file__` is always valid).

---

## License

Licensed under the **GNU Lesser General Public License v2.1 or later**
(LGPL-2.1-or-later) — the same license as FreeCAD. See [LICENSE](LICENSE).
