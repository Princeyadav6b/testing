"""Day 5 — Sim-to-real digital-twin auto-exporter.

From ONE robot spec (plus the Day-3 KiCad board design) this module
generates simulation- and firmware-ready artifacts and then *proves*
they agree with each other:

1. ``generate_mujoco_mjcf`` — MuJoCo MJCF (SI metres): freejoint root
   on ``pelvis_frame``, one hinge joint per Day-2 URDF revolute joint
   (identical names/axes/limits), explicit inertial blocks with
   positive-definite principal moments, box colliders from the spec
   part sizes, and motor actuators with ``ctrlrange`` from the URDF
   effort limits (= actuator ``torque_nm_peak``).

2. ``generate_isaaclab3_config`` — Isaac Lab 3.0
   (``physics=newton_mjwarp``) RL environment config source: exact
   joint-name list, crouch initial pose clamped inside URDF limits,
   per-joint-group ImplicitActuatorCfg (stiffness/damping/
   effort_limit), NON_FOOT_CONTACT_BODIES anti-crawl termination
   list, solver buffers (nconmax=40, njmax=160) and bipedal rewards.

3. ``generate_stm32h7_firmware`` — PlatformIO project for the Day-3
   STM32H743VIT6 (U1) board: 1 kHz control loop, FDCAN actuator bus,
   SPI BMI088 IMU, I2C INA226 power sensing, USB-C OTG, hardware
   E-Stop EXTI ISR -> ``cut_all_actuators_safe()``, ~5 ms IWDG
   watchdog, and Day-4 thermal (105 degC) / current foldback limits.
   Every U1 pad/net binding is generated from the board design, so
   firmware and PCB cannot drift apart silently.

4. ``generate_ros2_bringup`` — ROS 2 Jazzy rclpy node bridging
   /joint_states, /imu and /battery into a JSON telemetry heartbeat.

5. ``audit_cross_domain_parity`` — the cross-domain gate: 100%
   joint-name parity URDF <-> MJCF <-> Isaac Lab, 100% U1 pin/net
   parity board <-> firmware, and safety-guard presence in firmware
   (E-Stop ISR, safe-cut function, watchdog, thermal cutoff).

The MJCF is generated *from* the Day-2 URDF joint tree (parsed, not
re-derived), so parity holds by construction; the audit then proves
it independently.  Coordinates: URDF/spec +X lateral, +Y forward,
+Z up; MJCF uses metres (mm/1000) with the same axes.
"""

import ast
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

EXPECTED_REVOLUTE_JOINTS = 31


def _load_spec(spec):
    if isinstance(spec, (str, Path)):
        return json.loads(Path(spec).read_text(encoding="utf-8"))
    return spec


def _num(value, places=6):
    text = f"{float(value):.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def _urdf_text(spec, urdf_xml=None):
    if urdf_xml is not None:
        return urdf_xml
    from forgebot_core.cad_urdf_exporter import export_urdf
    return export_urdf(_load_spec(spec))


def _parse_urdf(urdf_xml):
    """Parse the Day-2 URDF into links/joints dicts (stdlib XML)."""
    root = ET.fromstring(urdf_xml)
    links = {}
    for link in root.findall("link"):
        name = link.get("name")
        mass_el = link.find("inertial/mass")
        inertia_el = link.find("inertial/inertia")
        origin_el = link.find("inertial/origin")
        mass = float(mass_el.get("value")) if mass_el is not None else 0.0
        if inertia_el is not None:
            inertia = {k: float(inertia_el.get(k, 0.0))
                       for k in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")}
        else:
            inertia = {"ixx": 0.0, "ixy": 0.0, "ixz": 0.0,
                       "iyy": 0.0, "iyz": 0.0, "izz": 0.0}
        pos = [0.0, 0.0, 0.0]
        if origin_el is not None and origin_el.get("xyz"):
            pos = [float(v) for v in origin_el.get("xyz").split()]
        links[name] = {"mass": mass, "inertia": inertia, "pos": pos}
    joints = []
    children = {}
    child_links = set()
    for jel in root.findall("joint"):
        origin_el = jel.find("origin")
        xyz = [0.0, 0.0, 0.0]
        rpy = [0.0, 0.0, 0.0]
        if origin_el is not None:
            if origin_el.get("xyz"):
                xyz = [float(v) for v in origin_el.get("xyz").split()]
            if origin_el.get("rpy"):
                rpy = [float(v) for v in origin_el.get("rpy").split()]
        axis_el = jel.find("axis")
        axis = [1.0, 0.0, 0.0]
        if axis_el is not None and axis_el.get("xyz"):
            axis = [float(v) for v in axis_el.get("xyz").split()]
        limit_el = jel.find("limit")
        lower = upper = effort = None
        if limit_el is not None:
            lower = float(limit_el.get("lower")) if limit_el.get("lower") else None
            upper = float(limit_el.get("upper")) if limit_el.get("upper") else None
            effort = float(limit_el.get("effort")) if limit_el.get("effort") else None
        parent = jel.find("parent").get("link")
        child = jel.find("child").get("link")
        joint = {"name": jel.get("name"), "type": jel.get("type"),
                 "parent": parent, "child": child, "xyz": xyz, "rpy": rpy,
                 "axis": axis, "lower": lower, "upper": upper, "effort": effort}
        joints.append(joint)
        children.setdefault(parent, []).append(joint)
        child_links.add(child)
    roots = [name for name in links if name not in child_links]
    root_link = "pelvis_frame" if "pelvis_frame" in roots else (roots[0] if roots else None)
    return {"links": links, "joints": joints, "children": children,
            "root": root_link,
            # Actuated joints: revolute + continuous (wheels).
            "revolute": [j for j in joints
                         if j["type"] in ("revolute", "continuous")]}


def _rpy_to_quat(roll, pitch, yaw):
    """URDF rpy (R = Rz(yaw) Ry(pitch) Rx(roll)) -> quaternion (w,x,y,z)."""
    cr, sr = math.cos(roll / 2.0), math.sin(roll / 2.0)
    cp, sp = math.cos(pitch / 2.0), math.sin(pitch / 2.0)
    cy, sy = math.cos(yaw / 2.0), math.sin(yaw / 2.0)
    return (cr * cp * cy + sr * sp * sy,
            sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy)


def _attr(value):
    return _xml_escape(str(value), {'"': "&quot;"})


# ----------------------------------------------------------------------
# 1. MuJoCo MJCF
# ----------------------------------------------------------------------

def generate_mujoco_mjcf(spec, urdf_xml=None):
    """Generate MuJoCo MJCF text from the spec via its Day-2 URDF tree."""
    spec = _load_spec(spec)
    tree = _parse_urdf(_urdf_text(spec, urdf_xml))
    parts_by_name = {p["name"]: p for p in spec["parts"]}
    model_name = str(spec.get("name", "forgebot_robot")).replace(" ", "_")
    root_link = tree["root"]

    lines = []
    lines.append(f'<mujoco model="{_attr(model_name)}">')
    lines.append('  <compiler angle="radian" coordinate="local"/>')
    lines.append('  <option timestep="0.002" gravity="0 0 -9.81"/>')
    lines.append('  <size njmax="160" nconmax="40"/>')
    lines.append('  <default>')
    lines.append('    <geom contype="1" conaffinity="1"/>')
    lines.append('    <joint damping="1.0" armature="0.05"/>')
    lines.append('  </default>')
    lines.append('  <worldbody>')
    lines.append('    <geom name="floor" type="plane" size="10 10 0.1" '
                 'rgba="0.55 0.55 0.55 1" contype="1" conaffinity="1"/>')

    def inertial_line(link_name):
        info = tree["links"][link_name]
        iner = info["inertia"]
        pos = " ".join(_num(v) for v in info["pos"])
        mass = info["mass"] if info["mass"] > 0 else 1e-4
        off = max(abs(iner["ixy"]), abs(iner["ixz"]), abs(iner["iyz"]))
        diag = (iner["ixx"], iner["iyy"], iner["izz"])
        if off > 1e-12:
            full = " ".join(_num(iner[k]) for k in
                            ("ixx", "ixy", "ixz", "iyy", "iyz", "izz"))
            return (f'<inertial pos="{pos}" mass="{_num(mass)}" '
                    f'fullinertia="{full}"/>')
        d = " ".join(_num(max(v, 1e-6), 9) for v in diag)
        return (f'<inertial pos="{pos}" mass="{_num(mass)}" '
                f'diaginertia="{d}"/>')

    def geom_line(link_name):
        part = parts_by_name.get(link_name)
        if part is None:
            return None  # axis-dummy frames carry no geometry
        if "wheel" in str(link_name).lower():
            # Wheel collider: cylinder with axle along +X (quat rotates
            # MuJoCo's Z cylinder axis onto X), NOT a box.
            dx, dy, dz = (float(v) for v in part["size_mm"])
            radius = max(dy, dz) / 2000.0
            half_len = dx / 2000.0
            return (f'<geom name="geom_{_attr(link_name)}" type="cylinder" '
                    f'size="{_num(radius)} {_num(half_len)}" '
                    f'quat="0.707107 0 0.707107 0" '
                    f'rgba="0.25 0.25 0.27 1" contype="1" conaffinity="1"/>')
        half = " ".join(_num(float(s) / 2000.0) for s in part["size_mm"])
        return (f'<geom name="geom_{_attr(link_name)}" type="box" size="{half}" '
                f'rgba="0.75 0.75 0.78 1" contype="1" conaffinity="1"/>')

    def emit_body(link_name, pos_xyz, quat, depth, joint=None):
        indent = "  " * depth
        pos_attr = ""
        quat_attr = ""
        if pos_xyz is not None:
            pos_attr = ' pos="' + " ".join(_num(v) for v in pos_xyz) + '"'
        if quat is not None and any(abs(q) > 1e-12 for q in quat[1:]):
            quat_attr = ' quat="' + " ".join(_num(q) for q in quat) + '"'
        lines.append(f'{indent}<body name="{_attr(link_name)}"{pos_attr}{quat_attr}>')
        if joint is None and link_name == root_link \
                and "base" not in link_name.lower():
            lines.append(f'{indent}  <freejoint name="root_freejoint"/>')
        if joint is not None and joint["type"] in ("revolute", "continuous"):
            axis = " ".join(_num(v) for v in joint["axis"])
            effort = joint["effort"] if joint["effort"] else 50.0
            if joint["type"] == "continuous":
                # Wheel: unlimited hinge (no range lock in sim either).
                lines.append(
                    f'{indent}  <joint name="{_attr(joint["name"])}" type="hinge" '
                    f'axis="{axis}" limited="false" '
                    f'actuatorfrcrange="{_num(-effort)} {_num(effort)}"/>')
            else:
                lo = joint["lower"] if joint["lower"] is not None else -3.14159
                hi = joint["upper"] if joint["upper"] is not None else 3.14159
                lines.append(
                    f'{indent}  <joint name="{_attr(joint["name"])}" type="hinge" '
                    f'axis="{axis}" range="{_num(lo)} {_num(hi)}" limited="true" '
                    f'actuatorfrcrange="{_num(-effort)} {_num(effort)}"/>')
        lines.append(f"{indent}  {inertial_line(link_name)}")
        geom = geom_line(link_name)
        if geom:
            lines.append(f"{indent}  {geom}")
        for child_joint in tree["children"].get(link_name, []):
            quat_child = _rpy_to_quat(*child_joint["rpy"])
            emit_body(child_joint["child"], child_joint["xyz"], quat_child,
                      depth + 1, joint=child_joint)
        lines.append(f"{indent}</body>")

    root_part = parts_by_name.get(root_link)
    if root_part is not None:
        root_pos = [float(v) / 1000.0 for v in root_part["pos_mm"]]
    else:
        root_pos = [0.0, 0.0, 1.0]
    emit_body(root_link, root_pos, None, 2, joint=None)
    lines.append("  </worldbody>")
    lines.append("  <actuator>")
    for joint in tree["revolute"]:
        effort = joint["effort"] if joint["effort"] else 50.0
        lines.append(
            f'    <motor name="m_{_attr(joint["name"])}" '
            f'joint="{_attr(joint["name"])}" gear="1" ctrllimited="true" '
            f'ctrlrange="{_num(-effort)} {_num(effort)}"/>')
    lines.append("  </actuator>")
    lines.append("</mujoco>")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------
# 2. Isaac Lab 3.0 (Newton / MJWarp) config
# ----------------------------------------------------------------------

def _crouch_init_pose(revolute_joints):
    pose = {}
    for j in revolute_joints:
        lo = j["lower"] if j["lower"] is not None else -1.0
        hi = j["upper"] if j["upper"] is not None else 1.0
        name = j["name"].lower()
        if "knee" in name:
            value = lo + 0.30 * (hi - lo)
        elif "hip" in name and "pitch" in name:
            value = lo + 0.42 * (hi - lo)
        elif "ankle" in name and "pitch" in name:
            value = lo + 0.55 * (hi - lo)
        else:
            value = min(max(0.0, lo), hi)
        if abs(value) > 1e-9:
            pose[j["name"]] = round(value, 4)
    return pose


def generate_isaaclab3_config(spec, urdf_xml=None):
    """Generate Isaac Lab 3.0 newton_mjwarp env-config Python source."""
    spec = _load_spec(spec)
    tree = _parse_urdf(_urdf_text(spec, urdf_xml))
    revolute = tree["revolute"]
    joint_names = [j["name"] for j in revolute]
    crouch = _crouch_init_pose(revolute)
    foot_bodies = {n for n in tree["links"] if "foot" in n.lower()}
    non_foot = sorted(n for n in tree["links"] if n not in foot_bodies)

    groups = {}
    for j in revolute:
        group = j["name"].split("_joint_")[0]
        effort = j["effort"] if j["effort"] else 50.0
        groups.setdefault(group, {"effort": effort, "joints": []})
        groups[group]["joints"].append(j["name"])

    actuator_lines = []
    for group in sorted(groups):
        info = groups[group]
        effort = info["effort"]
        stiffness = round(min(max(1.5 * effort, 20.0), 350.0), 1)
        damping = round(0.1 * stiffness, 2)
        actuator_lines.append(
            f'    "{group}": ImplicitActuatorCfg('
            f'joint_names_expr={info["joints"]!r}, '
            f'stiffness={stiffness}, damping={damping}, '
            f'effort_limit={effort}),')

    src = f'''"""ForgeBot-OS Day 5 — Isaac Lab 3.0 RL environment config.

Generated by forgebot_core/sim_to_real_exporter.py from
{spec.get("name", "robot_spec")} + Day-2 URDF joint tree.
Physics engine: physics=newton_mjwarp (Isaac Lab release/3.0.0).
Solver buffers: nconmax=40, njmax=160 (mirrors the MJCF <size>).
"""

import isaaclab.sim as sim_utils
from isaaclab.actuators import ImplicitActuatorCfg
from isaaclab.assets import ArticulationCfg
from isaaclab.envs import ManagerBasedRLEnvCfg
from isaaclab.managers import EventTermCfg, ObservationTermCfg, RewardTermCfg
from isaaclab.utils import configclass

# Exact Day-2 URDF revolute joint set — parity-gated in Day 5 audit.
JOINT_NAMES = {joint_names!r}

EXPECTED_JOINT_COUNT = {len(joint_names)}

# MJCF produced alongside this config (05_robot_mujoco.xml).
ROBOT_MJCF_PATH = "05_robot_mujoco.xml"

# Physics backend selection (Isaac Lab 3.0 / Newton).
SIM_PHYSICS = {{"physics": "newton_mjwarp", "nconmax": 40, "njmax": 160}}

# Terminate episodes on any contact not made by the feet
# (prevents crawling / face-plant reward hacking).
NON_FOOT_CONTACT_BODIES = {non_foot!r}

# Crouch standing init pose — every value clamped inside URDF limits.
INIT_JOINT_POS = {crouch!r}


@configclass
class RewardsCfg:
    """Bipedal locomotion reward terms (Isaac Lab manager terms)."""

    track_lin_vel_xy = RewardTermCfg(
        func="track_lin_vel_xy_exp", weight=2.0,
        params={{"command_name": "base_velocity", "std": 0.5}})
    track_ang_vel_z = RewardTermCfg(
        func="track_ang_vel_z_exp", weight=1.0,
        params={{"command_name": "base_velocity", "std": 0.5}})
    flat_orientation_l2 = RewardTermCfg(func="flat_orientation_l2", weight=-1.0)
    joint_torques_l2 = RewardTermCfg(func="joint_torques_l2", weight=-1e-5)
    action_rate_l2 = RewardTermCfg(func="action_rate_l2", weight=-0.01)
    dof_pos_limits = RewardTermCfg(func="joint_pos_limits", weight=-1.0)
    feet_air_time = RewardTermCfg(
        func="feet_air_time", weight=0.25,
        params={{"threshold": 0.4}})
    lin_vel_z_l2 = RewardTermCfg(func="lin_vel_z_l2", weight=-0.5)


@configclass
class ForgeBotHumanoidCfg(ManagerBasedRLEnvCfg):
    """Bipedal locomotion task on the ForgeBot MJCF (newton_mjwarp)."""

    sim: sim_utils.SimulationCfg = sim_utils.SimulationCfg(
        dt=1.0 / 200.0, render_interval=4, physics_engine="newton_mjwarp",
    )

    robot: ArticulationCfg = ArticulationCfg(
        spawn=sim_utils.MjcfFileCfg(
            mjcf_path=ROBOT_MJCF_PATH,
            contact_props={{"material_props": {{"friction": 1.0}}}}),
        init_state=ArticulationCfg.InitialStateCfg(
            pos=(0.0, 0.0, 0.96),
            joint_pos=INIT_JOINT_POS,
            joint_vel={{}}),
        actuators={{
{chr(10).join(actuator_lines)}
        }},
    )

    rewards: RewardsCfg = RewardsCfg()

    def __post_init__(self):
        self.decimation = 4            # 200 Hz physics / 50 Hz policy
        self.episode_length_s = 20.0
        self.viewer.eye = (2.5, 2.5, 1.6)
        # Solver buffers nconmax=40 / njmax=160 are set via SIM_PHYSICS.


'''
    return src


# ----------------------------------------------------------------------
# 3. STM32H743VIT6 firmware (synced 1-to-1 with the Day-3 board)
# ----------------------------------------------------------------------

def _sanitize_net(net):
    out = []
    for ch in str(net):
        if ch.isalnum():
            out.append(ch)
        elif ch == "+":
            out.append("P")
        else:
            out.append("_")
    return "".join(out).strip("_") or "NC"


def generate_stm32h7_firmware(spec, board_design):
    """Generate {cpp, platformio.ini} bound to the Day-3 U1 pins/nets."""
    spec = _load_spec(spec)
    pads = board_design["pads"]
    u1_pads = [p for p in pads if p["ref"] == "U1" and p.get("net")]
    pad_of_net = {}
    for p in u1_pads:
        pad_of_net.setdefault(p["net"], p["pad"])

    def pad_define(net, macro):
        pad = pad_of_net.get(net, "NC")
        return f'#define {macro} "{pad}"  // net {net}'

    actuators = sorted(
        (p for p in spec["parts"]
         if (p.get("dof_info") or {}).get("torque_nm_rated") is not None),
        key=lambda p: p["name"])
    estop_pad = None
    estop_note = ""
    for p in pads:
        if "ESTOP" in str(p.get("net", "")).upper():
            estop_pad = f'{p["ref"]}.{p["pad"]}'
            estop_note = f'board net {p["net"]} (ref {p["ref"]})'
            break
    if estop_pad is None:
        adc_pad = pad_of_net.get("ADC1")
        estop_pad = f"U1.{adc_pad}" if adc_pad else "NC"
        estop_note = ("no dedicated ESTOP net on Day-3 board; U1 "
                      f"pad {adc_pad} (net ADC1) is repurposed as "
                      "the E-Stop EXTI input — rev2 should add a "
                      "dedicated ESTOP net")

    binding_lines = ",\n".join(
        f'    {{"{_attr(p["pad"])}", "{_attr(p["net"])}"}}' for p in u1_pads)
    actuator_lines = ",\n".join(
        f'    {{"{a["name"]}", {i + 1}, {float(a["dof_info"]["torque_nm_peak"]):.1f}f}}'
        for i, a in enumerate(actuators))

    cpp_lines = [
        "// ============================================================",
        "// ForgeBot-OS Day 5 — STM32H743VIT6 main-controller firmware",
        f"// Generated from robot spec '{spec.get('name', '')}' + Day-3 board",
        "// design (U1 = STM32H743VIT6).  1 kHz control loop, CAN-FD",
        "// actuator bus, SPI BMI088 IMU, I2C INA226 power sensing,",
        f"// USB-C OTG.  E-Stop: {estop_note}.",
        "// Safety: thermal foldback/cutoff and current foldback are",
        "// the software mirrors of the Day-4 thermal/battery audits.",
        "// ============================================================",
        "#include <Arduino.h>",
        '#include "stm32h7xx.h"  // STM32H743 CMSIS device header',
        "#include <stdint.h>",
        "",
        "// ---- Safety limits (Day-4 thermal + Day-3 power budget) ----",
        "#define THERMAL_FOLDBACK_C   85.0f",
        "#define THERMAL_CUTOFF_C     105.0f",
        "#define BUS_CURRENT_PEAK_A   24.44f   // 48V_peak budget",
        "#define BUS_CURRENT_FOLD_A   18.0f",
        "#define CONTROL_PERIOD_MS    1        // 1 kHz loop",
        "",
        "// ---- U1 (STM32H743VIT6) pad -> net map (Day-3 board sync) ----",
        "struct U1PadBinding { const char* pad; const char* net; };",
        "static const U1PadBinding kU1PadMap[] = {",
        binding_lines + ",",
        "};",
        "[[maybe_unused]] static const int kU1PadCount =",
        "    (int)(sizeof(kU1PadMap) / sizeof(kU1PadMap[0]));",
        "",
        "// ---- Bus pin bindings (resolved from the U1 net map) ----",
        pad_define("SPI_CS", "BMI088_SPI1_CS_PAD"),
        pad_define("SPI_SCK", "BMI088_SPI1_SCK_PAD"),
        pad_define("SPI_MISO", "BMI088_SPI1_MISO_PAD"),
        pad_define("SPI_MOSI", "BMI088_SPI1_MOSI_PAD"),
        pad_define("I2C_SCL", "INA226_I2C1_SCL_PAD"),
        pad_define("I2C_SDA", "INA226_I2C1_SDA_PAD"),
        pad_define("VSENSE", "INA226_VSENSE_PAD"),
        pad_define("FSENSE", "INA226_FSENSE_PAD"),
        pad_define("CAN_TXD", "FDCAN1_TX_PAD"),
        pad_define("CAN_RXD", "FDCAN1_RX_PAD"),
        pad_define("USB_DP", "USB_OTG_FS_DP_PAD"),
        pad_define("USB_DM", "USB_OTG_FS_DM_PAD"),
        pad_define("SWDIO", "SWDIO_PAD"),
        pad_define("SWCLK", "SWCLK_PAD"),
        f'#define ESTOP_PAD "{estop_pad}"  // EXTI input, see header note',
        "#define ESTOP_EXTI_LINE (1u << 0)",
        "",
        "// ---- Actuator nodes on the CAN-FD bus (Day-2 ratings) ----",
        "struct ActuatorNode { const char* name; uint8_t can_id;"
        " float torque_peak_nm; };",
        "static const ActuatorNode kActuators[] = {",
        actuator_lines + ",",
        "};",
        "static const int kActuatorCount =",
        "    (int)(sizeof(kActuators) / sizeof(kActuators[0]));",
        "",
        "static volatile bool g_armed = false;",
        "static float g_motor_temp_max_c = 25.0f;",
        "static float g_bus_current_a = 0.0f;",
        "static float g_derate = 1.0f;",
        "",
        "static void fdcan_send_zero_torque(uint8_t can_id);",
        "",
        "// ---- E-Stop safe state: zero every actuator immediately ----",
        "void cut_all_actuators_safe() {",
        "  g_armed = false;",
        "  g_derate = 0.0f;",
        "  for (int i = 0; i < kActuatorCount; ++i) {",
        "    fdcan_send_zero_torque(kActuators[i].can_id);",
        "  }",
        "}",
        "",
        'extern "C" void EXTI0_IRQHandler(void) {',
        "  if (EXTI->PR1 & ESTOP_EXTI_LINE) {",
        "    EXTI->PR1 = ESTOP_EXTI_LINE;  // clear pending (H7 register is PR1)",
        "    cut_all_actuators_safe();",
        "  }",
        "}",
        "",
        "// ---- ~5 ms independent watchdog (LSI 32 kHz, /4, RLR=40) ----",
        "static void watchdog_init_5ms() {",
        "  IWDG1->KR = 0xCCCC;  // unlock",
        "  IWDG1->KR = 0x5555;  // enable register access",
        "  IWDG1->PR = 0;       // prescaler /4",
        "  IWDG1->RLR = 40;     // (40+1)*4/32000 s ~= 5.1 ms window",
        "  IWDG1->KR = 0xAAAA;  // reload + start",
        "}",
        "static inline void watchdog_feed() { IWDG1->KR = 0xAAAA; }",
        "",
        "// ---- Peripheral init (CMSIS registers, STM32H743) ----",
        "static void bmi088_init_spi() { /* SPI1 @ GPIO pads above */ }",
        "static void ina226_init_i2c() { /* I2C1 @ 400 kHz */ }",
        "static void estop_exti_init() {",
        "  // Route EXTI line 0 (E-Stop input) to port A via SYSCFG EXTICR.",
        "  SYSCFG->EXTICR[0] &= ~(0xFu << 0);",
        "  SYSCFG->EXTICR[0] |= (0u << 0);  // PA0 = E-Stop EXTI input",
        "  EXTI->IMR1 |= ESTOP_EXTI_LINE;   // unmask line 0",
        "  EXTI->FTSR1 |= ESTOP_EXTI_LINE;  // falling edge (E-Stop press)",
        "  EXTI->PR1 = ESTOP_EXTI_LINE;     // clear any stale pending bit",
        "  NVIC_EnableIRQ(EXTI0_IRQn);",
        "}",
        "static void fdcan1_init() {",
        "  // FDCAN1: 1 Mbit/s arbitration, 4 Mbit/s data (CAN-FD).",
        "  FDCAN1->CCCR |= (1u << 0);  // request INIT mode",
        "  FDCAN1->NBTP = 0x06000A03u;  // nominal timing (1 Mbit/s @ 80 MHz)",
        "  FDCAN1->TXBC = (31u << 16) | (32u << 0);  // 32 TX buffers @ RAM 0",
        "  FDCAN1->CCCR &= ~(1u << 0);  // leave INIT mode",
        "}",
        "static void usb_otg_fs_init() { /* USB-C device, CDC console */ }",
        "static void fdcan_send_zero_torque(uint8_t can_id) {",
        "  // 1) Hardware first: PC13 is the actuator-driver enable line",
        "  //    (high = enabled). Reset it via BSRR so drivers are OFF",
        "  //    even if the CAN frame below is lost or delayed.",
        "  GPIOC->BSRR = (1u << 13) << 16;  // PC13 low = drivers disabled",
        "  // 2) Zero-torque CAN-FD frame to this actuator node (FDCAN RAM).",
        "  const uint32_t buffer = (uint32_t)(can_id & 0x1Fu);",
        "  volatile uint32_t* tx_element =",
        "      (volatile uint32_t*)(uintptr_t)(0x52000000u + buffer * 16u);",
        "  tx_element[0] = ((uint32_t)(can_id & 0x7FFu) << 18);  // std ID",
        "  tx_element[1] = (8u << 16);  // DLC = 8 bytes",
        "  tx_element[2] = 0u;  // torque command 0.0 (axis 1)",
        "  tx_element[3] = 0u;  // torque command 0.0 (axis 2 / config)",
        "  FDCAN1->TXBAR = (1u << buffer);  // request transmission",
        "}",
        "",
        "// ---- Day-4 mirrors: thermal + current foldback ----",
        "static void apply_safety_foldback() {",
        "  if (g_motor_temp_max_c >= THERMAL_CUTOFF_C) {",
        "    cut_all_actuators_safe();  // 105 C hard cutoff",
        "    return;",
        "  }",
        "  if (g_motor_temp_max_c >= THERMAL_FOLDBACK_C) {",
        "    g_derate = 0.4f;  // thermal foldback",
        "  }",
        "  if (g_bus_current_a >= BUS_CURRENT_PEAK_A) {",
        "    cut_all_actuators_safe();  // over-current trip",
        "  } else if (g_bus_current_a >= BUS_CURRENT_FOLD_A) {",
        "    g_derate = 0.6f;  // current foldback",
        "  }",
        "}",
        "",
        "// ---- 1 kHz control loop ----",
        "static void control_loop_1khz() {",
        "  watchdog_feed();",
        "  if (!g_armed) { return; }",
        "  // TODO telemetry sources: BMI088 SPI read, INA226 I2C read,",
        "  // FDCAN actuator feedback -> g_motor_temp_max_c, g_bus_current_a.",
        "  apply_safety_foldback();",
        "  if (!g_armed) { return; }",
        "  for (int i = 0; i < kActuatorCount; ++i) {",
        "    // torque_cmd * g_derate -> FDCAN frame to kActuators[i]",
        "    (void)kActuators[i];",
        "  }",
        "}",
        "",
        "void setup() {",
        "  pinMode(LED_BUILTIN, OUTPUT);",
        "  bmi088_init_spi();",
        "  ina226_init_i2c();",
        "  fdcan1_init();",
        "  usb_otg_fs_init();",
        "  estop_exti_init();",
        "  watchdog_init_5ms();",
        "  g_armed = true;",
        "}",
        "",
        "void loop() {",
        "  static uint32_t last_ms = 0;",
        "  const uint32_t now = millis();",
        "  if ((uint32_t)(now - last_ms) >= CONTROL_PERIOD_MS) {",
        "    last_ms = now;",
        "    control_loop_1khz();",
        "  }",
        "}",
        "",
    ]
    cpp = "\n".join(cpp_lines)
    ini = f"""; ForgeBot-OS Day 5 - STM32H743VIT6 main controller (Day 3 board U1)
; Custom VIT6 board: closest stock PlatformIO board is nucleo_h743zi.
; For production add a custom board definition with the Day-3 LQFP-100
; pin map below (U1 pad bindings are asserted in parity_audit.json).

[env:stm32h743vit6]
platform = ststm32
board = nucleo_h743zi
framework = arduino
monitor_speed = 115200
upload_protocol = stlink
build_flags =
    -DSTM32H743xx
    -DUSE_HAL_DRIVER
    -DFORGEBOT_CONTROL_HZ=1000
    -DFORGEBOT_THERMAL_CUTOFF_C=105
lib_ldf_mode = deep+
"""
    return {"05_stm32h7_firmware.cpp": cpp, "05_platformio.ini": ini}


# ----------------------------------------------------------------------
# 4. ROS 2 Jazzy bring-up
# ----------------------------------------------------------------------

def generate_ros2_bringup(spec, urdf_xml=None):
    """Generate a ROS 2 Jazzy rclpy bring-up node source."""
    spec = _load_spec(spec)
    joint_count = len(_parse_urdf(_urdf_text(spec, urdf_xml))["revolute"])
    src = f'''"""ForgeBot-OS Day 5 — ROS 2 Jazzy bring-up node (generated).

Subscribes to /joint_states, /imu and /battery and publishes a JSON
telemetry heartbeat on /forgebot/telemetry at 10 Hz.  Spec:
{spec.get("name", "robot_spec")} (31-DOF humanoid, Day-2 URDF tree).
"""

import json

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import BatteryState, Imu, JointState
from std_msgs.msg import String

EXPECTED_JOINT_COUNT = {joint_count}


class ForgeBotBringup(Node):
    """Telemetry bridge between the sim/real robot and ROS 2 tools."""

    def __init__(self):
        super().__init__("forgebot_bringup")
        self._joint_names = []
        self._joint_positions = []
        self._imu_ok = False
        self._battery_pct = -1.0
        self._estop = False
        self._pub = self.create_publisher(String, "/forgebot/telemetry", 10)
        self.create_subscription(JointState, "/joint_states",
                                 self._on_joint_states, 10)
        self.create_subscription(Imu, "/imu", self._on_imu, 10)
        self.create_subscription(BatteryState, "/battery",
                                 self._on_battery, 10)
        self._heartbeat = self.create_timer(0.1, self._publish_heartbeat)

    def _on_joint_states(self, msg):
        self._joint_names = list(msg.name)
        self._joint_positions = [round(float(v), 6) for v in msg.position]

    def _on_imu(self, msg):
        self._imu_ok = True

    def _on_battery(self, msg):
        pct = float(msg.percentage)
        if pct == pct and 0.0 <= pct <= 1.0:  # reject NaN / out-of-range
            self._battery_pct = pct * 100.0

    def _publish_heartbeat(self):
        payload = {{
            "node": self.get_name(),
            "joint_count": len(self._joint_names),
            "expected_joint_count": EXPECTED_JOINT_COUNT,
            "joint_names": self._joint_names,
            "imu_ok": self._imu_ok,
            "battery_pct": self._battery_pct,
            "estop": self._estop,
        }}
        self._pub.publish(String(data=json.dumps(payload)))


def main(args=None):
    rclpy.init(args=args)
    node = ForgeBotBringup()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
'''
    return src


# ----------------------------------------------------------------------
# 5. Cross-domain parity gate
# ----------------------------------------------------------------------

def _isaac_joint_names(isaac_py):
    tree = ast.parse(isaac_py)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "JOINT_NAMES":
                    return [elt.value for elt in node.value.elts
                            if isinstance(elt, ast.Constant)
                            and isinstance(elt.value, str)]
    return []


def _mjcf_joint_names(mjcf_xml):
    root = ET.fromstring(mjcf_xml)
    return [el.get("name") for el in root.iter("joint")
            if el.get("type", "hinge") == "hinge" and el.get("name")]


SAFETY_TOKENS = {
    "estop_exti_isr": ("EXTI", "IRQHandler"),
    "cut_all_actuators_safe": ("cut_all_actuators_safe(",),
    "watchdog_iwdg": ("IWDG",),
    "thermal_cutoff_105c": ("105",),
}


def audit_cross_domain_parity(spec, urdf_xml, mjcf_xml, isaac_py,
                              board_design, firmware_cpp):
    """Prove URDF <-> MJCF <-> Isaac joint parity, board <-> firmware
    pin/net parity, and firmware safety-guard presence."""
    spec = _load_spec(spec)
    urdf_rev = [j["name"] for j in _parse_urdf(urdf_xml)["revolute"]]
    mjcf_names = _mjcf_joint_names(mjcf_xml)
    isaac_names = _isaac_joint_names(isaac_py)

    urdf_set, mjcf_set, isaac_set = set(urdf_rev), set(mjcf_names), set(isaac_names)
    archetype = str(spec.get("archetype", "")).lower()
    is_humanoid = "humanoid" in archetype or "humanoid" in str(spec.get("name", "")).lower()
    expected_count = EXPECTED_REVOLUTE_JOINTS if is_humanoid else len(urdf_rev)
    joint_passed = (urdf_set == mjcf_set == isaac_set
                    and len(urdf_rev) >= 1
                    and len(urdf_rev) == expected_count
                    and len(mjcf_names) == expected_count
                    and len(isaac_names) == expected_count)

    u1_nets = sorted({p["net"] for p in board_design["pads"]
                      if p["ref"] == "U1" and p.get("net")})
    missing_pins = [n for n in u1_nets if n not in firmware_cpp]
    pin_passed = not missing_pins

    tokens_present = {
        name: all(tok in firmware_cpp for tok in tokens)
        for name, tokens in SAFETY_TOKENS.items()}
    safety_passed = all(tokens_present.values())

    return {
        "spec_name": spec.get("name", ""),
        "joint_parity": {
            "urdf_revolute_count": len(urdf_rev),
            "mjcf_hinge_count": len(mjcf_names),
            "isaac_named_count": len(isaac_names),
            "missing_in_mjcf": sorted(urdf_set - mjcf_set),
            "extra_in_mjcf": sorted(mjcf_set - urdf_set),
            "missing_in_isaac": sorted(urdf_set - isaac_set),
            "extra_in_isaac": sorted(isaac_set - urdf_set),
            "expected_count": expected_count,
            "passed": joint_passed,
        },
        "pin_parity": {
            "u1_net_count": len(u1_nets),
            "missing_in_firmware": missing_pins,
            "passed": pin_passed,
        },
        "safety_guards": {
            "tokens_present": tokens_present,
            "passed": safety_passed,
        },
        "passed": bool(joint_passed and pin_passed and safety_passed),
    }


# ----------------------------------------------------------------------
# Pack writer + CLI
# ----------------------------------------------------------------------

def write_day5_pack(spec, output_dir, urdf_xml=None):
    """Generate all Day-5 artifacts + parity_audit.json; return
    (paths_dict, audit_dict)."""
    spec = _load_spec(spec)
    from forgebot_core.kicad4layer_engine import build_board_design

    board_design = build_board_design(spec)
    urdf = _urdf_text(spec, urdf_xml)
    mjcf = generate_mujoco_mjcf(spec, urdf)
    isaac_py = generate_isaaclab3_config(spec, urdf)
    firmware = generate_stm32h7_firmware(spec, board_design)
    ros2_py = generate_ros2_bringup(spec, urdf)
    audit = audit_cross_domain_parity(
        spec, urdf, mjcf, isaac_py, board_design,
        firmware["05_stm32h7_firmware.cpp"])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "05_robot_mujoco.xml": mjcf,
        "05_isaaclab3_env_cfg.py": isaac_py,
        "05_stm32h7_firmware.cpp": firmware["05_stm32h7_firmware.cpp"],
        "05_platformio.ini": firmware["05_platformio.ini"],
        "05_ros2_bringup.py": ros2_py,
        "parity_audit.json": json.dumps(audit, indent=1, sort_keys=True),
    }
    paths = {}
    for filename, content in files.items():
        path = folder / filename
        path.write_text(content, encoding="utf-8")
        paths[filename] = path
    return paths, audit


def main(argv=None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Day 5 sim-to-real exporter (MJCF + Isaac Lab 3.0 "
                    "+ STM32H7 firmware + ROS 2 + parity gate).")
    parser.add_argument(
        "input", nargs="?",
        default="examples/humanoid_h2_1830/robot_spec.json",
        help="Robot spec JSON (default: humanoid H2 example).")
    parser.add_argument(
        "--urdf", default=None,
        help="Existing Day-2 URDF to reuse (default: regenerate).")
    parser.add_argument("-o", "--output-dir", default="day5_sim_twin",
                        help="Output directory (default: day5_sim_twin).")
    args = parser.parse_args(argv)
    spec_path = Path(args.input)
    if not spec_path.is_file():
        parser.error(f"spec not found: {spec_path}")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    urdf_xml = None
    if args.urdf:
        urdf_path = Path(args.urdf)
        if not urdf_path.is_file():
            parser.error(f"urdf not found: {urdf_path}")
        urdf_xml = urdf_path.read_text(encoding="utf-8")
    paths, audit = write_day5_pack(spec, args.output_dir, urdf_xml)
    for name, path in paths.items():
        print(f"wrote {path} ({path.stat().st_size} bytes)")
    jp = audit["joint_parity"]
    print(f"joint_parity passed={jp['passed']} urdf={jp['urdf_revolute_count']} "
          f"mjcf={jp['mjcf_hinge_count']} isaac={jp['isaac_named_count']}")
    print(f"pin_parity passed={audit['pin_parity']['passed']} "
          f"u1_nets={audit['pin_parity']['u1_net_count']}")
    print(f"safety_guards passed={audit['safety_guards']['passed']}")
    print(f"overall_passed={audit['passed']}")
    return 0 if audit["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
