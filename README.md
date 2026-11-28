# cadbuildr-packaging

## Summary

Folding cartons and corrugated boxes as a CADbuildr library
(`pip install cadbuildr-packaging`, `import cadbuildr.packaging`). Give a style
code and the **internal** `L x W x D`; you get the **dieline** (cut, crease,
perforation and glue layers, exported through flatpack's SVG / DXF writers and
nested on standard sheets) and the **folded 3D model** (one board-thick panel
per dieline panel, revolute fold joints, a `fold` slider that runs the real
fold sequence from flat blank to closed box), plus checks a packaging engineer
would run: fold collisions, flap and glue-flap widths, McKee box compression.

| Item | Code | Notes |
|---|---|---|
| `RegularSlottedContainer` | FEFCO 0201 | RSC, flaps (W + t) / 2 |
| `FullOverlapContainer` | FEFCO 0203 | outer flaps full width, two layers |
| `TelescopeBox` | FEFCO 0310 | base + lid trays, lid inside = base outside + clearance |
| `WrapAroundBlank` | FEFCO 0409 | closing flap glued inside the bottom |
| `MailerBox` | FEFCO 0421 | rolled double sides, lock tabs, ears, tuck lid |
| `EcommerceMailer` | FEFCO 0427 | as 0421 + rolled front, lid dust flaps |
| `CrashLockCase` | FEFCO 0711 | crash-lock (auto) bottom, RSC top |
| `ReverseTuckEndCarton` | ECMA A20.20 | tucks on opposite panels, friction locks |
| `StraightTuckEndCarton` | ECMA A15.20 | both tucks on the back |
| `CrashLockCarton` | ECMA A60.20 | auto bottom, tuck top |
| `CartonTray`, `CartonSleeve`, `SleeveAndTray` | ECMA B tray / sleeve | sleeve slides over the tray |
| `PartitionSet`, `DieCutInsert` | — | slotted dividers, pads with product cut-outs |

```python
from cadbuildr.foundation import show
from cadbuildr.packaging import EcommerceMailer, ReverseTuckEndCarton, layout, board_usage

box = EcommerceMailer(length=250, width=180, depth=80, fold=0.5)   # half folded
show(box)
assert [i for i in box.check() if i["severity"] == "error"] == []
open("rte.svg", "w").write(ReverseTuckEndCarton().dieline_svg("B2 500 x 707"))
board_usage(layout([ReverseTuckEndCarton()] * 12, sheet="B1 707 x 1000"))
```

Sources: FEFCO / ESBO International Fibreboard Case Code; FEFCO
Recommendation No. 101 (crease allowances: internal = crease spacing − t for
length / breadth, − 2t for the height of a flap case); ECMA Code of Folding
Carton Styles; flute calipers (Wikipedia flute table, THIMM ranges); GC1
datasheets (bulk ≈ 1.6 cm³/g); McKee, Gander & Wachuta (1963) for BCT.
Estimated values (slot width, tuck / dust / ear proportions, SBS and GD2
bulk, corrugated grammages, prices) are listed in each module docstring.

Simplifications (and what would fix them):

- Panels are rigid slabs hinged about a line; real board bends round a
  radius. Hinges sit at mid-caliper (90°) or the inner face (180°) and second
  layer flaps are offset by whole calipers, so the closed box has the FEFCO
  101 internal size, but a fold's corner shows a small square gap / overlap.
  A bend-radius sweep op in the kernel would model the crease itself.
- The crash-lock bottom's pre-glued 45° diagonal is drawn (CREASE / GLUE) but
  the 3D bottom closes as plain 90° flaps; simulating the erecting motion needs
  a closed-loop linkage solver for coupled folds.
- The collision check samples panels at three depths and ignores one caliper
  round every crease; overlaps thinner than a quarter caliper are not seen.
- Telescope lid and sleeve are placed (lifted / slid) rather than mated, and
  the check does not test lid against base.
- Nesting is flatpack's shelf packing of bounding boxes (90° turns only), so
  irregular blanks (tuck cartons) nest at 35-45 % where a true-shape nester
  with 180° interlocking reaches 70-80 %; a polygon nester in flatpack fixes it.
- Allowance tables per flute / plant (FEFCO 101 gives the rule, not every
  plant's table) and ECMA's exact proportions are not encoded; the
  proportions used are listed as Estimated.

## Tags

library, packaging, dieline, corrugated, folding-carton, FEFCO, ECMA, box, mailer, carton, nesting

## Status

New (0.1.0, Nov 2026). 17 items, 56 tests (about 17 s).

## Guidelines

- `threepointo/guidelines/` (read-only) for the library conventions.
- Every dimension input is internal (`L x W x D`); the builders add the
  allowances. Cite a source for every dimension or mark it Estimated.
- Reuse flatpack for flat parts, nesting and the SVG / DXF writers; do not
  add another writer.
- Checks go in `__checks__` (foundation collects them for `check()` and
  `show_dag(...)["checks"]`).

## Dependencies

### Upstream

- `cadbuildr-foundation` (parts, assemblies, interfaces, library registry, checks)
- `cadbuildr-flatpack` (FlatPart, nesting, SVG / DXF writers, 2D geometry)
- `numpy`

### Downstream

- None yet (the Packaging tab of the viewer reads the manifest).
