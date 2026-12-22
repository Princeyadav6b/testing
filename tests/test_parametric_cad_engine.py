"""pytest suite for Day 2: parametric CAD engine + mechanical audit + exporters.

Covers mesh watertightness / analytic volumes for every parametric
primitive, DIN 912 bolt patterns, the cross-domain audit (connectivity,
severe interference, PCB/battery enclosure fit, DFM, fastener BOM)
including injected-fault detection, and OBJ/STL/URDF export validity
(SI metre conversion, positive-definite inertia, 31-DOF joint count on
the flagship humanoid).
"""
import copy
import json
import math
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forgebot_core.cad_urdf_exporter import (  # noqa: E402
    analytical_inertia,
    export_all,
    export_obj,
    export_stl_ascii,
    export_stl_binary,
    export_urdf,
    inertia_is_physical,
    part_mesh,
)
from forgebot_core.parametric_cad_engine import (  # noqa: E402
    BOLT_SPECS,
    audit_mechanical_assembly,
    beveled_chassis_mesh,
    bolt_pattern,
    box_mesh,
    cylinder_mesh,
    harmonic_actuator_mesh,
    mesh_volume,
    qdd_actuator_mesh,
    sphere_mesh,
    structural_tube_mesh,
    validate_mesh,
)

HUMANOID_SPEC = ROOT / "examples" / "humanoid_h2_1830" / "robot_spec.json"


@pytest.fixture(scope="module")
def humanoid():
    return json.loads(HUMANOID_SPEC.read_text(encoding="utf-8"))


def _part(name="p", pos=(0, 0, 0), size=(100, 100, 100), shape="box", material="gunmetal",
          mass=1.0, category="frame", subsystem=None, layer=None, dof_info=None):
    part = {
        "name": name, "category": category, "shape": shape, "material": material,
        "pos_mm": list(pos), "size_mm": list(size), "mass_kg": mass,
        "dof_info": dof_info if dof_info is not None else {"dof": 0},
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


def _assert_clean_mesh(mesh, approx_volume=None, rel_tol=0.02):
    report = validate_mesh(mesh)
    assert report["watertight"] is True, report
    assert report["volume_mm3"] > 0
    assert report["degenerate_faces"] == 0
    assert len(mesh["normals"]) == len(mesh["faces"])
    for normal in mesh["normals"]:
        assert math.sqrt(sum(v * v for v in normal)) == pytest.approx(1.0, abs=1e-6)
    for face in mesh["faces"]:
        assert all(0 <= i < report["vertex_count"] for i in face)
    if approx_volume is not None:
        assert report["volume_mm3"] == pytest.approx(approx_volume, rel=rel_tol)
    return report


# ----------------------------------------------------------------------
# Parametric primitives: watertightness + analytic volumes
# ----------------------------------------------------------------------

def test_box_cylinder_sphere_basics():
    _assert_clean_mesh(box_mesh([100, 60, 40]), approx_volume=240000.0, rel_tol=1e-9)
    _assert_clean_mesh(
        cylinder_mesh(radius_mm=30, height_mm=80, segments=96),
        approx_volume=math.pi * 30**2 * 80, rel_tol=0.005)
    _assert_clean_mesh(
        sphere_mesh(radius_mm=40, segments=64, rings=32),
        approx_volume=4.0 / 3.0 * math.pi * 40**3, rel_tol=0.01)


def test_qdd_actuator_mesh():
    mesh = qdd_actuator_mesh(segments=96)
    analytic = math.pi * (60**2 * 12 + 50**2 * 70 + 22.5**2 * 18)
    _assert_clean_mesh(mesh, approx_volume=analytic, rel_tol=0.015)
    meta = mesh["metadata"]
    assert meta["total_height_mm"] == pytest.approx(12 + 70 + 18)
    assert len(meta["bolt_holes"]) == 6
    for hole in meta["bolt_holes"]:
        radius = math.hypot(hole["x_mm"], hole["y_mm"])
        assert radius == pytest.approx(meta["bolt_pattern"]["bolt_circle_diameter_mm"] / 2.0)
        assert hole["hole_diameter_mm"] == pytest.approx(5.5)  # M5 clearance
    assert meta["bolt_pattern"]["tightening_torque_nm"] == pytest.approx(5.9)


def test_harmonic_actuator_mesh_with_cup_bore():
    mesh = harmonic_actuator_mesh(segments=96)
    analytic = (math.pi * 55**2 * 10
                + math.pi * 45**2 * (75 - 10)
                - math.pi * 37**2 * 45)
    _assert_clean_mesh(mesh, approx_volume=analytic, rel_tol=0.015)
    meta = mesh["metadata"]
    assert meta["inner_diameter_mm"] == pytest.approx(2 * (45 - 8))
    assert meta["cup_depth_mm"] == pytest.approx(45)
    # Hollow cup must be lighter than the solid stepped version.
    assert mesh_volume(mesh) < math.pi * 55**2 * 10 + math.pi * 45**2 * 65


def test_structural_tube_circular():
    mesh = structural_tube_mesh(segments=96)
    analytic = math.pi * (30**2 - 27**2) * 500
    _assert_clean_mesh(mesh, approx_volume=analytic, rel_tol=0.005)
    assert mesh["metadata"]["inner_diameter_mm"] == pytest.approx(54.0)


def test_structural_tube_rectangular_exact_volume():
    mesh = structural_tube_mesh(cross_section="rectangular", length_mm=400,
                                outer_width_mm=80, outer_depth_mm=50, wall_thickness_mm=4)
    analytic = (80 * 50 - 72 * 42) * 400
    _assert_clean_mesh(mesh, approx_volume=analytic, rel_tol=1e-9)
    assert mesh["metadata"]["inner_width_mm"] == pytest.approx(72.0)
    assert mesh["metadata"]["inner_depth_mm"] == pytest.approx(42.0)


def test_beveled_chassis_mesh():
    mesh = beveled_chassis_mesh()
    report = _assert_clean_mesh(mesh)
    box_volume = 600 * 400 * 180
    assert 0.5 * box_volume < report["volume_mm3"] < box_volume  # chamfers remove material


def test_bolt_pattern_table_and_positions():
    assert BOLT_SPECS["M3"]["pitch_mm"] == pytest.approx(0.5)
    assert BOLT_SPECS["M3"]["torque_nm"] == pytest.approx(1.29)
    assert BOLT_SPECS["M4"]["torque_nm"] == pytest.approx(2.95)
    assert BOLT_SPECS["M5"]["torque_nm"] == pytest.approx(5.9)
    assert BOLT_SPECS["M6"]["torque_nm"] == pytest.approx(10.1)
    assert BOLT_SPECS["M6"]["head_diameter_mm"] == pytest.approx(10.0)

    pattern = bolt_pattern("M4", bolt_circle_diameter_mm=100)
    assert pattern["bolt_count"] == 4  # DIN default for M4
    assert pattern["thread_engagement_mm"] == pytest.approx(5.0)  # 1.25 x d
    assert pattern["positions_mm"][0] == pytest.approx([50.0, 0.0], abs=1e-9)
    for x, y in pattern["positions_mm"]:
        assert math.hypot(x, y) == pytest.approx(50.0)
    _assert_clean_mesh(pattern["mesh"])  # single bolt solid itself

    pattern6 = bolt_pattern("M6", bolt_circle_diameter_mm=120, bolt_count=8)
    assert pattern6["bolt_count"] == 8
    assert len(pattern6["positions_mm"]) == 8


def test_parametric_invalid_parameters_raise():
    with pytest.raises(ValueError):
        qdd_actuator_mesh(flange_diameter_mm=80, stator_diameter_mm=100)
    with pytest.raises(ValueError):
        harmonic_actuator_mesh(cup_wall_mm=60)
    with pytest.raises(ValueError):
        structural_tube_mesh(wall_thickness_mm=40, outer_diameter_mm=60)
    with pytest.raises(ValueError):
        structural_tube_mesh(cross_section="hexagonal")
    with pytest.raises(ValueError):
        beveled_chassis_mesh(chamfer_mm=500)
    with pytest.raises(ValueError):
        bolt_pattern("M12", bolt_circle_diameter_mm=100)
    with pytest.raises(ValueError):
        box_mesh([100, 0, 50])


# ----------------------------------------------------------------------
# Cross-domain audit on the flagship humanoid
# ----------------------------------------------------------------------

def test_audit_humanoid_passes_all_gates(humanoid):
    report = audit_mechanical_assembly(humanoid)
    assert report["passed"] is True
    assert report["part_count"] == 47
    json.dumps(report)  # must be JSON-serialisable

    conn = report["connectivity"]
    assert conn["passed"] is True
    assert conn["component_count"] == 1
    assert conn["main_component_size"] == 47
    assert conn["floating_parts"] == []

    interf = report["interference"]
    assert interf["passed"] is True
    assert interf["severe"] == []
    assert interf["checked_pairs"] == 47 * 46 // 2

    fit = {c["part"]: c for c in report["enclosure_fit"]["checks"]}
    assert set(fit) == {"chest_pcb", "main_battery", "backpack_battery"}
    assert fit["chest_pcb"]["mode"] == "internal"
    assert fit["chest_pcb"]["min_clearance_mm"] == pytest.approx(5.0, abs=0.01)
    assert fit["chest_pcb"]["passed"] is True
    assert fit["main_battery"]["mode"] == "internal"
    assert fit["main_battery"]["min_clearance_mm"] == pytest.approx(12.5, abs=0.01)
    assert fit["backpack_battery"]["mode"] == "external_mount"
    assert fit["backpack_battery"]["mount_gap_mm"] == pytest.approx(8.0, abs=0.01)
    assert fit["backpack_battery"]["passed"] is True

    assert report["dfm"]["passed"] is True
    assert report["dfm"]["wall_violations"] == []
    cable = report["dfm"]["cable_channel_checks"]
    assert len(cable) == 1 and cable[0]["part"] == "cable_harness_torso" and cable[0]["passed"] is True


def test_fastener_bom_humanoid_counts(humanoid):
    bom = audit_mechanical_assembly(humanoid)["fastener_bom"]
    # Actuator flange sizes by peak torque + shell M3s + pcb/battery mounts:
    # M3: wrists 2x4 + shells 13x4 + pcb 6 = 66; M4: elbows/neck 3x4 + batteries 2x4 = 20
    # M5: knees+shoulders+ankles(upsized peak 105 Nm, Fix Sprint 1) 6x6 = 36
    # M6: hips 2x6 + waist 6 = 18; total 140.
    assert {k: v["count"] for k, v in bom["by_size"].items()} == {"M3": 66, "M4": 20, "M5": 36, "M6": 18}
    assert bom["total_bolts"] == 140
    assert bom["by_size"]["M3"]["tightening_torque_nm"] == pytest.approx(1.29)
    assert bom["by_size"]["M6"]["tightening_torque_nm"] == pytest.approx(10.1)
    assert sum(p["bolt_count"] for p in bom["patterns"]) == 140
    hip = next(p for p in bom["patterns"] if p["part"] == "left_hip_actuator")
    assert hip["bolt_size"] == "M6" and hip["bolt_count"] == 6


# ----------------------------------------------------------------------
# Audit detectors catch injected faults
# ----------------------------------------------------------------------

def test_floating_part_detector(humanoid):
    spec = copy.deepcopy(humanoid)
    spec["parts"].append(_part(name="lost_sensor", pos=(4000, 4000, 4000), size=(50, 50, 50),
                               category="sensor", subsystem="electronics"))
    report = audit_mechanical_assembly(spec)
    assert report["passed"] is False
    assert report["connectivity"]["floating_parts"] == ["lost_sensor"]
    assert report["connectivity"]["component_count"] == 2
    assert "lost_sensor" in report["summary"]["floating_parts"]


def test_connectivity_tolerance_parameter():
    spec = _spec([
        _part(name="a", pos=(0, 0, 0), size=(100, 100, 100)),
        _part(name="b", pos=(101.5, 0, 0), size=(100, 100, 100)),  # 1.5 mm gap
    ])
    assert audit_mechanical_assembly(spec)["connectivity"]["passed"] is True
    strict = audit_mechanical_assembly(spec, tolerance_mm=0.5)
    assert strict["connectivity"]["passed"] is False
    assert len(strict["connectivity"]["floating_parts"]) == 1


def test_oversized_pcb_fit_detector(humanoid):
    spec = copy.deepcopy(humanoid)
    pcb = next(p for p in spec["parts"] if p["name"] == "chest_pcb")
    pcb["size_mm"] = [800, 24, 600]  # wildly oversized for the chest enclosure
    report = audit_mechanical_assembly(spec)
    check = next(c for c in report["enclosure_fit"]["checks"] if c["part"] == "chest_pcb")
    assert check["passed"] is False
    assert check["mode"] == "internal"
    assert check["min_clearance_mm"] < 0
    assert "chest_pcb" in report["summary"]["enclosure_fit_failures"]
    assert report["enclosure_fit"]["passed"] is False


def test_oversized_battery_fit_detector():
    spec = _spec([
        _part(name="torso_frame", pos=(0, 0, 0), size=(300, 200, 200), category="frame", subsystem="torso"),
        _part(name="huge_battery", pos=(0, 0, 0), size=(500, 300, 300), category="battery", subsystem="battery"),
    ], archetype="humanoid")
    report = audit_mechanical_assembly(spec)
    check = next(c for c in report["enclosure_fit"]["checks"] if c["part"] == "huge_battery")
    assert check["passed"] is False
    assert report["passed"] is False


def test_severe_interference_detector():
    spec = _spec([
        _part(name="block_a", pos=(0, 0, 0), size=(200, 200, 200), category="frame"),
        _part(name="block_b", pos=(20, 0, 0), size=(200, 200, 200), category="frame"),
    ])
    report = audit_mechanical_assembly(spec)
    assert report["interference"]["passed"] is False
    assert len(report["interference"]["severe"]) == 1
    row = report["interference"]["severe"][0]
    assert row["parts"] == ["block_a", "block_b"]
    assert row["fraction_of_smaller"] == pytest.approx(0.9)
    assert row["penetration_mm"] == pytest.approx(180.0)


def test_shell_overlay_is_not_severe_interference():
    spec = _spec([
        _part(name="core_frame", pos=(0, 0, 0), size=(100, 100, 100), category="frame"),
        _part(name="core_shell", pos=(0, 40, 0), size=(110, 30, 110), category="shell", layer="shell"),
    ])
    report = audit_mechanical_assembly(spec)
    assert report["interference"]["severe"] == []
    assert report["interference"]["passed"] is True


def test_dfm_thin_wall_and_cable_channel_detectors(humanoid):
    spec = copy.deepcopy(humanoid)
    spec["parts"].append(_part(name="flimsy_shell", pos=(0, 200, 1430), size=(200, 1.0, 200),
                               category="shell", layer="shell", subsystem="torso"))
    report = audit_mechanical_assembly(spec)
    violations = {v["part"] for v in report["dfm"]["wall_violations"]}
    assert "flimsy_shell" in violations
    assert report["dfm"]["passed"] is False

    spec2 = copy.deepcopy(humanoid)
    spec2["parts"].append(_part(name="stray_cable", pos=(5000, 0, 0), size=(6, 6, 300),
                                shape="tube", category="cable", subsystem="torso"))
    report2 = audit_mechanical_assembly(spec2)
    cable = next(c for c in report2["dfm"]["cable_channel_checks"] if c["part"] == "stray_cable")
    assert cable["passed"] is False
    assert cable["cross_section_mm"] == pytest.approx(6.0)


def test_audit_invalid_spec_raises():
    with pytest.raises(ValueError):
        audit_mechanical_assembly({"parts": []})
    with pytest.raises(ValueError):
        audit_mechanical_assembly(_spec([_part(pos=(0, 0))]))


# ----------------------------------------------------------------------
# Exporter: per-part meshes
# ----------------------------------------------------------------------

def test_part_mesh_all_shapes_watertight():
    samples = [
        _part(name="bx", shape="box"),
        _part(name="cy", shape="cylinder", pos=(300, 0, 0)),
        _part(name="sp", shape="sphere", pos=(0, 300, 0), size=(80, 80, 60)),
        _part(name="tb", shape="tube", pos=(0, 0, 300), size=(60, 60, 200)),
        _part(name="wh", shape="wheel", pos=(500, 0, 0), size=(180, 60, 180)),
        _part(name="ac", shape="actuator", pos=(0, 500, 0), size=(140, 120, 120),
              dof_info={"dof": 1, "axes": ["pitch"], "torque_nm_peak": 80}),
    ]
    for part in samples:
        mesh = part_mesh(part)
        report = validate_mesh(mesh)
        assert report["watertight"] is True, (part["name"], report)
        assert report["volume_mm3"] > 0


# ----------------------------------------------------------------------
# Exporter: OBJ / STL
# ----------------------------------------------------------------------

def test_obj_export_structure(humanoid):
    text = export_obj(humanoid)
    groups = re.findall(r"^g (\S+)$", text, flags=re.M)
    assert groups == [p["name"] for p in humanoid["parts"]]
    assert len(re.findall(r"^usemtl (\S+)$", text, flags=re.M)) == 47
    vertices = re.findall(r"^v ([-\d.]+) ([-\d.]+) ([-\d.]+)$", text, flags=re.M)
    faces = re.findall(r"^f (\d+) (\d+) (\d+)$", text, flags=re.M)
    expected_verts = sum(len(part_mesh(p)["vertices"]) for p in humanoid["parts"])
    assert len(vertices) == expected_verts
    assert len(faces) == sum(len(part_mesh(p)["faces"]) for p in humanoid["parts"])
    all_idx = [int(v) for face in faces for v in face]
    assert min(all_idx) == 1 and max(all_idx) == expected_verts
    # 1:1 mm corner of the left foot: centre (-110,35,25) - half size (115,270,50)/2
    assert "v -167.5000 -100.0000 0.0000" in text


def test_stl_ascii_and_binary(humanoid):
    ascii_text = export_stl_ascii(humanoid)
    assert ascii_text.startswith("solid humanoid_h2_1830")
    assert ascii_text.rstrip().endswith("endsolid humanoid_h2_1830")
    facet_count = ascii_text.count("facet normal")
    expected = sum(len(part_mesh(p)["faces"]) for p in humanoid["parts"])
    assert facet_count == expected
    first_normal = re.search(r"facet normal ([-\d.]+) ([-\d.]+) ([-\d.]+)", ascii_text)
    nx, ny, nz = (float(first_normal.group(i)) for i in (1, 2, 3))
    assert math.sqrt(nx * nx + ny * ny + nz * nz) == pytest.approx(1.0, abs=1e-3)

    binary = export_stl_binary(humanoid)
    assert not binary[:5] == b"solid"
    assert len(binary) == 84 + 50 * facet_count
    (count,) = struct.unpack("<I", binary[80:84])
    assert count == facet_count
    # First binary facet: normal must be unit and consistent with winding.
    values = struct.unpack("<12fH", binary[84:134])
    normal, v0, v1, v2 = values[0:3], values[3:6], values[6:9], values[9:12]
    assert math.sqrt(sum(v * v for v in normal)) == pytest.approx(1.0, abs=1e-4)
    ux, uy, uz = (v1[i] - v0[i] for i in range(3))
    vx, vy, vz = (v2[i] - v0[i] for i in range(3))
    cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    clen = math.sqrt(cx * cx + cy * cy + cz * cz)
    assert (cx / clen, cy / clen, cz / clen) == pytest.approx(normal, abs=2e-3)


# ----------------------------------------------------------------------
# Exporter: analytical inertia + URDF
# ----------------------------------------------------------------------

def test_analytical_inertia_box_formula():
    part = _part(name="b", size=(100, 200, 300), mass=6.0)
    mass, (ixx, iyy, izz) = analytical_inertia(part)
    assert mass == pytest.approx(6.0)
    assert ixx == pytest.approx(6 * (0.2**2 + 0.3**2) / 12)
    assert iyy == pytest.approx(6 * (0.1**2 + 0.3**2) / 12)
    assert izz == pytest.approx(6 * (0.1**2 + 0.2**2) / 12)
    assert inertia_is_physical(ixx, iyy, izz)


def test_urdf_humanoid_structure(humanoid):
    text = export_urdf(humanoid)
    root = ET.fromstring(text)
    assert root.tag == "robot" and root.get("name") == "humanoid_h2_1830"
    links = root.findall("link")
    joints = root.findall("joint")
    link_names = [link.get("name") for link in links]
    assert set(p["name"] for p in humanoid["parts"]) <= set(link_names)

    # Tree: one root, every other link has exactly one parent joint.
    children = [j.find("child").get("link") for j in joints]
    assert len(children) == len(set(children)) == len(links) - 1
    roots = set(link_names) - set(children)
    assert roots == {"pelvis_frame"}
    for joint in joints:
        assert joint.find("parent").get("link") in link_names
        assert joint.find("child").get("link") in link_names

    # 31 actuated DOF in the spec -> exactly 31 revolute joints.
    revolute = [j for j in joints if j.get("type") == "revolute"]
    assert len(revolute) == 31
    assert all(j.find("limit") is not None for j in revolute)

    # Every link inertial tensor is positive-definite + triangle-legal,
    # and real part masses match the spec.
    mass_by_part = {p["name"]: p["mass_kg"] for p in humanoid["parts"]}
    checked = 0
    for link in links:
        inertia = link.find("./inertial/inertia")
        assert inertia is not None
        ixx, iyy, izz = (float(inertia.get(k)) for k in ("ixx", "iyy", "izz"))
        assert inertia_is_physical(ixx, iyy, izz), link.get("name")
        checked += 1
        if link.get("name") in mass_by_part:
            assert float(link.find("./inertial/mass").get("value")) == pytest.approx(
                mass_by_part[link.get("name")])
    assert checked == len(links)

    # SI conversion spot-check: foot joint origin = centre delta / 1000.
    foot_joint = next(j for j in joints if j.find("child").get("link") == "left_foot_shell")
    assert foot_joint.get("type") == "fixed"
    assert foot_joint.find("parent").get("link") == "left_ankle_actuator"
    origin = [float(v) for v in foot_joint.find("origin").get("xyz").split()]
    assert origin == pytest.approx([0.0, 0.035, -0.110], abs=1e-9)

    # Hip effort comes from dof_info peak torque (185 Nm).
    hip_limits = [j.find("limit") for j in revolute
                  if j.find("child").get("link").startswith("left_hip_actuator")
                  or j.find("parent").get("link").startswith("left_hip_actuator")]
    assert hip_limits and all(float(lim.get("effort")) == pytest.approx(185.0) for lim in hip_limits)

    # Knee pitch is one-sided flexion [0, 2.4].
    knee = [j for j in revolute if "knee" in j.get("name") and "pitch" in j.get("name")]
    assert knee and float(knee[0].find("limit").get("lower")) == pytest.approx(0.0)
    assert float(knee[0].find("limit").get("upper")) == pytest.approx(2.4)


def test_urdf_rover_synthetic():
    rover = _spec([
        _part(name="chassis", pos=(0, 0, 180), size=(420, 620, 160), category="frame",
              subsystem="chassis", mass=12.0),
        _part(name="wheel_fl", shape="wheel", material="black_rubber", pos=(-240, 200, 110),
              size=(110, 70, 220), category="actuator", subsystem="wheels", mass=1.5),
        _part(name="wheel_fr", shape="wheel", material="black_rubber", pos=(240, 200, 110),
              size=(110, 70, 220), category="actuator", subsystem="wheels", mass=1.5),
        _part(name="battery_pack", pos=(0, -80, 300), size=(300, 240, 90), category="battery",
              subsystem="battery", material="battery_emerald", mass=4.0),
    ], name="rover_x", archetype="rover")
    root = ET.fromstring(export_urdf(rover))
    links = {link.get("name"): link for link in root.findall("link")}
    assert set(links) == {"chassis", "wheel_fl", "wheel_fr", "battery_pack"}
    for link in links.values():
        inertia = link.find("./inertial/inertia")
        assert inertia_is_physical(float(inertia.get("ixx")), float(inertia.get("iyy")), float(inertia.get("izz")))
    wheel_joint = next(j for j in root.findall("joint") if j.find("child").get("link") == "wheel_fl")
    assert wheel_joint.find("parent").get("link") == "chassis"
    origin = [float(v) for v in wheel_joint.find("origin").get("xyz").split()]
    assert origin == pytest.approx([-0.24, 0.20, -0.07], abs=1e-9)


def test_export_all_writes_three_files(humanoid, tmp_path):
    paths = export_all(humanoid, tmp_path / "out")
    assert set(paths) == {"obj", "stl", "urdf"}
    for path in paths.values():
        assert path.is_file() and path.stat().st_size > 1000
    ET.fromstring(paths["urdf"].read_text(encoding="utf-8"))  # parses cleanly
    assert paths["stl"].read_text(encoding="utf-8").startswith("solid")


def test_exporter_invalid_specs_raise():
    with pytest.raises(ValueError):
        export_urdf({"parts": []})
    with pytest.raises(ValueError):
        export_obj(_spec([_part(shape="torus")]))
    with pytest.raises(ValueError):
        export_stl_ascii(_spec([_part(pos=(0, 0))]))


def test_exporter_cli(humanoid, tmp_path, capsys):
    from forgebot_core.cad_urdf_exporter import main

    rc = main([str(HUMANOID_SPEC), "-o", str(tmp_path / "cli_out")])
    assert rc == 0
    assert (tmp_path / "cli_out" / "humanoid_h2_1830.obj").is_file()
    assert (tmp_path / "cli_out" / "humanoid_h2_1830.stl").is_file()
    assert (tmp_path / "cli_out" / "humanoid_h2_1830.urdf").is_file()
    assert "revolute_dofs=31" in capsys.readouterr().out
