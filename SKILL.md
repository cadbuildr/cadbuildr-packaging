---
name: cadbuildr-packaging
description: Folding cartons and corrugated boxes — FEFCO 0201/0203/0310/0409/0421/0427/0711 and ECMA A20.20 / A15.20 / A60.20 / tray / sleeve from internal L x W x D and a board (flute or boxboard grammage); each gives a layered dieline (CUT / CREASE / PERF / GLUE, SVG or DXF through flatpack, nested on standard sheets) and a folded 3D model with a fold slider 0..1; partition and die-cut inserts; checks for fold collisions, flap / glue-flap width and McKee box compression.
---

# cadbuildr-packaging

Use it for any box, carton, mailer, tray, sleeve or insert made from
corrugated board or folding boxboard. **Never model a box as six plates or
`translate` flaps into place**: pick the style item, give the **internal**
size, and the library draws the dieline with the FEFCO 101 allowances, folds
it and checks it.

```python
from cadbuildr.foundation import show
from cadbuildr.packaging import (
    RegularSlottedContainer, FullOverlapContainer, TelescopeBox, WrapAroundBlank,
    MailerBox, EcommerceMailer, CrashLockCase,
    ReverseTuckEndCarton, StraightTuckEndCarton, CrashLockCarton,
    CartonTray, CartonSleeve, SleeveAndTray, PartitionSet, DieCutInsert,
    BOARDS, layout, board_usage, mckee_bct,
)
```

## 1. Pick the style (internal L x W x D, mm)

| Need | Item | Code |
|---|---|---|
| Shipping case, flaps meet | `RegularSlottedContainer` | FEFCO 0201 |
| Double top / bottom | `FullOverlapContainer` | FEFCO 0203 |
| Lid over a base | `TelescopeBox(lid_depth=, clearance=)` | FEFCO 0310 |
| Wrap a flat product | `WrapAroundBlank` (`length` = wrap axis) | FEFCO 0409 |
| Mailer, open top corners | `MailerBox(tear_strip=)` | FEFCO 0421 |
| E-commerce / pizza mailer | `EcommerceMailer` | FEFCO 0427 |
| Auto-bottom case | `CrashLockCase` | FEFCO 0711 |
| Retail carton | `ReverseTuckEndCarton(tuck=, perforated=)` / `StraightTuckEndCarton` | ECMA A20.20 / A15.20 |
| Bottle / heavy carton | `CrashLockCarton` | ECMA A60.20 |
| Tray, sleeve, gift box | `CartonTray`, `CartonSleeve`, `SleeveAndTray(clearance=)` | ECMA B tray / sleeve |
| Cells in a box | `PartitionSet(rows=, cols=)` | slotted dividers |
| Product pockets | `DieCutInsert(outline="x,y ..." or "circle:30", rows=, cols=, corner=)` | die-cut pad |

Common inputs: `board` (`"C flute 32 ECT"`, `"B flute 32 ECT"`, `"E flute 32 ECT"`,
`"F flute 32 ECT"`, `"A flute 44 ECT"`, `"BC double wall 48 ECT"`,
`"EB double wall 48 ECT"`; cartons `"GC1 300 g/m2"`, `"GC1 350 g/m2"`,
`"SBS 300 g/m2"`, `"SBS 400 g/m2"`, `"GD2 400 g/m2"`), `caliper` (measured,
0 = table), `ect` (kN/m, 0 = table), `fold` (0 flat .. 1 closed),
`content_mass` (kg) and `stack` (boxes high) for the compression check.
L is the longer side at the opening (`W > L` raises `DimensionError`).

## 2. Dieline, export, nesting

```python
box = RegularSlottedContainer(length=400, width=300, depth=250)
dl = box.dieline                    # Dieline: panels, folds, slits, perfs, glue
dl.area, dl.size, dl.line_lengths() # mm2, blank bbox, {"cut", "crease", "perforation"} mm
open("rsc.svg", "w").write(box.dieline_svg())              # smallest standard sheet
open("rte.dxf", "w").write(ReverseTuckEndCarton().dieline_dxf("B2 500 x 707"))
sheets = layout([ReverseTuckEndCarton()] * 12, sheet="B1 707 x 1000")
board_usage(sheets)   # blanks, sheets, board / sheet area per box, utilization, cost
```

Layers: `CUT` (outline, holes, slits — flatpack), `CREASE` (folds + pre-glue
diagonals), `PERF` (cut / tie segments), `GLUE`, `ENGRAVE` (label), `SHEET`.
Blanks are die-cut: no kerf offset. Sheets: `"B1 707 x 1000"`, `"B2 500 x 707"`,
`"70 x 100 cm"`, `"Corrugated 1200 x 800"` ... `"Corrugated 2500 x 1600"` or `(w, h)`.

## 3. Folded model

Panels are `BoardPanel` parts (`box.panels[name]`), the root grounded, every
other one connected by a revolute `FoldEdge` -> `Crease` mate (anchor `fold`
on the child, `fold_<child>` on the parent; angle 0 = flat). `fold` runs the
fold **sequence** (walls, inner flaps, outer flaps, tucks, lid) step by step,
so `fold=0.5` shows a half-made box. Anchors: `face_in` / `face_out` on each
panel, `floor` (boxes) / `panel_in` (cartons) on the root; inserts expose
`floor` and `pocket_<i>`. `TelescopeBox.lid_panels`, `SleeveAndTray.sleeve_panels`.

## 4. Checks (`box.check()`, `show_dag(box)["checks"]`)

| Code | Severity | Meaning |
|---|---|---|
| `packaging.fold_collision` | error | panels overlap at a fold step (sequence swept at 35 / 70 / 100 %) |
| `packaging.flap_width` | warning (error < half) | flap under the board's `min_flap` |
| `packaging.glue_flap` | warning | manufacturer's joint under `min_glue_flap` |
| `packaging.bct` | info / warning | McKee BCT = 5.87 ECT sqrt(t Z) vs stack load x 3 |
| `packaging.insert_web` | warning | board between cut-outs under max(3 t, 3 mm) |

`mckee_bct(ect_kN_m, caliper_mm, perimeter_mm)` -> N; `required_bct(mass, stack, safety)`.

## 5. Your own style

```python
from cadbuildr.packaging import Dieline, BOARDS, styles
dl = Dieline("tray", BOARDS["E flute 32 ECT"], "custom", (200, 150, 40))
dl.rect("base", 0, 0, 201.6, 151.6)
dl.rect("wall", 0, -41, 201.6, 0)
dl.fold("base", "wall", (0, 0), (201.6, 0), angle=90, step=0, **styles.WALL)
dl.collisions(), dl.flat_part()
```

Hinge layers: `WALL` (midplane), `FLAP_IN` / `FLAP_OUT` / `FLAP_OUT2` (flap
layers), `GLUE_IN` (one caliper inside), `FOLD_OVER` (180°). Subclass
`FoldedPackage` and call `self._setup(dl, fold)` for a 3D item.

## Gotchas

* All dimensions are **internal**; crease spacing = L + t, W + t, D + 2t (flap cases).
* Mailers need `D <= 0.75 min(L, W)` (the rolled walls must swing inside).
* A straight tuck end needs `tuck < D/2` (both tucks sit inside the front).
* The crash-lock bottom's 45° pre-glue is drawn, not simulated in 3D.
* Panels are rigid: crease corners show a caliper-sized gap / overlap.
