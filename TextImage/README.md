# TextImage workbench

Easily add **3D text** and **images** (SVG / PNG / JPG) to your FreeCAD designs —
stand text upright, **bend** it around a cylinder or along a path, threshold
raster images into clean outlines, and **emboss / engrave** any of it onto a
face of an existing part.

Built for **FreeCAD 1.1**. Pure Python — no compilation, no extra Python
packages (uses FreeCAD's Part, Draft and the bundled Qt only).

---

## Install

Already installed at:

```
%APPDATA%\FreeCAD\v1-1\Mod\TextImage
```

Just **restart FreeCAD**. A **TextImage** entry appears in the workbench
dropdown (top toolbar). Done.

To verify, open the Python console (`View → Panels → Python console`) and run:

```python
exec(open(r"C:/Users/jeshwanth.ng/AppData/Roaming/FreeCAD/v1-1/Mod/TextImage/tests/test_textimage.py").read())
```

You should see `--- ALL PASS ---`.

---

## The tools

Switch to the **TextImage** workbench. Four toolbar buttons:

### 1. Add Text
Type your text, pick a size, thickness and font, optionally tick **Stand
upright**. Creates a parametric 3D text object. Everything stays editable later
in the **Data** panel (String, FontFile, Size, Tracking, Thickness, Style…).

### 2. Add Image
Pick an `.svg`, `.png`, `.jpg`, `.jpeg` or `.bmp` file.
- **SVG** → imported as clean vector outlines and extruded (best quality for
  logos).
- **PNG / JPG / BMP** → the brightness is thresholded at **RasterLevel** and the
  outline is traced and extruded.

Tune it in the **Data** panel:
- **RasterLevel** (0–255) — the cutoff. Pixels *darker* than this become solid.
- **Invert** — flip which side is solid.
- **Resolution** — detail (max pixels along the longest side).
- **Width** — overall width in mm (height keeps the aspect ratio).

### 3. Bend
Select a Text/Image object, click **Bend**:
- **Cylinder** — wraps it around a vertical cylinder of the radius you set
  (mugs, rings, tubes).
- **Path** — also select an **edge** (line, arc, spline) first; the text arches
  along it (banners, text-on-path).
- **Reverse** — flips the bend direction.

You can also just set **Bend / BendRadius / Path** directly in the Data panel.

### 4. Emboss / Engrave on Face
Select **one** Text/Image object **and** a **face** of another solid, click the
button, choose **Emboss** (raise) or **Engrave** (cut). This creates a
parametric boolean (`Part::Fuse` / `Part::Cut`), so editing the text or raster
level updates the embossed/engraved result automatically.

---

## Key properties (Data panel)

| Property      | Applies to | Meaning                                            |
|---------------|------------|----------------------------------------------------|
| String        | Text       | The text to render                                 |
| FontFile      | Text       | TTF / OTF / TTC font file                           |
| Size          | Text       | Cap height                                          |
| Thickness     | both       | 3D extrusion depth                                  |
| Style         | both       | `Flat` or `Standing` (upright)                      |
| Bend          | both       | `None` / `Cylinder` / `Path`                        |
| BendRadius    | both       | Cylinder radius                                     |
| Path          | both       | Edge/wire to arch along (Bend = Path)              |
| BendReverse   | both       | Flip the bend                                       |
| Refinement    | both       | Bend smoothness (smaller = smoother, slower)       |
| ImageFile     | Image      | SVG / PNG / JPG / BMP                               |
| RasterLevel   | Image      | Brightness threshold 0–255 (raster only)           |
| Invert        | Image      | Swap solid/background (raster only)                 |
| Resolution    | Image      | Raster detail in pixels                             |
| Width         | Image      | Overall width in mm                                 |

---

## Scripting

```python
from textimage.text_object import make_text
from textimage.image_object import make_image

t = make_text(string="Hello", size=12)
t.Thickness = 3
t.Bend = "Cylinder"; t.BendRadius = 20
App.ActiveDocument.recompute()

img = make_image(path=r"C:/path/logo.png", width=40)
img.RasterLevel = 110
App.ActiveDocument.recompute()
```

---

## Notes & limits

- **Bending** is done by deforming a fine tessellation, so a bent shape is a
  high-resolution faceted solid (great for curved surfaces; increase
  *Refinement* — i.e. use a smaller value — for smoother results).
- **Cylinder** bend ignores *Standing* (it is already upright). *Path* + Standing
  gives a vertical arch.
- **Raster** mode is meant for logos / stencils / silhouettes. Very busy photos
  produce many tiny outlines — raise *RasterLevel* contrast or lower
  *Resolution*. (Photo-relief / lithophane is a separate mode, not built here.)
- **Emboss/Engrave** needs the text/image to be a solid (Thickness > 0).
- For engraving, the cut depth follows the text *Thickness*; the tool is seated
  to break the surface cleanly.

---

*v0.1.0 — generated for FreeCAD 1.1.*
