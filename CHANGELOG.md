# Changelog

All notable changes to `cadbuildr-packaging` are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-11-28

### Added

- Board model: corrugated flutes A/B/C/E/F and double walls (BC, EB) with
  caliper, grammage and ECT grade; folding boxboard (GC1/GC2/SBS/GD2) caliper
  by grammage; FEFCO Recommendation 101 crease allowances.
- Dieline engine: panels, folds with a fold sequence, cut / crease /
  perforation / glue lines; derived cut contour (slots, notches, friction-lock
  nicks), blank area, rule lengths, fold kinematics and collision samples.
- FEFCO styles: 0201, 0203, 0310 (telescope lid and base), 0409, 0421, 0427,
  0711 (crash-lock bottom).
- ECMA styles: A20.20 reverse tuck end, A15.20 straight tuck end, A60.20
  crash-lock bottom with tuck top, B-series tray, sleeve, sleeve-and-tray.
- Folded 3D models: one board-thick solid per panel, revolute fold joints
  (`Crease` / `FoldEdge` interfaces), `fold` input 0..1 running the sequence.
- Inserts: slotted cross-dividers (`PartitionSet`), die-cut pads with product
  cut-outs (`DieCutInsert`).
- Checks: fold-sequence collisions, minimum flap and glue-flap widths, McKee
  box compression estimate against a stacking requirement, insert webs.
- Layered SVG / DXF export through flatpack (CUT, CREASE, PERF, GLUE,
  ENGRAVE, SHEET), nesting on standard sheet sizes, board area and cost per box.
- Demos: a 0427 mailer that folds with the slider, an RTE carton with its
  printable dieline.
