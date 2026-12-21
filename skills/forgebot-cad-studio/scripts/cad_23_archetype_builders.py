"""Step 2.3b: Zero-Gap Advanced Industrial Parametric Assembly Builders (ForgeBot-OS v9.5).
Includes 4 sculpted non-boxy archetypes with full PBR metallic/roughness materials:
  1. build_cobot_arm_spec  - 6-DOF SolidWorks-matched Collaborative Industrial Robotic Arm
  2. build_rover_spec      - Tactical 4WD Autonomous Mobile Rover (beveled_hull, treaded_wheel, coil_spring, exo-cage, heatsink)
  3. build_humanoid_spec   - Bipedal Industrial Humanoid (sculpted torso, harmonic-drive orange joints, articulated limbs)
  4. build_multirotor_spec - Carbon-Fiber Industrial Hexacopter/Quadcopter (airfoil props, zero-gap skids)
"""
import math


def build_multirotor_spec(name="HexaForge-680 Pro", num_arms=6, wheelbase_mm=680.0, prop_diam_mm=280.0, skid_height_mm=155.0):
    CHARCOAL = [0.22, 0.24, 0.28]
    DARK_ANOD = [0.10, 0.11, 0.13]
    ORANGE = [0.95, 0.36, 0.09]
    CYAN = [0.10, 0.62, 0.92]
    RED_BAT = [0.82, 0.14, 0.14]
    PBR_CARBON = {"metallic": 0.45, "roughness": 0.28}
    PBR_ALU = {"metallic": 0.78, "roughness": 0.24}
    PBR_ORANGE = {"metallic": 0.86, "roughness": 0.18}
    PBR_GLASS = {"metallic": 0.15, "roughness": 0.12}

    r_hub = max(85.0, wheelbase_mm * 0.155)
    r_arm_end = wheelbase_mm / 2.0
    z_bot = skid_height_mm
    z_top = z_bot + 38.0
    z_mid = (z_bot + z_top) / 2.0

    parts = [
        {"id": "center_plate_bot", "shape": "octagonal_plate", "dims": [r_hub * 2.0, 4.5], "pos": [0, 0, z_bot], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_CARBON, "style": "chassis", "mass_kg": 0.16},
        {"id": "center_plate_top", "shape": "octagonal_plate", "dims": [r_hub * 1.92, 4.5], "pos": [0, 0, z_top], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_CARBON, "style": "chassis", "mass_kg": 0.15},
        {"id": "avionic_stack_fc", "shape": "beveled_hull", "dims": [82, 82, 32], "pos": [0, 0, z_mid], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_ALU, "style": "pcb", "mass_kg": 0.14},
        {"id": "canopy_dome", "shape": "beveled_hull", "dims": [r_hub * 1.38, r_hub * 1.38, 30.0], "pos": [0, 0, z_top + 16.0], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_ALU, "style": "sensor", "mass_kg": 0.09},
        {"id": "battery_6s_pack", "shape": "beveled_hull", "dims": [138, 70, 48], "pos": [0, 0, z_bot - 25.0], "rot": [0, 0, 0], "color": RED_BAT, "pbr": PBR_ALU, "style": "battery", "mass_kg": 0.88},
        {"id": "gimbal_bracket", "shape": "strut_link", "p1": [r_hub * 0.65, 0, z_bot], "p2": [r_hub * 1.05, 0, z_bot - 36], "radius_mm": 6.0, "color": CHARCOAL, "pbr": PBR_ALU, "style": "chassis", "mass_kg": 0.04},
        {"id": "camera_gimbal", "shape": "beveled_hull", "dims": [48, 44, 40], "pos": [r_hub * 1.08, 0, z_bot - 42], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_ALU, "style": "sensor", "mass_kg": 0.18, "movable": True},
        {"id": "gps_mast_pole", "shape": "strut_link", "p1": [-28, 0, z_top + 28], "p2": [-28, 0, z_top + 108], "radius_mm": 4.0, "color": DARK_ANOD, "pbr": PBR_CARBON, "style": "chassis", "mass_kg": 0.02},
        {"id": "gps_m10_puck", "shape": "cylinder", "dims": [44, 14], "pos": [-28, 0, z_top + 114], "rot": [0, 0, 0], "color": CYAN, "pbr": PBR_GLASS, "style": "sensor", "mass_kg": 0.04},
    ]

    for i in range(num_arms):
        ang_deg = i * (360.0 / num_arms) + (30.0 if num_arms == 6 else 45.0)
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        cx, cy = (r_hub * 0.82) * ca, (r_hub * 0.82) * sa
        parts.append({"id": f"arm_clamp_{i+1}", "shape": "box", "dims": [32, 26, 36], "pos": [round(cx, 2), round(cy, 2), z_mid], "rot": [0, 0, round(ang_deg, 1)], "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.03})
        p_start = [round(r_hub * 0.65 * ca, 2), round(r_hub * 0.65 * sa, 2), z_mid]
        p_end = [round(r_arm_end * ca, 2), round(r_arm_end * sa, 2), z_mid]
        parts.append({"id": f"arm_boom_{i+1}", "shape": "strut_link", "p1": p_start, "p2": p_end, "radius_mm": 10.0, "color": DARK_ANOD, "pbr": PBR_CARBON, "style": "chassis", "mass_kg": 0.07})
        parts.append({"id": f"motor_mount_{i+1}", "shape": "cylinder", "dims": [42, 12], "pos": [p_end[0], p_end[1], z_mid + 6.0], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_ALU, "style": "chassis", "mass_kg": 0.03})
        parts.append({"id": f"motor_bell_{i+1}", "shape": "motor_bell", "dims": [40, 28], "pos": [p_end[0], p_end[1], z_mid + 24.0], "rot": [0, 0, 0], "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.11})
        parts.append({"id": f"propeller_{i+1}", "shape": "propeller", "dims": [prop_diam_mm, 24, 14], "blades": 2, "pos": [p_end[0], p_end[1], z_mid + 42.0], "rot": [0, 0, round(ang_deg + 25, 1)], "color": CHARCOAL, "pbr": PBR_CARBON, "style": "sensor", "mass_kg": 0.025, "movable": True})

    skid_y = r_hub * 1.25
    skid_half_len = r_hub * 1.45
    z_skid = 10.0
    for side, sy in [("left", skid_y), ("right", -skid_y)]:
        parts.append({"id": f"landing_skid_{side}", "shape": "strut_link", "p1": [-skid_half_len, sy, z_skid], "p2": [skid_half_len, sy, z_skid], "radius_mm": 8.0, "color": DARK_ANOD, "pbr": PBR_CARBON, "style": "wheel", "mass_kg": 0.06})
        for tag, sx_top, sx_bot in [("front", r_hub * 0.45, skid_half_len * 0.62), ("rear", -r_hub * 0.45, -skid_half_len * 0.62)]:
            parts.append({"id": f"landing_strut_{side}_{tag}", "shape": "strut_link", "p1": [sx_top, sy * 0.55, z_bot], "p2": [sx_bot, sy, z_skid], "radius_mm": 7.0, "color": CHARCOAL, "pbr": PBR_ALU, "style": "chassis", "mass_kg": 0.04})
        for tip, sx in [("front", skid_half_len), ("rear", -skid_half_len)]:
            parts.append({"id": f"skid_cap_{side}_{tip}", "shape": "cylinder", "dims": [20, 18], "pos": [sx, sy, z_skid], "rot": [0, 90, 0], "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.01})

    return {"name": name, "archetype": "multirotor", "parts": parts}


def build_cobot_arm_spec(name="ForgeCobot-6X Pro", j1_deg=0.0, j2_deg=-22.0, j3_deg=96.0):
    """SolidWorks-reference-matched 6-DOF Collaborative Industrial Robotic Arm (v9.5):
    - Brushed-steel folded sheet-metal pallet base with forklift cutouts & real drilled M10 holes
    - Bolted pedestal turret flange with 8x M8 chrome screws + glossy black anodized column
    - Open industrial reach silhouette + 2.5 mm burnt-orange anodized bearing seam rings + proud white hex emblems
    - Sculpted 8-cup vacuum gripper + brass coupler + sleek pneumatic air-line with brass fittings
    - External industrial control box with brushed-steel lid, CNC side cooling heatsink fins, E-Stop + blue reset + green LED
    - Twin S-curve spline umbilical cables routed 100% ABOVE the pallet top deck (z >= 46 mm, zero clipping!) with 4 chrome glands
    """
    CHARCOAL = [0.27, 0.29, 0.33]
    DARK_ANOD = [0.11, 0.12, 0.14]
    BRUSHED_STEEL = [0.64, 0.67, 0.71]
    CHROME = [0.80, 0.83, 0.87]
    ORANGE = [0.95, 0.36, 0.09]
    BRASS = [0.88, 0.68, 0.18]
    WHITE = [0.94, 0.96, 0.98]
    RUBBER = [0.09, 0.10, 0.12]
    ESTOP_RED = [0.90, 0.14, 0.14]
    ESTOP_YEL = [0.96, 0.80, 0.10]
    BTN_BLUE = [0.12, 0.46, 0.94]
    LED_GREEN = [0.14, 0.88, 0.36]

    PBR_SATIN_ALU = {"metallic": 0.74, "roughness": 0.25}
    PBR_GLOSS_BLK = {"metallic": 0.55, "roughness": 0.18}
    PBR_STEEL = {"metallic": 0.88, "roughness": 0.22}
    PBR_CHROME = {"metallic": 0.94, "roughness": 0.14}
    PBR_ORANGE = {"metallic": 0.86, "roughness": 0.18}
    PBR_BRASS = {"metallic": 0.92, "roughness": 0.18}
    PBR_SILICONE = {"metallic": 0.04, "roughness": 0.48}
    PBR_RUBBER = {"metallic": 0.08, "roughness": 0.56}
    PBR_GLOSS_BTN = {"metallic": 0.10, "roughness": 0.20}

    a1 = math.radians(j1_deg)
    ca1, sa1 = math.cos(a1), math.sin(a1)

    def _rot_z(pt):
        return [round(pt[0] * ca1 - pt[1] * sa1, 2), round(pt[0] * sa1 + pt[1] * ca1, 2), round(pt[2], 2)]

    L_upper = 385.0
    L_fore = 340.0
    z_base_top = 42.0
    z_pedestal = 235.0
    z_sh = z_pedestal + 76.0

    th2 = math.radians(j2_deg)
    y_upper = -66.0
    p_sh_arm = (0.0, y_upper, z_sh)
    p_el_arm = (p_sh_arm[0] + L_upper * math.sin(th2), y_upper, p_sh_arm[2] + L_upper * math.cos(th2))

    th3 = math.radians(j2_deg + j3_deg)
    y_fore = 0.0
    p_el_fore = (p_el_arm[0], y_fore, p_el_arm[2])
    p_wr = (p_el_fore[0] + L_fore * math.sin(th3), y_fore, p_el_fore[2] + L_fore * math.cos(th3))

    p_wr_side = (p_wr[0], y_fore - 58.0, p_wr[2])
    p_tool = (p_wr_side[0], p_wr_side[1], p_wr_side[2] - 96.0)

    parts = [
        {"id": "pallet_base_plate", "shape": "flanged_base", "dims": [350, 350, 42], "pos": [0, 0, 21], "rot": [0, 0, 0], "color": BRUSHED_STEEL, "pbr": PBR_STEEL, "style": "chassis", "mass_kg": 7.8},
        {"id": "base_mount_flange", "shape": "cylinder", "dims": [172, 14], "pos": [0, 0, z_base_top + 6], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 1.1},
        {"id": "pedestal_column", "shape": "tapered_tube", "p1": [0, 0, z_base_top + 10], "p2": [0, 0, z_pedestal], "r1": 66, "r2": 58, "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 3.4},
        {"id": "j1_orange_ring", "shape": "accent_ring", "p1": [0, 0, z_pedestal - 1.5], "p2": [0, 0, z_pedestal + 1.5], "r1": 59.5, "r2": 59.5, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.05},

        {"id": "j1_waist_turret", "shape": "tapered_tube", "p1": _rot_z((0, 0, z_pedestal + 1.5)), "p2": _rot_z((0, 0, z_sh + 42)), "r1": 57, "r2": 53, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "torso", "mass_kg": 2.4},
        {"id": "j1_top_cap", "shape": "cylinder", "dims": [98, 8], "pos": _rot_z((0, 0, z_sh + 45)), "rot": [0, 0, j1_deg], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 0.2},
        {"id": "j1_hex_emblem", "shape": "hex_plate", "dims": [42, 3.0], "pos": _rot_z((0, 0, z_sh + 50.0)), "rot": [0, 0, j1_deg], "color": WHITE, "pbr": PBR_SILICONE, "style": "sensor", "mass_kg": 0.01},
        {"id": "j2_shoulder_drum", "shape": "tapered_tube", "p1": _rot_z((0, 14, z_sh)), "p2": _rot_z((0, y_upper - 42, z_sh)), "r1": 52, "r2": 48, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "motor", "mass_kg": 1.9},
        {"id": "j2_orange_ring", "shape": "accent_ring", "p1": _rot_z((0, -35.5, z_sh)), "p2": _rot_z((0, -38.5, z_sh)), "r1": 50.8, "r2": 50.8, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.05},

        {"id": "upper_arm_link", "shape": "tapered_tube", "p1": _rot_z(p_sh_arm), "p2": _rot_z(p_el_arm), "r1": 44, "r2": 38, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "limb", "mass_kg": 2.6, "movable": True},
        {"id": "j3_elbow_drum", "shape": "tapered_tube", "p1": _rot_z((p_el_arm[0], y_upper - 38, p_el_arm[2])), "p2": _rot_z((p_el_fore[0], y_fore + 38, p_el_fore[2])), "r1": 42, "r2": 40, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "motor", "mass_kg": 1.6, "movable": True},
        {"id": "j3_orange_ring", "shape": "accent_ring", "p1": _rot_z((p_el_arm[0], -28.5, p_el_arm[2])), "p2": _rot_z((p_el_arm[0], -31.5, p_el_arm[2])), "r1": 42.0, "r2": 42.0, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.04, "movable": True},
        {"id": "j3_end_cap", "shape": "tapered_tube", "p1": _rot_z((p_el_fore[0], y_fore + 37, p_el_fore[2])), "p2": _rot_z((p_el_fore[0], y_fore + 44, p_el_fore[2])), "r1": 38, "r2": 32, "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 0.15, "movable": True},
        {"id": "j3_hex_emblem", "shape": "tapered_tube", "p1": _rot_z((p_el_fore[0], y_fore + 43.5, p_el_fore[2])), "p2": _rot_z((p_el_fore[0], y_fore + 46.5, p_el_fore[2])), "r1": 15, "r2": 15, "color": WHITE, "pbr": PBR_SILICONE, "style": "sensor", "mass_kg": 0.01, "movable": True},

        {"id": "forearm_link", "shape": "tapered_tube", "p1": _rot_z(p_el_fore), "p2": _rot_z(p_wr), "r1": 34, "r2": 29, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "limb", "mass_kg": 1.9, "movable": True},
        {"id": "j4_wrist_drum", "shape": "tapered_tube", "p1": _rot_z((p_wr[0], y_fore + 26, p_wr[2])), "p2": _rot_z((p_wr_side[0], p_wr_side[1] - 26, p_wr_side[2])), "r1": 31, "r2": 30, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "motor", "mass_kg": 0.9, "movable": True},
        {"id": "j4_orange_ring", "shape": "accent_ring", "p1": _rot_z((p_wr[0], -25.5, p_wr[2])), "p2": _rot_z((p_wr[0], -28.0, p_wr[2])), "r1": 31.8, "r2": 31.8, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.03, "movable": True},
        {"id": "j5_wrist_drop", "shape": "tapered_tube", "p1": _rot_z((p_wr_side[0], p_wr_side[1], p_wr_side[2] + 31.0)), "p2": _rot_z(p_tool), "r1": 30, "r2": 28, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "motor", "mass_kg": 0.8, "movable": True},
        {"id": "j5_top_emblem", "shape": "hex_plate", "dims": [26, 2.5], "pos": _rot_z((p_wr_side[0], p_wr_side[1], p_wr_side[2] + 32.5)), "rot": [0, 0, j1_deg], "color": WHITE, "pbr": PBR_SILICONE, "style": "sensor", "mass_kg": 0.01, "movable": True},
        {"id": "j6_orange_ring", "shape": "accent_ring", "p1": _rot_z((p_tool[0], p_tool[1], p_tool[2] + 15)), "p2": _rot_z((p_tool[0], p_tool[1], p_tool[2] + 12.5)), "r1": 29.5, "r2": 29.5, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.03, "movable": True},
        {"id": "j6_brass_flange", "shape": "cylinder", "dims": [46, 14], "pos": _rot_z((p_tool[0], p_tool[1], p_tool[2] - 4)), "rot": [0, 0, j1_deg], "color": BRASS, "pbr": PBR_BRASS, "style": "motor", "mass_kg": 0.25, "movable": True},

        {"id": "vacuum_housing_top", "shape": "beveled_hull", "dims": [136, 76, 18], "pos": _rot_z((p_tool[0], p_tool[1], p_tool[2] - 18)), "rot": [0, 0, j1_deg], "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.45, "movable": True},
        {"id": "vacuum_manifold_frame", "shape": "box", "dims": [196, 114, 10], "pos": _rot_z((p_tool[0], p_tool[1], p_tool[2] - 28)), "rot": [0, 0, j1_deg], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 0.40, "movable": True},
        {"id": "wrist_air_fitting", "shape": "tapered_tube", "p1": _rot_z((p_wr_side[0], p_wr_side[1] - 25, p_wr_side[2] - 34)), "p2": _rot_z((p_wr_side[0], p_wr_side[1] - 35, p_wr_side[2] - 34)), "r1": 5.5, "r2": 4.2, "color": BRASS, "pbr": PBR_BRASS, "style": "motor", "mass_kg": 0.02, "movable": True},
        {"id": "manifold_air_fitting", "shape": "cylinder", "dims": [10, 8], "pos": _rot_z((p_tool[0] + 52, p_tool[1] - 22, p_tool[2] - 7)), "rot": [0, 0, j1_deg], "color": BRASS, "pbr": PBR_BRASS, "style": "motor", "mass_kg": 0.02, "movable": True},
        {"id": "pneumatic_airline_hose", "shape": "spline_cable", "radius_mm": 2.6, "color": RUBBER, "pbr": PBR_RUBBER, "style": "chassis", "mass_kg": 0.02, "movable": True, "points": [
            _rot_z((p_wr_side[0], p_wr_side[1] - 33, p_wr_side[2] - 34)),
            _rot_z((p_wr_side[0] + 24, p_wr_side[1] - 52, p_wr_side[2] - 48)),
            _rot_z((p_tool[0] + 52, p_tool[1] - 40, p_tool[2] + 12)),
            _rot_z((p_tool[0] + 52, p_tool[1] - 22, p_tool[2] - 8)),
        ]},

        {"id": "ctrl_cabinet_body", "shape": "box", "dims": [215, 180, 112], "pos": [-235, 255, 76], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 5.2},
        {"id": "ctrl_cabinet_heatsink", "shape": "finned_heatsink", "dims": [135, 68, 12], "pos": [-235, 349, 76], "rot": [90, 0, 0], "fins": 10, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.4},
        {"id": "ctrl_cabinet_lid", "shape": "box", "dims": [212, 177, 10], "pos": [-235, 255, 134], "rot": [0, 0, 0], "color": BRUSHED_STEEL, "pbr": PBR_STEEL, "style": "chassis", "mass_kg": 0.6},
        {"id": "ctrl_cabinet_base_rail", "shape": "box", "dims": [210, 174, 12], "pos": [-235, 255, 10], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.8},
        {"id": "ctrl_estop_bezel", "shape": "cylinder", "dims": [24, 5], "pos": [-175, 270, 141], "rot": [0, 0, 0], "color": ESTOP_YEL, "pbr": PBR_GLOSS_BTN, "style": "motor", "mass_kg": 0.03},
        {"id": "ctrl_estop_button", "shape": "cylinder", "dims": [18, 11], "pos": [-175, 270, 147], "rot": [0, 0, 0], "color": ESTOP_RED, "pbr": PBR_GLOSS_BTN, "style": "battery", "mass_kg": 0.04},
        {"id": "ctrl_reset_blue", "shape": "cylinder", "dims": [14, 7], "pos": [-198, 270, 142], "rot": [0, 0, 0], "color": BTN_BLUE, "pbr": PBR_GLOSS_BTN, "style": "sensor", "mass_kg": 0.02},
        {"id": "ctrl_status_led", "shape": "cylinder", "dims": [7, 4], "pos": [-222, 270, 140.5], "rot": [0, 0, 0], "color": LED_GREEN, "pbr": PBR_GLOSS_BTN, "style": "pcb", "mass_kg": 0.01},
        {"id": "ctrl_hex_emblem", "shape": "hex_plate", "dims": [32, 2.5], "pos": [-235, 232, 140.5], "rot": [0, 0, 0], "color": WHITE, "pbr": PBR_SILICONE, "style": "sensor", "mass_kg": 0.01},

        {"id": "pedestal_gland_1", "shape": "tapered_tube", "p1": [-22, 56, 76], "p2": [-30, 70, 72], "r1": 8.0, "r2": 6.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.03},
        {"id": "pedestal_gland_2", "shape": "tapered_tube", "p1": [-4, 60, 74], "p2": [-10, 74, 70], "r1": 7.0, "r2": 5.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.02},
        {"id": "ctrl_gland_1", "shape": "tapered_tube", "p1": [-128, 222, 68], "p2": [-116, 218, 66], "r1": 8.0, "r2": 6.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.03},
        {"id": "ctrl_gland_2", "shape": "tapered_tube", "p1": [-128, 242, 68], "p2": [-116, 238, 66], "r1": 7.0, "r2": 5.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.02},
        {"id": "umbilical_power_cable", "shape": "spline_cable", "radius_mm": 4.8, "color": RUBBER, "pbr": PBR_RUBBER, "style": "chassis", "mass_kg": 0.18, "points": [
            [-28, 68, 73], [-46, 98, 56], [-74, 128, 51], [-98, 156, 54], [-112, 188, 60], [-120, 220, 67],
        ]},
        {"id": "umbilical_signal_cable", "shape": "spline_cable", "radius_mm": 3.8, "color": CHARCOAL, "pbr": PBR_RUBBER, "style": "chassis", "mass_kg": 0.12, "points": [
            [-9, 72, 71], [-28, 108, 54], [-58, 142, 50], [-86, 174, 53], [-108, 208, 60], [-120, 240, 67],
        ]},
    ]

    for bi in range(8):
        ba = math.radians(bi * 45.0 + 22.5)
        parts.append({"id": f"flange_bolt_{bi+1}", "shape": "cylinder", "dims": [10, 7], "pos": [round(76.0 * math.cos(ba), 2), round(76.0 * math.sin(ba), 2), z_base_top + 14.0], "rot": [0, 0, 0], "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.02})

    cup_idx = 1
    for dx in (-72.0, -24.0, 24.0, 72.0):
        for dy in (-38.0, 38.0):
            parts.append({"id": f"suction_cup_{cup_idx}", "shape": "suction_cup", "dims": [26, 18], "pos": _rot_z((p_tool[0] + dx, p_tool[1] + dy, p_tool[2] - 40)), "rot": [0, 0, j1_deg], "color": WHITE, "pbr": PBR_SILICONE, "style": "sensor", "mass_kg": 0.02, "movable": True})
            cup_idx += 1

    for fi, (fx, fy) in enumerate([(-320, 180), (-150, 180), (-320, 330), (-150, 330)], 1):
        parts.append({"id": f"ctrl_foot_{fi}", "shape": "cylinder", "dims": [22, 18], "pos": [fx, fy, 12], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.05})

    return {"name": name, "archetype": "cobot_arm", "fk_params": {"j1_deg": j1_deg, "j2_deg": j2_deg, "j3_deg": j3_deg}, "parts": parts}


def build_rover_spec(name="ForgeRover-X9 Tactical AMR", wheel_diam_mm=164.0, track_mm=410.0, wheelbase_mm=360.0):
    """Advanced Non-Boxy Tactical 4WD Autonomous Mobile Rover (ForgeBot-OS v9.5):
    - Sculpted beveled_hull armored aerodynamic body (NOT a plain box!) + brushed-steel top armor deck
    - Tubular chrome exo-roll-cage arching cleanly over the compute & sensor bay
    - 4x rugged knobby treaded_wheel (16 rubber tread lugs each) + machined chrome rims + orange center-lock hubs
    - 4x independent double-wishbone suspension + multi-coil anodized orange coil_spring shocks
    - CNC finned_heatsink radiator core + 360-deg spinning LiDAR turret + dual-lens stereo RGB-D visor + twin spline cables
    """
    CHARCOAL = [0.24, 0.26, 0.30]
    DARK_ANOD = [0.10, 0.11, 0.13]
    BRUSHED_STEEL = [0.64, 0.67, 0.71]
    CHROME = [0.82, 0.85, 0.89]
    ORANGE = [0.95, 0.36, 0.09]
    RUBBER = [0.09, 0.10, 0.11]
    GLASS_CYAN = [0.08, 0.58, 0.88]
    ESTOP_RED = [0.90, 0.14, 0.14]
    ESTOP_YEL = [0.96, 0.80, 0.10]
    LED_GREEN = [0.14, 0.88, 0.36]
    WHITE = [0.94, 0.96, 0.98]

    PBR_SATIN_ALU = {"metallic": 0.76, "roughness": 0.25}
    PBR_GLOSS_BLK = {"metallic": 0.58, "roughness": 0.18}
    PBR_STEEL = {"metallic": 0.88, "roughness": 0.22}
    PBR_CHROME = {"metallic": 0.95, "roughness": 0.12}
    PBR_ORANGE = {"metallic": 0.86, "roughness": 0.18}
    PBR_RUBBER = {"metallic": 0.06, "roughness": 0.66}
    PBR_GLASS = {"metallic": 0.15, "roughness": 0.10}
    PBR_BTN = {"metallic": 0.10, "roughness": 0.20}

    r_wheel = wheel_diam_mm / 2.0
    z_axle = r_wheel
    z_hull = z_axle + 58.0
    hull_h = 98.0
    z_deck = z_hull + hull_h * 0.5 + 4.0
    half_wb = wheelbase_mm / 2.0
    half_tr = track_mm / 2.0
    hull_len = wheelbase_mm + 115.0
    hull_wid = track_mm - 150.0

    parts = [
        # 1. Sculpted Armored Aerodynamic Beveled Hull (Zero plain rectangular boxes!)
        {"id": "armored_chassis_hull", "shape": "beveled_hull", "dims": [hull_len, hull_wid, hull_h], "pos": [0, 0, z_hull], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 4.8},
        {"id": "top_armor_deck", "shape": "beveled_hull", "dims": [hull_len * 0.84, hull_wid * 0.92, 14], "pos": [0, 0, z_deck], "rot": [0, 0, 0], "color": BRUSHED_STEEL, "pbr": PBR_STEEL, "style": "chassis", "mass_kg": 1.4},
        {"id": "front_bash_bumper", "shape": "beveled_hull", "dims": [32, hull_wid * 0.96, 36], "pos": [hull_len * 0.5 + 8, 0, z_hull - 10], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 0.8},
        {"id": "rear_diffuser_bumper", "shape": "beveled_hull", "dims": [28, hull_wid * 0.92, 36], "pos": [-hull_len * 0.5 - 6, 0, z_hull - 10], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 0.7},
        {"id": "front_led_lightbar", "shape": "box", "dims": [8, 124, 10], "pos": [hull_len * 0.5 + 24, 0, z_hull - 8], "rot": [0, 0, 0], "color": WHITE, "pbr": PBR_GLASS, "style": "sensor", "mass_kg": 0.08},
        {"id": "front_stereo_pod", "shape": "beveled_hull", "dims": [38, 138, 32], "pos": [hull_len * 0.42, 0, z_deck + 20], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "sensor", "mass_kg": 0.25},
        {"id": "front_stereo_visor", "shape": "box", "dims": [8, 114, 16], "pos": [hull_len * 0.42 + 18, 0, z_deck + 20], "rot": [0, 0, 0], "color": GLASS_CYAN, "pbr": PBR_GLASS, "style": "sensor", "mass_kg": 0.04},

        # 2. 360-deg Spinning LiDAR Turret + Orange Anodized Collar + Cyan Optical Band
        {"id": "lidar_mast_base", "shape": "cylinder", "dims": [88, 14], "pos": [62, 0, z_deck + 10], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "chassis", "mass_kg": 0.25},
        {"id": "lidar_mast_column", "shape": "tapered_tube", "p1": [62, 0, z_deck + 14], "p2": [62, 0, z_deck + 122], "r1": 30, "r2": 24, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.45},
        {"id": "lidar_orange_ring", "shape": "accent_ring", "p1": [62, 0, z_deck + 121], "p2": [62, 0, z_deck + 125], "r1": 40, "r2": 40, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.04},
        {"id": "lidar_turret_body", "shape": "cylinder", "dims": [82, 46], "pos": [62, 0, z_deck + 146], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "sensor", "mass_kg": 0.55, "movable": True},
        {"id": "lidar_optical_band", "shape": "accent_ring", "p1": [62, 0, z_deck + 136], "p2": [62, 0, z_deck + 154], "r1": 42.2, "r2": 42.2, "color": GLASS_CYAN, "pbr": PBR_GLASS, "style": "sensor", "mass_kg": 0.06, "movable": True},
        {"id": "lidar_top_cap", "shape": "cylinder", "dims": [78, 8], "pos": [62, 0, z_deck + 170], "rot": [0, 0, 0], "color": BRUSHED_STEEL, "pbr": PBR_STEEL, "style": "chassis", "mass_kg": 0.12, "movable": True},

        # 3. Rear AI Compute Core with CNC Finned Heatsink + E-Stop + Twin Curved Cables
        {"id": "compute_enclosure", "shape": "beveled_hull", "dims": [154, 178, 60], "pos": [-95, 0, z_deck + 34], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "pcb", "mass_kg": 1.3},
        {"id": "compute_cnc_heatsink", "shape": "finned_heatsink", "dims": [110, 128, 16], "pos": [-95, 0, z_deck + 68], "rot": [0, 0, 0], "fins": 9, "color": BRUSHED_STEEL, "pbr": PBR_STEEL, "style": "chassis", "mass_kg": 0.45},
        {"id": "rover_estop_bezel", "shape": "cylinder", "dims": [26, 6], "pos": [-150, 46, z_deck + 66], "rot": [0, 0, 0], "color": ESTOP_YEL, "pbr": PBR_BTN, "style": "motor", "mass_kg": 0.03},
        {"id": "rover_estop_btn", "shape": "cylinder", "dims": [20, 12], "pos": [-150, 46, z_deck + 73], "rot": [0, 0, 0], "color": ESTOP_RED, "pbr": PBR_BTN, "style": "battery", "mass_kg": 0.04},
        {"id": "rover_status_led", "shape": "cylinder", "dims": [9, 5], "pos": [-150, 14, z_deck + 66], "rot": [0, 0, 0], "color": LED_GREEN, "pbr": PBR_BTN, "style": "pcb", "mass_kg": 0.01},
        {"id": "lidar_gland_1", "shape": "tapered_tube", "p1": [40, 12, z_deck + 32], "p2": [28, 14, z_deck + 32], "r1": 7.0, "r2": 5.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.02},
        {"id": "compute_gland_1", "shape": "tapered_tube", "p1": [-20, 18, z_deck + 34], "p2": [-8, 18, z_deck + 34], "r1": 7.0, "r2": 5.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.02},
        {"id": "lidar_power_cable", "shape": "spline_cable", "radius_mm": 3.8, "color": RUBBER, "pbr": PBR_RUBBER, "style": "chassis", "mass_kg": 0.06, "points": [[-10, 18, z_deck + 34], [2, 26, z_deck + 24], [16, 22, z_deck + 22], [30, 14, z_deck + 32]]},
        {"id": "lidar_data_cable", "shape": "spline_cable", "radius_mm": 3.0, "color": CHARCOAL, "pbr": PBR_RUBBER, "style": "chassis", "mass_kg": 0.04, "points": [[-10, -18, z_deck + 34], [4, -26, z_deck + 24], [18, -20, z_deck + 22], [36, -12, z_deck + 32]]},
    ]

    # 4. Tubular Chrome Exo-Roll-Cage Arching Over the Payload Bay (Zero-Gap Point-to-Point!)
    y_cage = hull_wid * 0.43
    z_cage_top = z_deck + 96.0
    for side, sy in [("left", 1.0), ("right", -1.0)]:
        yc = sy * y_cage
        parts.append({"id": f"exo_post_rear_{side}", "shape": "strut_link", "p1": [-178, yc, z_deck + 2], "p2": [-152, yc * 0.90, z_cage_top], "radius_mm": 6.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.10})
        parts.append({"id": f"exo_post_front_{side}", "shape": "strut_link", "p1": [146, yc, z_deck + 2], "p2": [116, yc * 0.90, z_cage_top], "radius_mm": 6.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.10})
        parts.append({"id": f"exo_rail_top_{side}", "shape": "strut_link", "p1": [-152, yc * 0.90, z_cage_top], "p2": [116, yc * 0.90, z_cage_top], "radius_mm": 6.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.16})
    parts.append({"id": "exo_crossbar_rear", "shape": "strut_link", "p1": [-152, y_cage * 0.90, z_cage_top], "p2": [-152, -y_cage * 0.90, z_cage_top], "radius_mm": 6.5, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.09})

    # 5. 4x Double-Wishbone Suspension + Multi-Coil Orange Shocks + Knobby Treaded Wheels
    wheel_w = 60.0
    for tag, wx, sy in [("fl", half_wb, 1.0), ("fr", half_wb, -1.0), ("rl", -half_wb, 1.0), ("rr", -half_wb, -1.0)]:
        y_body = sy * (hull_wid * 0.44)
        y_hub = sy * (half_tr - wheel_w * 0.5 - 14.0)
        y_wheel = sy * half_tr
        parts.append({"id": f"wishbone_low_{tag}", "shape": "strut_link", "p1": [wx, y_body, z_hull - 28], "p2": [wx, y_hub, z_axle - 10], "radius_mm": 8.5, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.18})
        parts.append({"id": f"wishbone_up_{tag}", "shape": "strut_link", "p1": [wx, y_body, z_hull + 18], "p2": [wx, y_hub, z_axle + 14], "radius_mm": 6.5, "color": CHARCOAL, "pbr": PBR_SATIN_ALU, "style": "chassis", "mass_kg": 0.14})
        parts.append({"id": f"shock_damper_{tag}", "shape": "strut_link", "p1": [wx, y_body + sy * 4, z_deck - 6], "p2": [wx, y_hub - sy * 6, z_axle + 8], "radius_mm": 6.5, "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.12})
        parts.append({"id": f"shock_coil_{tag}", "shape": "coil_spring", "p1": [wx, y_body + sy * 16, z_deck - 18], "p2": [wx, y_hub - sy * 16, z_axle + 26], "r1": 13.0, "coils": 6, "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.10})
        parts.append({"id": f"hub_motor_{tag}", "shape": "tapered_tube", "p1": [wx, y_hub, z_axle], "p2": [wx, y_wheel, z_axle], "r1": 30, "r2": 28, "color": DARK_ANOD, "pbr": PBR_GLOSS_BLK, "style": "motor", "mass_kg": 0.65})
        parts.append({"id": f"wheel_tire_{tag}", "shape": "treaded_wheel", "dims": [wheel_diam_mm, wheel_w], "lugs": 16, "pos": [wx, y_wheel, z_axle], "rot": [90, 0, 0], "color": RUBBER, "pbr": PBR_RUBBER, "style": "wheel", "mass_kg": 0.85, "movable": True})
        parts.append({"id": f"wheel_rim_{tag}", "shape": "cylinder", "dims": [wheel_diam_mm * 0.56, wheel_w + 4], "pos": [wx, y_wheel, z_axle], "rot": [90, 0, 0], "color": CHROME, "pbr": PBR_CHROME, "style": "chassis", "mass_kg": 0.25, "movable": True})
        parts.append({"id": f"wheel_hub_cap_{tag}", "shape": "hex_plate", "dims": [36, wheel_w + 10], "pos": [wx, y_wheel, z_axle], "rot": [90, 0, 0], "color": ORANGE, "pbr": PBR_ORANGE, "style": "motor", "mass_kg": 0.05, "movable": True})

    return {"name": name, "archetype": "rover", "parts": parts}


def build_humanoid_spec(name="ForgeBot-H2 Industrial Humanoid"):
    """Advanced Non-Boxy Sculpted Bipedal Humanoid (ForgeBot-OS v9.5):
    - Armored beveled_hull chest & pelvis + CNC finned_heatsink chest reactor core + curved cyan optical visor head
    - Articulated tapered_tube shoulders, arms, thighs & shins with burnt-orange anodized harmonic-drive rings
    - Wide sculpted beveled_hull stability feet + zero floating parts
    """
    CHARCOAL = [0.24, 0.26, 0.30]
    DARK_ANOD = [0.10, 0.11, 0.13]
    BRUSHED_STEEL = [0.66, 0.69, 0.74]
    ORANGE = [0.95, 0.36, 0.09]
    CYAN = [0.08, 0.64, 0.94]
    PBR_ALU = {"metallic": 0.78, "roughness": 0.24}
    PBR_BLK = {"metallic": 0.55, "roughness": 0.18}
    PBR_STL = {"metallic": 0.88, "roughness": 0.22}
    PBR_ORG = {"metallic": 0.86, "roughness": 0.18}
    PBR_GLS = {"metallic": 0.15, "roughness": 0.10}

    parts = [
        # Torso, Pelvis, Spine, Chest Heatsink & Visor Head
        {"id": "pelvis_core", "shape": "beveled_hull", "dims": [130, 210, 74], "pos": [0, 0, 620], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_BLK, "style": "chassis", "mass_kg": 3.2},
        {"id": "waist_column", "shape": "tapered_tube", "p1": [0, 0, 650], "p2": [0, 0, 735], "r1": 46, "r2": 54, "color": CHARCOAL, "pbr": PBR_ALU, "style": "torso", "mass_kg": 1.6},
        {"id": "waist_orange_ring", "shape": "accent_ring", "p1": [0, 0, 690], "p2": [0, 0, 695], "r1": 53, "r2": 53, "color": ORANGE, "pbr": PBR_ORG, "style": "motor", "mass_kg": 0.05},
        {"id": "chest_armor_hull", "shape": "beveled_hull", "dims": [176, 280, 230], "pos": [0, 0, 845], "rot": [0, 0, 0], "color": BRUSHED_STEEL, "pbr": PBR_STL, "style": "torso", "mass_kg": 6.4},
        {"id": "chest_cnc_heatsink", "shape": "finned_heatsink", "dims": [120, 88, 16], "pos": [90, 0, 855], "rot": [0, 90, 0], "fins": 8, "color": DARK_ANOD, "pbr": PBR_BLK, "style": "chassis", "mass_kg": 0.4},
        {"id": "neck_actuator", "shape": "tapered_tube", "p1": [0, 0, 955], "p2": [0, 0, 1018], "r1": 34, "r2": 28, "color": DARK_ANOD, "pbr": PBR_BLK, "style": "motor", "mass_kg": 0.6},
        {"id": "neck_orange_ring", "shape": "accent_ring", "p1": [0, 0, 985], "p2": [0, 0, 989], "r1": 33, "r2": 33, "color": ORANGE, "pbr": PBR_ORG, "style": "motor", "mass_kg": 0.03},
        {"id": "head_visor_hull", "shape": "beveled_hull", "dims": [142, 132, 118], "pos": [8, 0, 1072], "rot": [0, 0, 0], "color": CHARCOAL, "pbr": PBR_ALU, "style": "head", "mass_kg": 1.2, "movable": True},
        {"id": "head_optical_visor", "shape": "box", "dims": [10, 104, 38], "pos": [78, 0, 1078], "rot": [0, 0, 0], "color": CYAN, "pbr": PBR_GLS, "style": "sensor", "mass_kg": 0.08, "movable": True},
    ]

    # Articulated Left & Right Arms + Legs (100% point-to-point zero gap!)
    for side, sy in [("left", 1.0), ("right", -1.0)]:
        # Arm chain: Shoulder -> Upper Arm -> Elbow -> Forearm -> Hand
        y_sh = sy * 172.0
        parts.append({"id": f"shoulder_drum_{side}", "shape": "tapered_tube", "p1": [0, sy * 125, 905], "p2": [0, sy * 200, 905], "r1": 42, "r2": 38, "color": CHARCOAL, "pbr": PBR_ALU, "style": "motor", "mass_kg": 1.1})
        parts.append({"id": f"shoulder_ring_{side}", "shape": "accent_ring", "p1": [0, sy * 165, 905], "p2": [0, sy * 169, 905], "r1": 43, "r2": 43, "color": ORANGE, "pbr": PBR_ORG, "style": "motor", "mass_kg": 0.04})
        parts.append({"id": f"upper_arm_{side}", "shape": "tapered_tube", "p1": [0, y_sh, 905], "p2": [28, sy * 188, 695], "r1": 34, "r2": 28, "color": BRUSHED_STEEL, "pbr": PBR_STL, "style": "limb", "mass_kg": 1.4, "movable": True})
        parts.append({"id": f"elbow_drum_{side}", "shape": "tapered_tube", "p1": [28, sy * 160, 695], "p2": [28, sy * 214, 695], "r1": 30, "r2": 30, "color": DARK_ANOD, "pbr": PBR_BLK, "style": "motor", "mass_kg": 0.7, "movable": True})
        parts.append({"id": f"elbow_ring_{side}", "shape": "accent_ring", "p1": [28, sy * 186, 695], "p2": [28, sy * 190, 695], "r1": 32, "r2": 32, "color": ORANGE, "pbr": PBR_ORG, "style": "motor", "mass_kg": 0.03, "movable": True})
        parts.append({"id": f"forearm_{side}", "shape": "tapered_tube", "p1": [28, sy * 188, 695], "p2": [74, sy * 186, 515], "r1": 27, "r2": 21, "color": CHARCOAL, "pbr": PBR_ALU, "style": "limb", "mass_kg": 1.0, "movable": True})
        parts.append({"id": f"hand_gripper_{side}", "shape": "beveled_hull", "dims": [48, 36, 64], "pos": [78, sy * 186, 480], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_BLK, "style": "chassis", "mass_kg": 0.35, "movable": True})

        # Leg chain: Hip -> Thigh -> Knee -> Shin -> Ankle -> Foot
        y_hip = sy * 84.0
        parts.append({"id": f"hip_drum_{side}", "shape": "tapered_tube", "p1": [0, sy * 48, 595], "p2": [0, sy * 116, 595], "r1": 44, "r2": 40, "color": CHARCOAL, "pbr": PBR_ALU, "style": "motor", "mass_kg": 1.5})
        parts.append({"id": f"hip_ring_{side}", "shape": "accent_ring", "p1": [0, sy * 84, 595], "p2": [0, sy * 88, 595], "r1": 44, "r2": 44, "color": ORANGE, "pbr": PBR_ORG, "style": "motor", "mass_kg": 0.04})
        parts.append({"id": f"thigh_{side}", "shape": "tapered_tube", "p1": [0, y_hip, 595], "p2": [14, y_hip, 330], "r1": 44, "r2": 35, "color": BRUSHED_STEEL, "pbr": PBR_STL, "style": "limb", "mass_kg": 2.4})
        parts.append({"id": f"knee_drum_{side}", "shape": "tapered_tube", "p1": [14, y_hip - 34, 330], "p2": [14, y_hip + 34, 330], "r1": 36, "r2": 36, "color": DARK_ANOD, "pbr": PBR_BLK, "style": "motor", "mass_kg": 1.0})
        parts.append({"id": f"knee_ring_{side}", "shape": "accent_ring", "p1": [14, y_hip - 2, 330], "p2": [14, y_hip + 2, 330], "r1": 38, "r2": 38, "color": ORANGE, "pbr": PBR_ORG, "style": "motor", "mass_kg": 0.04})
        parts.append({"id": f"shin_{side}", "shape": "tapered_tube", "p1": [14, y_hip, 330], "p2": [0, y_hip, 52], "r1": 34, "r2": 26, "color": CHARCOAL, "pbr": PBR_ALU, "style": "limb", "mass_kg": 1.8})
        parts.append({"id": f"foot_sole_{side}", "shape": "beveled_hull", "dims": [195, 96, 44], "pos": [26, y_hip, 22], "rot": [0, 0, 0], "color": DARK_ANOD, "pbr": PBR_BLK, "style": "foot", "mass_kg": 0.9})

    return {"name": name, "archetype": "humanoid", "parts": parts}
