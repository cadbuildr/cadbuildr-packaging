"""Packaging checks (the ``__checks__`` of every folded box and insert).

* ``packaging.fold_collision`` (error) — two panels overlap when the blank is
  folded in its sequence (each step closed in turn, swept at 35 / 70 / 100 %).
* ``packaging.flap_width`` (warning; error below half) — a flap narrower than
  the board's ``min_flap``.
* ``packaging.glue_flap`` (warning) — a manufacturer's joint / glue flap
  narrower than the board's ``min_glue_flap``.
* ``packaging.bct`` (info, or warning below the stacking requirement) — box
  compression strength by the McKee formula.

McKee formula (R.C. McKee, J.W. Gander, J.R. Wachuta, "Compression strength
formula for corrugated boxes", *Paperboard Packaging* 48(8):149-159, 1963)::

    BCT = k * ECT * sqrt(h * Z)        k = 5.87

with ECT the edge crush (N/m), ``h`` the caliper (m) and ``Z`` the box
perimeter (m): any consistent units give BCT in force units (the original
form is lbf, lbf/in, in). The required BCT for stacking is
``m g (n - 1) x safety``: the load on the bottom box of an ``n``-high stack
times a safety factor (Estimated default 3, a common allowance for humidity,
time and pallet overhang).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from cadbuildr.foundation.checks import issue

from .dieline import Dieline

MCKEE_K = 5.87
G = 9.80665


def mckee_bct(
    ect: float, caliper: float, perimeter: float, k: float = MCKEE_K
) -> float:
    """Box compression strength (N) from ECT (kN/m), caliper (mm) and
    perimeter (mm): ``k * ECT * sqrt(h * Z)``."""
    if ect <= 0 or caliper <= 0 or perimeter <= 0:
        raise ValueError(
            f"mckee_bct needs positive ECT, caliper and perimeter (got {ect}, {caliper}, {perimeter})"
        )
    return k * (ect * 1000.0) * math.sqrt((caliper / 1000.0) * (perimeter / 1000.0))


def required_bct(
    content_mass: float, stack: int, safety: float = 3.0, box_mass: float = 0.0
) -> float:
    """Compression (N) the bottom box of an ``stack``-high stack must carry."""
    if stack < 1:
        raise ValueError(f"stack must be >= 1 box, got {stack}")
    return (content_mass + box_mass) * G * (stack - 1) * safety


def box_perimeter(dl: Dieline) -> float:
    """Outside perimeter (mm) of the box section: ``2 (L + W) + 4 t``."""
    L, W = dl.internal[0], dl.internal[1]
    return 2.0 * (L + W) + 4.0 * dl.t


def flap_depth(dl: Dieline, name: str) -> float:
    """Distance from a panel's parent crease to its farthest corner (mm)."""
    f = dl.parent_fold(name)
    if f is None:
        return float("inf")
    (x0, y0), (x1, y1) = f.p0, f.p1
    L = math.hypot(x1 - x0, y1 - y0)
    return max(
        abs((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / L
        for x, y in dl.panels[name].ring
    )


_FLAP_ROLES = ("flap", "dust", "tuck", "lock", "crash", "ear")


def package_checks(
    dl: Dieline,
    content_mass: float = 0.0,
    stack: int = 1,
    safety: float = 3.0,
    sweep=(0.35, 0.7, 1.0),
) -> List[Dict[str, Any]]:
    """Every packaging issue of one dieline."""
    out: List[Dict[str, Any]] = []
    b = dl.board
    for c in dl.sequence_collisions(sweep):
        f = dl.parent_fold(c["a"]) or dl.parent_fold(c["b"])
        out.append(
            issue(
                "error",
                "packaging.fold_collision",
                f"{dl.name}: {c['a']} and {c['b']} overlap at fold step {c['step']} "
                f"({int(round(c['fraction'] * 100))} % of the step)",
                components=[c["a"], c["b"]],
                delta={
                    "step": c["step"],
                    "fraction": c["fraction"],
                    "points": c["points"],
                },
                fix="shorten the flap, change the fold order, or move it to another layer",
            )
        )
    for name, p in dl.panels.items():
        if p.role == "glue":
            w = flap_depth(dl, name)
            if w < b.min_glue_flap - 1e-6:
                out.append(
                    issue(
                        "warning",
                        "packaging.glue_flap",
                        f"{dl.name}: glue flap {name} is {w:.1f} mm, under {b.min_glue_flap:g} mm for {b.name}",
                        components=[name],
                        delta={"width": round(w, 2), "min": b.min_glue_flap},
                        fix=f"glue flap >= {b.min_glue_flap:g} mm",
                    )
                )
        elif p.role in _FLAP_ROLES:
            w = flap_depth(dl, name)
            if w < b.min_flap - 1e-6:
                out.append(
                    issue(
                        "error" if w < 0.5 * b.min_flap else "warning",
                        "packaging.flap_width",
                        f"{dl.name}: {name} is {w:.1f} mm deep, under {b.min_flap:g} mm for {b.name}",
                        components=[name],
                        delta={"depth": round(w, 2), "min": b.min_flap},
                        fix="make the box larger or use a thinner board",
                    )
                )
    if (
        b.kind == "corrugated"
        and b.ect > 0
        and len(dl.internal) == 3
        and dl.style.startswith("FEFCO")
        and "lid" not in dl.style
    ):
        bct = mckee_bct(b.ect, b.t, box_perimeter(dl))
        need = (
            required_bct(content_mass, stack, safety, dl.weight_g() / 1000.0)
            if stack > 1
            else 0.0
        )
        ok = bct >= need
        out.append(
            issue(
                "info" if ok else "warning",
                "packaging.bct",
                f"{dl.name}: McKee BCT {bct:.0f} N ({bct / G:.0f} kgf) with ECT {b.ect:g} kN/m"
                + (
                    f"; a {stack}-high stack needs {need:.0f} N (safety {safety:g})"
                    if stack > 1
                    else ""
                ),
                delta={"bct_N": round(bct, 1), "required_N": round(need, 1)},
                fix=None if ok else "a higher ECT grade, double wall, or a lower stack",
            )
        )
    return out
