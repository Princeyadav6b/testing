"""pytest suite for forgebot_core.anatomy_iso_svg (Day 1).

Covers: isometric projection math, painter's-algorithm ordering, exact
mass / centre-of-mass computation, explode directions, the 4-tone material
palette, standalone-HTML hygiene (zero external URLs, zero NaN, all
interactive controls present), every supported shape, generic handling of
rover / cobot-arm / humanoid archetypes, and end-to-end generation from
examples/humanoid_h2_1830/robot_spec.json.
"""
import json
import math
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forgebot_core.anatomy_iso_svg import (  # noqa: E402
    COS30,
    MATERIALS,
    compute_mass_properties,
    explode_vector_mm,
    generate_html,
    painter_sort_key,
    project_iso,
    render_html,
    render_svg,
    sort_parts_for_painting,
    validate_spec,
)

HUMANOID_SPEC = ROOT / "examples" / "humanoid_h2_1830" / "robot_spec.json"


def _part(name="p", pos=(0, 0, 0), size=(10, 10, 10), shape="box", material="gunmetal",
          mass=1.0, category="frame", subsystem=None, layer=None, dof_info=None):
    part = {
        "name": name,
        "category": category,
        "shape": shape,
        "material": material,
        "pos_mm": list(pos),
        "size_mm": list(size),
        "mass_kg": mass,
        "dof_info": dof_info,
    }
    if subsystem is not None:
        part["subsystem"] = subsystem
    if layer is not None:
        part["layer"] = layer
    return part


def _spec(parts, **extra):
    spec = {"name": extra.pop("name", "test_bot"), "archetype": extra.pop("archetype", "generic"), "parts": parts}
    spec.update(extra)
    return spec


@pytest.fixture(scope="module")
def humanoid():
    return json.loads(HUMANOID_SPEC.read_text(encoding="utf-8"))


# ----------------------------------------------------------------------
# Projection math
# ----------------------------------------------------------------------

def test_projection_origin_and_axes():
    assert project_iso((0, 0, 0)) == (0.0, 0.0)
    x_pt = project_iso((100, 0, 0))
    y_pt = project_iso((0, 100, 0))
    z_pt = project_iso((0, 0, 100))
    assert x_pt == pytest.approx((100 * COS30, 50.0))
    assert y_pt == pytest.approx((-100 * COS30, 50.0))
    assert z_pt == pytest.approx((0.0, -100.0))


def test_projection_scale_and_origin():
    sx, sy = project_iso((100, 100, 100), scale=2.0, origin=(10.0, 20.0))
    assert sx == pytest.approx(10.0)
    assert sy == pytest.approx((200 * 0.5 - 100) * 2.0 + 20.0)


def test_projection_view_vector_is_depth_only():
    # (1,1,1) is the view direction: it must project to (0,0).
    assert project_iso((1, 1, 1)) == pytest.approx((0.0, 0.0))


# ----------------------------------------------------------------------
# Painter's algorithm
# ----------------------------------------------------------------------

def test_painter_sort_far_before_near():
    far = _part(name="far", pos=(-500, -500, 0))
    near = _part(name="near", pos=(500, 500, 0))
    high = _part(name="high", pos=(0, 0, 900))
    ordered = sort_parts_for_painting([near, high, far])
    assert [p["name"] for p in ordered] == ["far", "high", "near"]


def test_painter_key_is_camera_distance():
    part = _part(pos=(10, 20, 30))
    assert painter_sort_key(part)[0] == pytest.approx(60.0)


def test_painter_shell_drawn_after_internal_at_same_centre():
    internal = _part(name="core", pos=(0, 0, 100), category="frame", layer="frame")
    shell = _part(name="skin_shell", pos=(0, 0, 100), category="shell", layer="shell")
    ordered = sort_parts_for_painting([shell, internal])
    assert [p["name"] for p in ordered] == ["core", "skin_shell"]


# ----------------------------------------------------------------------
# Mass / CoM / DOF physics on synthetic + flagship specs
# ----------------------------------------------------------------------

def test_mass_and_com_exact_synthetic():
    spec = _spec([
        _part(name="a", pos=(0, 0, 0), mass=1.0),
        _part(name="b", pos=(100, 0, 0), mass=3.0),
        _part(name="c", pos=(0, 100, 200), mass=0.0),
    ])
    props = compute_mass_properties(spec)
    assert props["total_mass_kg"] == pytest.approx(4.0)
    assert props["com_mm"] == pytest.approx([75.0, 0.0, 0.0])
    assert props["part_count"] == 3


def test_humanoid_mass_dof_height_budget(humanoid):
    props = compute_mass_properties(humanoid)
    assert props["total_mass_kg"] == pytest.approx(63.4, abs=1e-6)
    assert props["total_dof"] == 31
    assert props["part_count"] == 47
    assert props["bbox_max_mm"][2] == pytest.approx(1830.0)
    assert props["bbox_min_mm"][2] == pytest.approx(0.0)
    assert humanoid["expected"]["total_mass_kg"] == pytest.approx(props["total_mass_kg"])
    assert humanoid["expected"]["total_dof"] == props["total_dof"]


def test_humanoid_com_inside_bbox_and_independent_recompute(humanoid):
    props = compute_mass_properties(humanoid)
    # Independent recomputation (does not call the module's CoM code path again).
    total = sum(p["mass_kg"] for p in humanoid["parts"])
    expected = [
        sum(p["mass_kg"] * p["pos_mm"][axis] for p in humanoid["parts"]) / total
        for axis in range(3)
    ]
    assert props["com_mm"] == pytest.approx(expected)
    for axis in range(3):
        assert props["bbox_min_mm"][axis] <= props["com_mm"][axis] <= props["bbox_max_mm"][axis]
    # Near-bilateral symmetry: CoM x stays within 5 mm of the centreline
    # (the right-side cooling fan + cable harness shift it +2.25 mm).
    assert abs(props["com_mm"][0]) < 5.0


def test_humanoid_has_shell_and_internal_layers(humanoid):
    categories = {p["category"] for p in humanoid["parts"]}
    assert {"shell", "frame", "actuator", "battery", "electronics", "sensor"} <= categories
    subsystems = {p["subsystem"] for p in humanoid["parts"]}
    assert {"head", "torso", "arms", "legs", "electronics", "battery"} <= subsystems
    shapes = {p["shape"] for p in humanoid["parts"]}
    assert {"box", "cylinder", "sphere", "tube", "actuator"} <= shapes


# ----------------------------------------------------------------------
# Explode directions
# ----------------------------------------------------------------------

def test_explode_vectors_by_subsystem():
    head = explode_vector_mm(_part(name="h", subsystem="head", pos=(0, 0, 1700)))
    assert head[2] > 100
    left_arm = explode_vector_mm(_part(name="la", subsystem="arms", pos=(-300, 0, 1000)))
    right_arm = explode_vector_mm(_part(name="ra", subsystem="arms", pos=(300, 0, 1000)))
    assert left_arm[0] < 0 < right_arm[0]
    left_leg = explode_vector_mm(_part(name="ll", subsystem="legs", pos=(-110, 0, 400)))
    right_leg = explode_vector_mm(_part(name="rl", subsystem="legs", pos=(110, 0, 400)))
    assert left_leg[0] < -10 and right_leg[0] > 10
    battery = explode_vector_mm(_part(name="b", subsystem="battery", pos=(0, -100, 1000)))
    assert battery[1] < 0  # battery pack separates backward (-Y)
    generic = explode_vector_mm(_part(name="mystery", pos=(500, 500, 500)), centroid_mm=(0, 0, 0))
    assert generic[0] > 0 and generic[1] > 0 and generic[2] > 0


def test_explode_inferred_without_subsystem_field():
    part = _part(name="left_forearm_frame", pos=(-300, 0, 900))
    assert explode_vector_mm(part)[0] < 0


# ----------------------------------------------------------------------
# Palette
# ----------------------------------------------------------------------

def test_required_materials_have_four_tones():
    required = ["pearl_titanium", "carbon_fiber", "anodized_orange", "gunmetal",
                "cyan_sensor", "battery_emerald", "pcb_green"]
    hex_re = re.compile(r"^#[0-9a-fA-F]{6}$")
    for material in required:
        assert material in MATERIALS, material
        tones = MATERIALS[material]
        assert set(tones) == {"top", "left", "right", "stroke"}, material
        # Top must be the lightest tone of the four (museum 4-tone scheme).
        luminances = {k: int(v[1:3], 16) * 2 + int(v[3:5], 16) * 3 + int(v[5:7], 16) for k, v in tones.items()}
        assert luminances["top"] == max(luminances.values()), material
        assert all(hex_re.match(v) for v in tones.values()), material


# ----------------------------------------------------------------------
# Rendering: shapes, interactivity, hygiene
# ----------------------------------------------------------------------

def test_all_shapes_render(humanoid):
    parts = [
        _part(name="bx", shape="box"),
        _part(name="cy", shape="cylinder", pos=(200, 0, 0)),
        _part(name="sp", shape="sphere", pos=(0, 200, 0)),
        _part(name="tb", shape="tube", pos=(0, 0, 200)),
        _part(name="wh", shape="wheel", pos=(300, 300, 100), size=(180, 60, 180)),
        _part(name="ac", shape="actuator", pos=(-200, -200, 100),
              dof_info={"dof": 3, "axes": ["roll", "pitch", "yaw"], "torque_nm_peak": 50}),
    ]
    page = render_html(_spec(parts))
    assert page.count('class="part"') == 6
    for name in ("bx", "cy", "sp", "tb", "wh", "ac"):
        assert f'data-name="{name}"' in page
    assert "<ellipse" in page  # sphere / discs
    assert "<circle" in page  # wheel hub / actuator bolts
    # The flagship spec renders through the same code path.
    assert render_html(humanoid).count('class="part"') == len(humanoid["parts"])


def test_html_interactive_controls_present():
    page = render_html(_spec([_part(name="only", category="shell", layer="shell")]))
    for token in (
        'id="explode-slider"', 'type="range"', 'min="0"', 'max="100"',
        'id="explode-value"', 'id="xray-toggle"', 'id="inspector-panel"',
        'id="insp-name"', 'id="insp-dims"', 'id="insp-mass"', 'id="insp-material"',
        'id="insp-dof"', 'id="reset-view"', 'id="part-picker"',
        'id="com-marker"', 'id="com-plumb-line"', 'id="com-ground-marker"',
        'id="anatomy-svg"', ">CoM",
    ):
        assert token in page, token


def test_html_is_standalone_and_clean():
    page = render_html(_spec([_part(name="a"), _part(name="b", pos=(100, 0, 50))]))
    assert "NaN" not in page
    assert "Infinity" not in page
    assert "http://" not in page and "https://" not in page
    assert "<script src" not in page
    assert "<link" not in page.lower()
    assert "@import" not in page
    assert "url(" not in page.lower().replace("url(#", "")  # no external url() refs
    # Balanced-ish structure sanity: one svg, scripts closed.
    assert page.count("<svg") == 1 and page.count("</svg>") == 1
    assert page.count("<script") == page.count("</script>")


def test_html_escapes_malicious_part_names():
    evil = _part(name='x"><script>alert(1)</script>')
    page = render_html(_spec([evil]))
    # The attribute/text contexts must be escaped; the JSON island uses \uXXXX.
    assert '<script>alert(1)</script>' not in page
    assert "&quot;" in page or "\\u003cscript" in page
    assert page.count("<script") == page.count("</script>")


def test_render_is_deterministic(humanoid):
    assert render_html(humanoid) == render_html(humanoid)
    assert render_svg(humanoid) == render_svg(humanoid)


def test_svg_fragment_api():
    svg = render_svg(_spec([_part(name="a")]))
    assert svg.startswith("<svg")
    assert 'class="part"' in svg
    assert 'id="com-plumb-line"' in svg


# ----------------------------------------------------------------------
# Archetype coverage: rover + cobot arm through the generic path
# ----------------------------------------------------------------------

def test_rover_and_cobot_archetypes_render():
    rover = _spec([
        _part(name="chassis", category="frame", subsystem="chassis", pos=(0, 0, 180), size=(420, 620, 160)),
        _part(name="wheel_fl", shape="wheel", material="black_rubber", subsystem="wheels", pos=(-240, 200, 110), size=(110, 70, 220)),
        _part(name="wheel_fr", shape="wheel", material="black_rubber", subsystem="wheels", pos=(240, 200, 110), size=(110, 70, 220)),
        _part(name="wheel_rl", shape="wheel", material="black_rubber", subsystem="wheels", pos=(-240, -200, 110), size=(110, 70, 220)),
        _part(name="wheel_rr", shape="wheel", material="black_rubber", subsystem="wheels", pos=(240, -200, 110), size=(110, 70, 220)),
        _part(name="battery_pack", category="battery", subsystem="battery", material="battery_emerald", pos=(0, -80, 300), size=(300, 240, 90)),
        _part(name="lidar_mast", shape="cylinder", category="sensor", subsystem="sensors", material="cyan_sensor", pos=(0, 180, 420), size=(90, 90, 260)),
    ], name="rover_x", archetype="rover")
    page = render_html(rover)
    assert page.count('class="part"') == 7
    assert compute_mass_properties(rover)["bbox_max_mm"][2] == pytest.approx(550.0)

    cobot = _spec([
        _part(name="base", category="frame", subsystem="base", shape="cylinder", pos=(0, 0, 60), size=(220, 220, 120)),
        _part(name="shoulder_actuator", shape="actuator", subsystem="arms", pos=(0, 0, 200), size=(150, 150, 140),
              dof_info={"dof": 3, "axes": ["yaw", "pitch", "roll"], "torque_nm_peak": 80}),
        _part(name="upper_link", category="frame", subsystem="arms", pos=(160, 0, 340), size=(300, 90, 90)),
        _part(name="elbow_actuator", shape="actuator", subsystem="arms", pos=(320, 0, 340), size=(120, 120, 120),
              dof_info={"dof": 1, "axes": ["pitch"], "torque_nm_peak": 45}),
        _part(name="forearm_link", category="frame", subsystem="arms", pos=(320, 0, 520), size=(85, 85, 260)),
        _part(name="gripper", category="end_effector", subsystem="arms", pos=(320, 0, 690), size=(110, 140, 90)),
    ], name="cobot_6dof", archetype="cobot_arm")
    page = render_html(cobot)
    assert page.count('class="part"') == 6
    assert compute_mass_properties(cobot)["total_dof"] == 4


# ----------------------------------------------------------------------
# Validation failures
# ----------------------------------------------------------------------

def test_invalid_specs_raise():
    with pytest.raises(ValueError):
        validate_spec({"parts": []})
    with pytest.raises(ValueError):
        validate_spec(_spec([_part(pos=(0, 0))]))  # pos not length 3
    with pytest.raises(ValueError):
        validate_spec(_spec([_part(size=(10, -5, 10))]))
    with pytest.raises(ValueError):
        validate_spec(_spec([_part(shape="torus")]))
    with pytest.raises(ValueError):
        validate_spec(_spec([_part(mass=float("nan"))]))
    with pytest.raises(ValueError):
        validate_spec(_spec([_part(mass=-1)]))


# ----------------------------------------------------------------------
# End-to-end on the flagship humanoid file
# ----------------------------------------------------------------------

def test_end_to_end_humanoid_preview_file(humanoid, tmp_path):
    out = generate_html(HUMANOID_SPEC, tmp_path / "humanoid_h2_1830_anatomy.html")
    assert out.is_file()
    page = out.read_text(encoding="utf-8")
    assert page.count('class="part"') == len(humanoid["parts"]) == 47
    assert "63.40" in page  # total mass shown in the CoM label / summary
    assert "NaN" not in page and "Infinity" not in page
    assert "http://" not in page and "https://" not in page
    for token in ('id="explode-slider"', 'id="xray-toggle"', 'id="inspector-panel"', 'id="com-plumb-line"'):
        assert token in page
    # Every part is reachable in the picker and clickable on the model.
    for part in humanoid["parts"]:
        assert f'{part["name"]}</option>' in page
    # Shell parts are tagged for the X-Ray toggle.
    shell_count = sum(1 for p in humanoid["parts"] if p["category"] == "shell")
    # Count only <g> tags (the CSS selector contains the same string once).
    assert page.count('data-is-shell="1" data-explode-dx') == shell_count >= 10
    # Ground plane + plumb line coordinates are finite numbers.
    line = re.search(r'id="com-plumb-line" x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)"', page)
    assert line is not None
    assert all(math.isfinite(float(v)) for v in line.groups())


def test_cli_entrypoint(tmp_path, capsys):
    from forgebot_core.anatomy_iso_svg import main

    out = tmp_path / "cli_preview.html"
    rc = main([str(HUMANOID_SPEC), "-o", str(out)])
    assert rc == 0
    assert out.is_file()
    captured = capsys.readouterr().out
    assert "total_mass_kg=63.40" in captured
