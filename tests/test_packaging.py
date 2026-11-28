import math

import numpy as np
import pytest

from cadbuildr.foundation.compute_functions import component_frames
from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.foundation.math_utils import tf_relative_to_frame

import cadbuildr.packaging as P
from cadbuildr.packaging import styles
from cadbuildr.packaging.board import BOARDS, LBF_PER_IN
from cadbuildr.packaging.checks import package_checks

C = BOARDS["C flute 32 ECT"]
E = BOARDS["E flute 32 ECT"]
GC1 = BOARDS["GC1 350 g/m2"]

ITEMS = [n for s in P.TOOLBAR["sections"] for n in s["items"]]


def world(asm, part, anchor="face_in"):
    t, _ = tf_relative_to_frame(part.anchor(anchor).frame, component_frames(asm))
    return np.array(t)


def codes(issues, severity=None):
    return [i["code"] for i in issues if severity is None or i["severity"] == severity]


# --------------------------------------------------------------------------- #
# Manifest and every item
# --------------------------------------------------------------------------- #


def test_manifest_lists_every_item():
    m = get_manifest("cadbuildr.packaging")
    assert "errors" not in m
    ids = {i["id"] for i in m["items"]}
    assert ids == {f"packaging:{n}" for n in ITEMS}
    assert m["toolbar"]["tab"] == "Packaging"
    listed = {i for s in m["toolbar"]["sections"] for i in s["items"]}
    assert listed == ids
    board = {
        i["name"]: i["widget"]
        for i in next(x for x in m["items"] if x["cls"] == "RegularSlottedContainer")[
            "inputs"
        ]
    }["board"]
    assert board["kind"] == "enum" and "BC double wall 48 ECT" in board["options"]


@pytest.mark.parametrize("name", ITEMS)
def test_items_build_clean_flat_and_closed(name):
    cls = getattr(P, name)
    obj = cls()
    assert not [i for i in obj.check() if i["severity"] == "error"], name
    if "fold" in cls.__init__.__code__.co_varnames:
        flat = cls(fold=0.0)
        assert not codes(flat.check(), "error")


@pytest.mark.parametrize("name", ITEMS)
def test_every_configuration_builds(name):
    m = get_manifest("cadbuildr.packaging")
    item = next(x for x in m["items"] if x["cls"] == name)
    for cfg in item["configurations"]:
        values = cfg["values"]
        res = evaluate({"item": f"packaging:{name}", "inputs": values})
        assert res["ok"], (name, cfg, res)
        assert not codes(getattr(P, name)(**values).check(), "error"), (name, cfg)


# --------------------------------------------------------------------------- #
# Board model
# --------------------------------------------------------------------------- #


def test_flute_and_boxboard_calipers():
    assert [P.FLUTES[f].caliper for f in "ABCEF"] == [4.8, 3.2, 4.0, 1.6, 0.8]
    assert P.flute_caliper("BC") == pytest.approx(7.2)
    assert BOARDS["BC double wall 48 ECT"].t == pytest.approx(7.2)
    # GC1 300 g/m2 -> 0.48 mm (datasheets: 475-500 um)
    assert P.boxboard_caliper(300, "GC1") == pytest.approx(0.48)
    assert 0.475 <= P.boxboard_caliper(300, "GC1") <= 0.5
    assert BOARDS["C flute 32 ECT"].ect == pytest.approx(32 * LBF_PER_IN, rel=1e-3)
    assert C.crease_allowance("L") == C.t and C.crease_allowance("D") == 2 * C.t
    with pytest.raises(P.UnknownBoard):
        P.flute_caliper("Z")
    with pytest.raises(P.UnknownBoard):
        P.resolve_board("cardboard")
    assert P.resolve_board("C flute 32 ECT", caliper=4.3).t == 4.3


# --------------------------------------------------------------------------- #
# RSC dieline: FEFCO Rec. 101 allowances, blank size, area, folded size
# --------------------------------------------------------------------------- #


def test_rsc_dieline_dimensions_follow_fefco_101():
    L, W, D, t = 300.0, 200.0, 150.0, C.t
    dl = styles.fefco_0201(L, W, D, C)
    side, end = dl.panels["side_1"].ring, dl.panels["end_1"].ring
    width = lambda r: max(p[0] for p in r) - min(p[0] for p in r)
    height = lambda r: max(p[1] for p in r) - min(p[1] for p in r)
    # crease-to-crease minus the Rec. 101 allowance gives the internal size
    assert width(side) - t == pytest.approx(L)
    assert width(end) - t == pytest.approx(W)
    assert height(side) - 2 * t == pytest.approx(D)
    glue = 30.0
    flap = (W + t) / 2
    assert dl.size == pytest.approx(
        (glue + 2 * (L + t) + 2 * (W + t), D + 2 * t + 2 * flap)
    )
    slot = styles.slot_width(C)
    body = 2 * (L + t + W + t) * (D + 2 * t)
    flaps = 2 * flap * (2 * (L + t) + 2 * (W + t) - 4 * slot)
    c = 0.3 * glue
    glue_area = glue * (D + 2 * t) - glue * c
    assert dl.area == pytest.approx(body + flaps + glue_area, rel=1e-9)
    # closed: outside L + 2t by W + 2t, depth D plus two flap layers each end
    ex = dl.extent()
    assert ex[0] == pytest.approx(L + 2 * t)
    assert ex[2] == pytest.approx(W + 2 * t)
    assert ex[1] == pytest.approx(D + 4 * t)
    # flat: one board thick
    assert dl.extent(dl.fold_angles(0.0))[2] == pytest.approx(t)


def test_cut_contour_and_rule_lengths():
    L, W, D, t = 300.0, 200.0, 150.0, C.t
    dl = styles.fefco_0201(L, W, D, C)
    outline, holes, slits = dl.cut_loops()
    assert holes == [] and slits == []
    x0, y0, x1, y1 = P.dieline.g2.bbox([outline])
    assert (x1 - x0, y1 - y0) == pytest.approx(dl.size)
    lengths = dl.line_lengths()
    slot = styles.slot_width(C)
    flap_creases = 2 * (2 * (L + t) + 2 * (W + t) - 4 * slot)
    assert lengths["crease"] == pytest.approx(4 * (D + 2 * t) + flap_creases)


def test_kinematics_match_foundation_solve():
    for box in (P.EcommerceMailer(fold=0.55), P.RegularSlottedContainer(fold=0.3)):
        dl = box.dieline
        T = dl.transforms(dl.fold_angles(box.fold))
        for name, part in box.panels.items():
            cx, cy = dl.panels[name].centroid
            mine = (T[name] @ np.array([cx, cy, dl.t, 1.0]))[:3]
            assert np.allclose(world(box, part), mine, atol=1e-6), name


def test_fold_slider_runs_the_sequence():
    dl = styles.mailer(250, 180, 80, E)
    a0, a_half, a1 = dl.fold_angles(0.0), dl.fold_angles(0.5), dl.fold_angles(1.0)
    assert set(a0.values()) == {0.0}
    assert all(a1[f.child] == f.angle for f in dl.folds)
    # walls first, lid last
    assert a_half["front"] == 90.0 and a_half["lid"] == 0.0


# --------------------------------------------------------------------------- #
# Styles
# --------------------------------------------------------------------------- #


def test_full_overlap_flaps_are_full_width():
    dl = styles.fefco_0203(400, 180, 150, C)
    assert P.checks.flap_depth(dl, "top_side_1") == pytest.approx(180 + C.t)
    assert P.checks.flap_depth(dl, "top_end_1") == pytest.approx((180 + C.t) / 2)
    assert dl.collisions() == []


def test_mailer_layers_and_locks():
    t = E.t
    dl = styles.mailer(250, 180, 80, E)
    assert len(dl.panels["base"].holes) == 4  # four lock-tab slots
    ex = dl.extent()
    assert ex[2] == pytest.approx(80 + 2 * t, abs=1e-6)  # base + lid single layers
    assert dl.sequence_collisions() == []
    single = styles.mailer(250, 180, 80, E, reinforced=False)
    assert "front_inner" not in single.panels and "dust_left" not in single.panels
    assert single.sequence_collisions() == []
    with pytest.raises(P.DimensionError):
        styles.mailer(250, 180, 12, E)


def test_tuck_end_has_dust_flaps_and_friction_locks():
    t = GC1.t
    dl = styles.tuck_end_carton(80, 40, 120, GC1)
    tucks = [n for n, p in dl.panels.items() if p.role == "tuck"]
    dust = [n for n, p in dl.panels.items() if p.role == "dust"]
    assert len(tucks) == 2 and len(dust) == 4
    _, _, slits = dl.cut_loops()
    lock = max(1.5, t)
    assert len(slits) == 4
    assert all(math.dist(*s) == pytest.approx(lock - t) for s in slits)
    # reverse: tops hinge on the back, bottoms on the front
    assert dl.parent_fold("top_lid").parent == "back"
    assert dl.parent_fold("bottom_lid").parent == "front"
    ste = styles.tuck_end_carton(80, 40, 120, GC1, reverse=False)
    assert ste.parent_fold("bottom_lid").parent == "back"
    assert dl.extent() == pytest.approx((80 + 2 * t, 120 + 4 * t, 40 + 2 * t), abs=0.2)
    with pytest.raises(P.DimensionError):
        styles.tuck_end_carton(80, 40, 120, GC1, tuck=130)


def test_crash_lock_bottom_drawn_with_glue_and_diagonal():
    for dl in (
        styles.fefco_0711(300, 200, 150, C),
        styles.crash_lock_carton(70, 70, 180, BOARDS["SBS 400 g/m2"]),
    ):
        assert len(dl.extra_creases) == 2
        assert len([g for g in dl.glue if g[1] == "crash-lock glue"]) == 2
        assert dl.sequence_collisions() == []


def test_telescope_lid_fits_over_the_base():
    box = P.TelescopeBox(length=300, width=200, depth=100, clearance=1.0)
    t = C.t
    assert box.lid.internal[:2] == pytest.approx((300 + 2 * t + 2, 200 + 2 * t + 2))
    # closed: the lid's inside face rests on the base wall tops
    z = world(box, box.lid_panels[box.lid.root])[2]
    assert z == pytest.approx(100 + t)
    lifted = P.TelescopeBox(fold=0.5)
    assert world(lifted, lifted.lid_panels[lifted.lid.root])[2] > z + 50


def test_sleeve_slides_over_the_tray():
    st = P.SleeveAndTray(length=150, width=100, depth=30, clearance=0.5)
    t = GC1.t
    base = world(st, st.panels["base"], "face_out")
    bottom = world(st, st.sleeve_panels["bottom"], "face_in")
    assert bottom[2] == pytest.approx(base[2]) and bottom[0] == pytest.approx(base[0])
    sl = st.sleeve
    assert sl.internal == pytest.approx((150 + 2 * t, 100 + 2 * t + 1.0, 30 + t + 0.5))
    open_ = P.SleeveAndTray(fold=0.5)
    assert world(open_, open_.sleeve_panels["bottom"])[0] > base[0] + 50


def test_bad_inputs_raise_named_errors():
    with pytest.raises(P.DimensionError):
        P.RegularSlottedContainer(length=200, width=300)
    with pytest.raises(P.DimensionError):
        styles.fefco_0201(0, 10, 10, C)
    with pytest.raises(P.PackagingError):
        P.RegularSlottedContainer(fold=1.5)
    with pytest.raises(P.DielineError):
        dl = P.Dieline("x", C)
        dl.rect("a", 0, 0, 10, 10)
        dl.rect("b", 20, 0, 30, 10)
        dl.fold("a", "b", (10, 0), (10, 10))


# --------------------------------------------------------------------------- #
# Checks
# --------------------------------------------------------------------------- #


def test_collision_check_flags_flaps_in_one_layer():
    dl = styles.fefco_0203(400, 180, 150, C)
    for f in dl.folds:
        if f.child == "top_side_2":
            f.s = 0.5  # both full-width outer flaps in the same layer
    issues = package_checks(dl)
    errs = [i for i in issues if i["code"] == "packaging.fold_collision"]
    assert errs and set(errs[0]["components"]) == {"top_side_1", "top_side_2"}
    # inner and outer flaps swapped in the sequence also collide
    dl2 = styles.fefco_0201(300, 200, 150, C)
    for f in dl2.folds:
        if f.child.startswith("top_end"):
            f.s = 0.5
    assert "packaging.fold_collision" in codes(package_checks(dl2), "error")


def test_flap_and_glue_flap_width_checks():
    tiny = P.RegularSlottedContainer(
        length=60, width=30, depth=60, board="A flute 44 ECT"
    )
    assert "packaging.flap_width" in codes(tiny.check())
    narrow = styles.fefco_0201(300, 200, 150, C, glue=15)
    assert "packaging.glue_flap" in codes(package_checks(narrow), "warning")


def test_mckee_bct():
    # imperial form: 5.87 * 32 lbf/in * sqrt(0.1575 in * 39.37 in)
    h_in, z_in = 4.0 / 25.4, 1000.0 / 25.4
    lbf = 5.87 * 32 * math.sqrt(h_in * z_in)
    n = P.mckee_bct(32 * LBF_PER_IN, 4.0, 1000.0)
    assert n == pytest.approx(lbf * 4.4482216, rel=1e-4)
    box = P.RegularSlottedContainer(length=300, width=200, depth=150)
    info = [i for i in box.check() if i["code"] == "packaging.bct"][0]
    assert info["delta"]["bct_N"] == pytest.approx(
        P.mckee_bct(C.ect, C.t, 2 * 500 + 4 * C.t), rel=1e-3
    )
    heavy = P.RegularSlottedContainer(content_mass=25, stack=6)
    assert "packaging.bct" in codes(heavy.check(), "warning")
    assert P.required_bct(10, 3, 3) == pytest.approx(10 * 9.80665 * 2 * 3)
    with pytest.raises(ValueError):
        P.mckee_bct(0, 4, 1000)


def test_checks_reach_show_dag():
    box = P.RegularSlottedContainer()
    dag_codes = {c["code"] for c in show_dag(box)["checks"]}
    assert "packaging.bct" in dag_codes


# --------------------------------------------------------------------------- #
# Export, nesting, costing
# --------------------------------------------------------------------------- #


def test_layered_svg_and_dxf():
    carton = P.RteCartonDemo()
    svg = carton.dieline_svg()
    for layer in ("CUT", "CREASE", "PERF", "GLUE", "ENGRAVE", "SHEET"):
        assert f'<g id="{layer}"' in svg
    assert 'width="707mm"' in svg  # B2 press sheet
    dxf = carton.dieline_dxf()
    assert "2\nLAYER\n70\n6\n" in dxf
    n_crease = len(carton.dieline.crease_lines())
    assert dxf.count("8\nCREASE\n66\n1") == n_crease
    perf = carton.dieline.perfs[0]
    assert dxf.count("8\nPERF\n66\n1") == len(P.perforation_segments(perf))
    assert dxf.rstrip().endswith("EOF")


def test_nesting_and_board_usage():
    carton = P.ReverseTuckEndCarton()
    sheets = P.layout([carton] * 8, sheet="B2 500 x 707")
    assert sum(len(s.placements) for s in sheets) == 8
    use = P.board_usage(sheets)
    assert use["blanks"] == 8
    assert use["board_area_per_box_m2"] == pytest.approx(
        carton.dieline.area * 1e-6, rel=1e-4
    )
    assert 0 < use["utilization"] < 1
    assert use["sheet_area_m2"] == pytest.approx(len(sheets) * 0.5 * 0.707)
    with pytest.raises(P.UnknownBoard):
        P.layout(carton, sheet="A0")


def test_bom():
    bom = P.EcommerceMailer().__bom__()
    assert bom["procurement"] == "make" and bom["material"] == "E flute 32 ECT"
    assert bom["board_area_m2"] == pytest.approx(
        P.EcommerceMailer().dieline.area * 1e-6, rel=1e-3
    )


# --------------------------------------------------------------------------- #
# Inserts
# --------------------------------------------------------------------------- #


def test_partition_strips_and_slots():
    b = BOARDS["B flute 32 ECT"]
    ps = P.PartitionSet(
        length=300,
        width=200,
        height=150,
        rows=2,
        cols=3,
        board="B flute 32 ECT",
        clearance=0.5,
    )
    dls = ps.dielines()
    assert len(dls) == 1 + 2  # 1 long + 2 cross
    long_area = (300 - 2) * 150 - 2 * (b.t + 0.5) * 75
    assert dls[0].area == pytest.approx(long_area)
    # the long strip stands at y = W/2, the cross strips at x = L/3, 2L/3
    assert world(ps, ps.strips[0], "face_in")[1] == pytest.approx(100 - b.t / 2)
    assert world(ps, ps.strips[1], "face_in")[0] == pytest.approx(100 + b.t / 2)
    with pytest.raises(P.InsertError):
        P.PartitionSet(length=60, width=60, rows=6, cols=6)


def test_die_cut_insert_cutouts_and_webs():
    ins = P.DieCutInsert(length=200, width=150, outline="circle:30", rows=3, cols=4)
    p = ins.dieline.panels["pad"]
    hole = sum(abs(P.dieline.g2.signed_area(h)) for h in p.holes)
    assert hole == pytest.approx(12 * math.pi * 15**2, rel=0.01)
    assert ins.pockets == 12 and not ins.check()
    tight = P.DieCutInsert(
        length=300, width=200, outline="0,0 72,0 72,150 0,150", cols=4
    )
    assert "packaging.insert_web" in codes(tight.check(), "warning")
    with pytest.raises(P.InsertError):
        P.DieCutInsert(length=100, width=100, outline="0,0 60,0 60,60 0,60", cols=2)
    with pytest.raises(P.InsertError):
        P.DieCutInsert(outline="nonsense")
