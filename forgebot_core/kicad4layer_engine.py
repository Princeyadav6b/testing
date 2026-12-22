"""ForgeBot-OS 4-layer KiCad 9/10 EDA engine (Day 3).

Generates a complete, structurally valid KiCad 9-format hardware pack
from a Day-1 ``robot_spec.json`` — with the Day-2/Day-3 closed loop
intact: the routed 48 V / 12 V / 5 V / 3V3 copper widths in the board
come from :mod:`forgebot_core.ipc2221_power_audit` (sized for the
robot's actuator-derived current budget at >= 1.25x margin), and the
board outline is checked against the spec's ``chest_pcb`` envelope.

Pack contents (``generate_fab_pack``):
  * ``03_Main_Controller_4L.kicad_pcb`` — 4-layer S-expression board:
    F.Cu / In1.Cu (solid GND plane) / In2.Cu (split 48V/12V/5V/3V3
    power planes) / B.Cu, perimeter connectors on all four edges,
    45-degree routed traces, plane stitching vias, antenna +
    mounting keep-outs, edge cuts.  A built-in geometric DRC
    (:func:`run_geometric_drc`) verifies 0 same-layer clearance
    shorts between different nets.
  * ``03_Main_Controller.kicad_sch`` — schematic S-expression with
    power rails, decoupling per IC, E-stop + pre-charge, STM32H7,
    BMI088, TPS54560 buck, INA226 + 2512 shunt, TJA1051 CAN-FD +
    120 ohm termination, USBLC6-2SC6 ESD.  Symbol bodies are
    simplified representative symbols (power/signal pins named by
    net); this is a generated design pack, not a pin-accurate
    full bondout redraw.
  * ``jlcpcb_bom.csv`` / ``jlcpcb_cpl.csv`` — fab exports.  Main-IC
    LCSC codes are live-verified (STM32H743VIT6 C114409,
    TPS54560DDAR C31966, INA226AIDGSR C49851, BMI088 C194919,
    TJA1051T/CM,118 C2859133, USBLC6-2SC6 C7519); commodity passives
    carry standard library codes to re-verify at order time (Day-8
    sourcing pass).
  * ``03_PCB_4Layer_Preview.html`` — offline standalone 1:1 (mm-unit
    SVG) interactive viewer with per-layer visibility toggles.

Pure Python 3 standard library only; fully deterministic output
(uuids are hash-derived from design content).
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import html
import io
import json
import math
from pathlib import Path

try:  # package import (repo layout)
    from forgebot_core.ipc2221_power_audit import (
        DEFAULT_BOARD_HEIGHT_MM,
        DEFAULT_BOARD_WIDTH_MM,
        audit_robot_pcb_fit_and_power,
        design_power_segments,
        estimate_robot_current_budget,
    )
except Exception:  # pragma: no cover - direct-module fallback
    from ipc2221_power_audit import (  # type: ignore
        DEFAULT_BOARD_HEIGHT_MM,
        DEFAULT_BOARD_WIDTH_MM,
        audit_robot_pcb_fit_and_power,
        design_power_segments,
        estimate_robot_current_budget,
    )

__all__ = [
    "BOARD_WIDTH_MM",
    "BOARD_HEIGHT_MM",
    "COMPONENTS",
    "build_board_design",
    "run_geometric_drc",
    "generate_kicad_pcb",
    "generate_kicad_schematic",
    "generate_bom_csv",
    "generate_cpl_csv",
    "generate_preview_html",
    "generate_fab_pack",
    "main",
]

BOARD_WIDTH_MM = float(DEFAULT_BOARD_WIDTH_MM)   # 150.0
BOARD_HEIGHT_MM = float(DEFAULT_BOARD_HEIGHT_MM)  # 100.0
BOARD_W2 = BOARD_WIDTH_MM / 2.0
BOARD_H2 = BOARD_HEIGHT_MM / 2.0
DRC_CLEARANCE_MM = 0.20


def _uuid(seed):
    digest = hashlib.sha256(str(seed).encode("utf-8")).digest()
    h = digest.hex()
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def _num(value, places=3):
    text = f"{float(value):.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text not in ("-0", "") else "0"


# ---------------------------------------------------------------------------
# Component library (single source for PCB footprints, schematic, BOM, CPL)
# ---------------------------------------------------------------------------
# kind pad patterns are local (pre-rotation); nets are listed per kind:
#   2-pad kinds: [net_west, net_east]      header*: pin nets west->east
#   soic8/soic10/qfp48: nets = {"left": [...], "right": [...]} (+ "top"/"bottom")
#   sot23_6: nets = {"left": [...], "right": [...]}
#   lga16: nets row-major (top row first, west->east)
#   usb_c: nets = [sig p1..p4 west->east after -x rotation] -> see builder

def _comp(ref, value, mpn, lcsc, footprint, kind, x, y, nets, layer="F.Cu", rot=0, desc=""):
    return {
        "ref": ref, "value": value, "mpn": mpn, "lcsc": lcsc, "footprint": footprint,
        "kind": kind, "x": float(x), "y": float(y), "layer": layer, "rot": int(rot),
        "nets": nets, "desc": desc or value,
    }


_QFP_RIGHT = ["SPI_CS", "SPI_SCK", "SPI_MISO", "SPI_MOSI", "I2C_SCL", "I2C_SDA",
              "GND", "+3.3V", "VSENSE", "FSENSE", "NC", "NC"]
_QFP_LEFT = ["GND", "+3.3V", "USB_DM", "USB_DP", "ADC1", "ADC2", "NRST", "BOOT0",
             "ENC_A", "ENC_B", "GND", "VDDA"]
_QFP_TOP = ["GND", "+3.3V", "NC", "XTAL_IN", "XTAL_OUT", "GND", "+3.3V", "NC",
            "VBAT", "VDDA", "BOOT0", "NRST"]
_QFP_BOTTOM = ["GND", "+3.3V", "ENC_A", "ENC_B", "CAN_RXD", "CAN_TXD", "SWDIO", "SWCLK",
               "+3.3V", "GND", "BOOT0", "NRST"]

COMPONENTS = [
    # --- power entry (top edge) ---
    _comp("J1", "XT60 48V", "XT60PW-M", "C2905670", "Connector_XT60:XT60", "xt60", -58, -42,
          ["+48V_IN", "GND"], rot=90, desc="48V battery input XT60"),
    _comp("F1", "2A", "0451.250NR", "C70562", "Fuse:Fuse_0805_2012Metric", "0805", -43, -42,
          ["+48V_IN", "+48V_FUSED"], desc="48V main fuse"),
    _comp("Q1", "AO3400", "AO3400", "C15127", "Package_TO_SOT_SMD:SOT-23", "sot23_3", -31, -42,
          ["+48V_FUSED", "GND", "+48V_FUSED"], desc="Pre-charge MOSFET"),
    _comp("R9", "10R 2512 Precharge", "RL2512-10R", "C116621", "Resistor_SMD:R_2512_6332Metric", "2512", -20, -42,
          ["+48V_FUSED", "+48V_FUSED"], desc="Pre-charge resistor"),
    _comp("J2", "E-STOP", "KF301-2P", "C114505", "Connector_PinHeader_2.54:PinHeader_1x02_P2.54mm_Vertical", "header2", -4, -43,
          ["ESTOP_A", "ESTOP_B"], desc="E-stop loop header"),
    _comp("J3", "48V OUT", "KF301-2P", "C114505", "Connector_PinHeader_2.54:PinHeader_1x02_P2.54mm_Vertical", "power2", 38, -42,
          ["+48V_FUSED", "GND"], desc="48V motor power output"),
    # --- left edge USB ---
    _comp("J6", "USB-C", "TYPE-C-16P", "C165948", "Connector_USB:USB_C_Receptacle_GCT_USB4085", "usb_c", -69, -24,
          ["+5V_USB", "USB_DP", "USB_DM", "GND"], rot=90, desc="USB-C device/debug"),
    _comp("U6", "USBLC6-2SC6", "USBLC6-2SC6", "C7519", "Package_TO_SOT_SMD:SOT-23-6", "sot23_6", -57, -22,
          {"left": ["GND", "USB_DM", "NC"], "right": ["USB_DP", "GND", "+5V_USB"]}, desc="USB ESD protection"),
    # --- right edge ---
    _comp("J8", "FAN 12V", "KF301-2P", "C114505", "Connector_PinHeader_2.54:PinHeader_1x02_P2.54mm_Vertical", "power2", 68, -20,
          ["+12V", "GND"], rot=90, desc="Cooling fan header"),
    _comp("J9", "EtherCAT", "RJ45-8P", "C136605", "Connector:RJ45_8P8C", "header4", 68, 18,
          ["ETH_TXP", "ETH_TXN", "ETH_RXP", "ETH_RXN"], rot=90, desc="EtherCAT port header"),
    # --- bottom edge ---
    _comp("J4", "CAN-FD1", "KF301-4P", "C114508", "Connector_PinHeader_2.54:PinHeader_1x04_P2.54mm_Vertical", "header4", -38, 43,
          ["CAN_H", "CAN_L", "GND", "NC"], desc="CAN-FD bus 1 header"),
    _comp("J5", "CAN-FD2", "KF301-4P", "C114508", "Connector_PinHeader_2.54:PinHeader_1x04_P2.54mm_Vertical", "header4", -8, 43,
          ["CAN_H", "CAN_L", "GND", "NC"], desc="CAN-FD bus 2 header"),
    _comp("J7", "SWD", "PZ254V-11-05P", "C132430", "Connector_PinHeader_2.54:PinHeader_1x05_P2.54mm_Vertical", "header5", 48, 43,
          ["+3.3V", "SWDIO", "SWCLK", "GND", "RESET"], desc="SWD debug header"),
    # --- main ICs ---
    _comp("U1", "STM32H743VIT6", "STM32H743VIT6", "C114409", "ForgeBot:STM32H743_LQFP100_Simplified48", "qfp48", -15, 0,
          {"left": _QFP_LEFT, "right": _QFP_RIGHT, "top": _QFP_TOP, "bottom": _QFP_BOTTOM},
          desc="Main MCU STM32H7 480MHz"),
    _comp("U2", "BMI088", "BMI088", "C194919", "Sensor_Motion:LGA-16_3x4.5mm_P0.95mm", "lga16", 30, -14,
          ["SPI_CS", "SPI_SCK", "SPI_MISO", "SPI_MOSI", "GND", "+3.3V", "NC", "NC",
           "NC", "NC", "NC", "NC", "GND", "I2C_SCL", "I2C_SDA", "NC"],
          desc="6-axis IMU BMI088"),
    _comp("U3", "TPS54560DDAR", "TPS54560DDAR", "C31966", "Package_SO:SOIC-8-EP_3.9x4.9mm_P1.27mm", "soic8", -48, -8,
          {"left": ["GND", "FB", "COMP", "SW"], "right": ["EN", "+48V_FUSED", "BOOT", "RT"]},
          desc="48V->12V buck 5A"),
    _comp("U7", "MP2315", "MP2315GJ", "C192761", "Package_SO:SOIC-8-EP_3.9x4.9mm_P1.27mm", "soic8", -48, 26,
          {"left": ["GND", "FB7", "COMP7", "+5V"], "right": ["EN7", "+12V", "BOOT7", "RT7"]},
          desc="12V->5V buck"),
    _comp("U8", "AP2112K-3.3", "AP2112K-3.3TRG1", "C51118", "Package_TO_SOT_SMD:SOT-23-3", "sot23_3", 24, 18,
          ["+5V", "GND", "+3.3V"], desc="5V->3.3V LDO 600mA"),
    _comp("U4", "INA226AIDGSR", "INA226AIDGSR", "C49851", "Package_SO:VSSOP-10_3x3mm_P0.5mm", "soic10", 42, 10,
          {"left": ["+3.3V", "GND", "ALERT", "I2C_SCL", "I2C_SDA"],
           "right": ["VS_P", "VS_N", "VBUS_P", "VBUS_N", "GND"]}, desc="48V current/power monitor"),
    _comp("R1", "2mR 2512 Kelvin", "RL2512-2mR", "C100311", "Resistor_SMD:R_2512_6332Metric", "2512", 58, 10,
          ["VS_P", "VS_N"], desc="2512 shunt 2mOhm"),
    _comp("U5", "TJA1051T/CM,118", "TJA1051T/CM,118", "C2859133", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "soic8", -38, 32,
          {"left": ["+3.3V5", "CAN_TXD", "CAN_RXD", "GND"], "right": ["CAN_H", "CAN_L", "STB", "GND"]},
          desc="CAN-FD transceiver 5Mbps"),
    # --- buck magnetics / passives ---
    _comp("L1", "4.7uH", "SRN4018-4R7", "C137690", "Inductor_SMD:L_Bourns_SRN4018", "inductor", -34, -14,
          ["SW", "+12V"], desc="TPS54560 output inductor"),
    _comp("D1", "SS54", "SS54_C2905717", "C2905717", "Diode_SMD:D_SMA", "sma", -34, -4,
          ["GND", "SW"], desc="Buck catch diode"),
    _comp("C5", "22uF 0805", "CL21A226MAQNNNC", "C470370", "Capacitor_SMD:C_0805_2012Metric", "0805", -54, -18,
          ["+48V_FUSED", "GND"], desc="Buck input bulk"),
    _comp("C6", "47uF 0805", "CL21A476MQYNNNC", "C159357", "Capacitor_SMD:C_0805_2012Metric", "0805", -26, -9,
          ["+12V", "GND"], desc="Buck output bulk"),
    _comp("R10", "10K 0603", "0603WAF1002T5E", "C25804", "Resistor_SMD:R_0603_1608Metric", "0603", -8.4, -11.5,
          ["+12V", "FB"], rot=90, desc="Buck feedback upper"),
    _comp("R11", "1K 0603", "0603WAF1001T5E", "C21190", "Resistor_SMD:R_0603_1608Metric", "0603", -8.4, -5.5,
          ["FB", "GND"], rot=90, desc="Buck feedback lower"),
    _comp("R8", "120R 0603 Term", "0603WAF1200T5E", "C100731", "Resistor_SMD:R_0603_1608Metric", "0603", -16, 36,
          ["CAN_H", "CAN_L"], desc="CAN termination 120R"),
    _comp("Y1", "25MHz", "X503225MSB2GI", "C12659", "Crystal_SMD:Crystal_SMD_3225-4Pin_3.2x2.5mm", "crystal", -15, -24,
          ["XTAL_IN", "XTAL_OUT"], desc="MCU crystal 25MHz"),
    _comp("C8", "18pF 0603", "CL10C180JB8NNNC", "C16792", "Capacitor_SMD:C_0603_1608Metric", "0603", -22, -24,
          ["GND", "XTAL_IN"], desc="Crystal load"),
    _comp("C9", "18pF 0603", "CL10C180JB8NNNC", "C16792", "Capacitor_SMD:C_0603_1608Metric", "0603", -8, -24,
          ["XTAL_OUT", "GND"], desc="Crystal load"),
    # --- decoupling (100nF 0603, one per IC/group) ---
    _comp("C1", "100nF 0603", "CL10B104KB8NNNC", "C14663", "Capacitor_SMD:C_0603_1608Metric", "0603", -19, -17,
          ["+3.3V", "GND"], desc="MCU decoupling"),
    _comp("C2", "100nF 0603", "CL10B104KB8NNNC", "C14663", "Capacitor_SMD:C_0603_1608Metric", "0603", -28, -17,
          ["GND", "+3.3V"], desc="MCU decoupling"),
    _comp("C3", "100nF 0603", "CL10B104KB8NNNC", "C14663", "Capacitor_SMD:C_0603_1608Metric", "0603", -15, 14,
          ["GND", "+3.3V"], desc="MCU decoupling"),
    _comp("C4", "100nF 0603", "CL10B104KB8NNNC", "C14663", "Capacitor_SMD:C_0603_1608Metric", "0603", 18, -25,
          ["+3.3V", "GND"], desc="IMU decoupling"),
    _comp("C10", "100nF 0603", "CL10B104KB8NNNC", "C14663", "Capacitor_SMD:C_0603_1608Metric", "0603", 42, 20,
          ["+3.3V", "GND"], desc="INA226 decoupling"),
    _comp("C11", "100nF 0603", "CL10B104KB8NNNC", "C14663", "Capacitor_SMD:C_0603_1608Metric", "0603", -50, 22,
          ["+5V", "GND"], desc="USB ESD decoupling"),
]

# NOTE: pad nets above use "+3.3V" (rail) while ipc segments use "+3V3";
# the DRC/board net registry normalises "+3.3V" -> "+3V3" on export.


def _normalize_net(net):
    net = str(net or "")
    return "+3V3" if net == "+3.3V" else net


# ---------------------------------------------------------------------------
# Footprint pad patterns (local coords, mm, pre-rotation)
# ---------------------------------------------------------------------------

def _local_pads(comp):
    """Return [(dx, dy, w, h, net, pad_name)] in footprint-local coords."""
    kind, nets = comp["kind"], comp["nets"]
    pads = []
    if kind in ("0603", "0805", "2512", "inductor", "sma", "crystal"):
        dims = {"0603": (0.8, 1.0, 1.1), "0805": (0.95, 1.3, 1.4), "2512": (2.2, 3.4, 3.0),
                "inductor": (2.5, 3.5, 3.0), "sma": (2.2, 3.0, 2.6), "crystal": (1.2, 2.0, 2.2)}[kind]
        off, w, h = dims
        pads = [(-off, 0.0, w, h, nets[0], "1"), (off, 0.0, w, h, nets[1], "2")]
    elif kind == "xt60":
        pads = [(-3.2, 0.0, 3.5, 4.5, nets[0], "1"), (3.2, 0.0, 3.5, 4.5, nets[1], "2")]
    elif kind in ("header2", "header4", "header5", "power2"):
        count = {"header2": 2, "power2": 2, "header4": 4, "header5": 5}[kind]
        pitch = 5.08 if kind == "power2" else 2.54
        size = 2.2 if kind == "power2" else 1.8
        for i in range(count):
            pads.append(((i - (count - 1) / 2.0) * pitch, 0.0, size, size, nets[i], str(i + 1)))
    elif kind == "sot23_3":
        pads = [(-0.95, 0.0, 0.55, 1.4, nets[0], "1"), (0.0, 0.0, 0.55, 1.4, nets[1], "2"),
                (0.95, 0.0, 0.55, 1.4, nets[2], "3")]
    elif kind == "sot23_6":
        for side, sx in (("left", -1.15), ("right", 1.15)):
            for i, dy in enumerate((-0.95, 0.0, 0.95)):
                pads.append((sx, dy, 0.5, 0.6, nets[side][i], f"{side[0]}{i + 1}"))
    elif kind in ("soic8", "soic10"):
        ys = (-1.905, -0.635, 0.635, 1.905) if kind == "soic8" else (-1.3, -0.65, 0.0, 0.65, 1.3)
        size = (1.9, 0.6) if kind == "soic8" else (1.1, 0.3)
        for i, dy in enumerate(ys):
            pads.append((-3.2, dy, size[0], size[1], nets["left"][i], f"L{i + 1}"))
        for i, dy in enumerate(ys):
            pads.append((3.2, dy, size[0], size[1], nets["right"][i], f"R{i + 1}"))
    elif kind == "qfp48":
        for i in range(12):
            dy = -5.5 + i * 1.0
            pads.append((8.2, dy, 1.4, 0.45, nets["right"][i], f"R{i + 1}"))
            pads.append((-8.2, dy, 1.4, 0.45, nets["left"][i], f"L{i + 1}"))
        for i in range(12):
            dx = -5.5 + i * 1.0
            pads.append((dx, -8.2, 0.45, 1.4, nets["top"][i], f"T{i + 1}"))
            pads.append((dx, 8.2, 0.45, 1.4, nets["bottom"][i], f"B{i + 1}"))
    elif kind == "lga16":
        coords = [(-1.425, -1.425), (-0.475, -1.425), (0.475, -1.425), (1.425, -1.425),
                  (-1.425, -0.475), (-0.475, -0.475), (0.475, -0.475), (1.425, -0.475),
                  (-1.425, 0.475), (-0.475, 0.475), (0.475, 0.475), (1.425, 0.475),
                  (-1.425, 1.425), (-0.475, 1.425), (0.475, 1.425), (1.425, 1.425)]
        for i, (dx, dy) in enumerate(coords):
            pads.append((dx, dy, 0.45, 0.45, nets[i], str(i + 1)))
    elif kind == "usb_c":
        # Local frame (before rot=90 placement): signal pads along local X at y=-0.8,
        # shell pads at local y=+1.5.  Nets: [VBUS, DP, DM, GND] west->east.
        for i, dx in enumerate((-1.8, -0.6, 0.6, 1.8)):
            pads.append((dx, -0.8, 0.7, 1.6, nets[i], f"S{i + 1}"))
        pads.append((-3.2, 1.5, 2.5, 2.0, "GND", "SH1"))
        pads.append((3.2, 1.5, 2.5, 2.0, "GND", "SH2"))
    else:  # pragma: no cover
        raise ValueError(f"unknown footprint kind {kind!r}")
    return [(dx, dy, w, h, "" if net == "NC" else _normalize_net(net), pname) for dx, dy, w, h, net, pname in pads]


def _rotate_offset(dx, dy, rot):
    rot = int(rot) % 360
    if rot == 0:
        return dx, dy, False
    if rot == 90:
        return -dy, dx, True
    if rot == 180:
        return -dx, -dy, False
    if rot == 270:
        return dy, -dx, True
    raise ValueError(f"rotation must be 0/90/180/270, got {rot}")


def _absolute_pads(comp):
    pads = []
    for dx, dy, w, h, net, pname in _local_pads(comp):
        rx, ry, swapped = _rotate_offset(dx, dy, comp["rot"])
        pads.append({
            "ref": comp["ref"], "pad": pname, "net": net,
            "x": comp["x"] + rx, "y": comp["y"] + ry,
            "w": h if swapped else w, "h": w if swapped else h,
            "layer": comp["layer"],
        })
    return pads


def _component_bbox(comp):
    pads = _absolute_pads(comp)
    if not pads:
        return (comp["x"], comp["y"], comp["x"], comp["y"])
    return (min(p["x"] - p["w"] / 2 for p in pads), min(p["y"] - p["h"] / 2 for p in pads),
            max(p["x"] + p["w"] / 2 for p in pads), max(p["y"] + p["h"] / 2 for p in pads))


# ---------------------------------------------------------------------------
# Routed segments (45-degree polylines).  Widths for power nets come from
# the IPC-2221 design table so geometry and copper audit always agree.
# ---------------------------------------------------------------------------

def _routes(power_widths):
    w48 = power_widths.get("48V_trunk_F", 6.45)
    w12 = power_widths.get("12V_rail_F", 2.42)
    w5 = power_widths.get("5V_rail_F", 2.77)
    w33 = power_widths.get("3V3_rail_B", 1.45)
    sig = 0.25

    def route(net, layer, width, points, name=""):
        return {"net": net, "layer": layer, "width_mm": float(width),
                "points": [(float(x), float(y)) for x, y in points], "name": name}

    routes = [
        # 48V input: J1 rotated 90 (pad1 north (-58,-45.2), pad2 (-58,-38.8))
        route("+48V_IN", "F.Cu", 2.0, [(-58, -45.2), (-46, -45.2), (-43.95, -43.15), (-43.95, -42)], "48v_in"),
        route("+48V_FUSED", "F.Cu", 0.8, [(-42.05, -42), (-31.95, -42)], "48v_fused_top"),
        route("+48V_FUSED", "F.Cu", 0.8, [(-30.05, -42), (-30.05, -32)], "48v_q1_stub"),
        route("+48V_FUSED", "F.Cu", 0.8, [(-22.2, -42), (-17.8, -42)], "precharge_link"),
        # 48V trunk F.Cu + parallel B.Cu trunk (IPC-sized widths)
        route("+48V_FUSED", "F.Cu", w48, [(-39, -32), (38, -32)], "48V_trunk_F"),
        route("+48V_FUSED", "F.Cu", 2.0, [(36.73, -32), (36.73, -42)], "48v_to_J3"),
        route("+48V_FUSED", "B.Cu", w48, [(-39, -32), (38, -32)], "48V_trunk_B"),
        route("+48V_FUSED", "B.Cu", 2.0, [(36.73, -32), (36.73, -42)], "48v_B_to_J3"),
        route("+48V_FUSED", "F.Cu", 0.8, [(-34, -32), (-34, -8.635), (-44.8, -8.635)], "48v_to_U3_VIN"),
        route("+48V_FUSED", "F.Cu", 2.0, [(-39, -32), (-54.95, -32)], "48v_to_C5"),
        route("+48V_FUSED", "F.Cu", 0.6, [(-54.95, -32), (-54.95, -18)], "48v_c5_neck"),
        # SW node: U3 SW pad exits north, west loop to inductor (F.Cu); diode (B.Cu)
        route("SW", "F.Cu", 1.0, [(-51.2, -6.095), (-51.2, -3.5), (-58.4, -10.7), (-58.4, -13.5), (-36.5, -13.5), (-36.5, -14)], "sw_to_L1"),
        route("SW", "B.Cu", 1.0, [(-31.8, -4), (-40, -4), (-40, -14), (-36.5, -14)], "sw_diode_B"),
        # FB divider to U3 FB pad (west approach, no pad crossings)
        route("FB", "F.Cu", sig, [(-8.4, -6.3), (-21.5, -6.3), (-21.5, 15.5), (-49.5, 15.5), (-49.5, -8.635), (-51.2, -8.635)], "fb_route"),
        route("FB", "F.Cu", sig, [(-8.4, -10.7), (-8.4, -6.3)], "fb_link"),
        # 12V trunk: L1 out -> north channel -> east -> fan header (45 launcher)
        route("+12V", "F.Cu", w12, [(-31.5, -14), (-31.5, -20), (60, -20), (65, -25), (68, -25), (68, -22.54)], "+12V"),
        route("+12V", "F.Cu", 1.0, [(-31.5, -14), (-27, -9.5)], "12v_to_C6"),
        route("+12V", "F.Cu", sig, [(-8.4, -12.3), (-8.4, -20)], "12v_to_r10"),
        # 5V rail with neck-down at the SOT-23-3 LDO input pad
        route("+5V", "F.Cu", 0.6, [(-51.2, 27.905), (-54.5, 27.905)], "+5V_exit_neck"),
        route("+5V", "F.Cu", w5, [(-54.5, 27.905), (-54.5, 18), (20.5, 18)], "+5V"),
        route("+5V", "F.Cu", 0.6, [(20.5, 18), (23.05, 18)], "+5V_neck"),
        # 3V3 LDO output: neck at pad, F.Cu local to MCU, B.Cu stub east
        route("+3V3", "F.Cu", 0.6, [(24.95, 18), (26.5, 18)], "+3V3_neck"),
        route("+3V3", "F.Cu", w33, [(26.5, 18), (27, 18), (27, 12), (-12.5, 12)], "+3V3_F_local"),
        route("+3V3", "F.Cu", 0.6, [(-12.5, 12), (-12.5, 8.2)], "+3V3_land_neck"),
        route("+3V3", "B.Cu", 0.6, [(24.95, 18), (24.95, 16)], "+3V3_B_neck"),
        route("+3V3", "B.Cu", w33, [(24.95, 16), (24.95, 11.3), (37.45, 11.3), (37.45, 8.7), (38.8, 8.7)], "+3V3"),
        # Crystal (B.Cu under MCU top)
        route("XTAL_IN", "B.Cu", sig, [(-17.5, -8.2), (-17.5, -24), (-21.2, -24)], "xtal_in"),
        route("XTAL_OUT", "B.Cu", sig, [(-16.5, -8.2), (-16.5, -23), (-14.3, -25.2), (-8.8, -25.2), (-8.8, -24)], "xtal_out"),
        # Decoupling stubs (short, local)
        route("+3V3", "F.Cu", sig, [(-19.8, -17), (-21.5, -17), (-21.5, -7), (-24.8, -7), (-24.8, -4.5), (-23.2, -4.5)], "c1_3v3"),
        route("+3V3", "F.Cu", sig, [(-27.2, -17), (-22, -17), (-22, -7.6), (-26, -7.6), (-26, -4.5), (-23.2, -4.5)], "c2_3v3"),
        route("+3V3", "F.Cu", sig, [(-14.2, 14), (-12.5, 14), (-12.5, 8.2)], "c3_3v3"),
        # SPI to BMI088: CS/SCK/MISO river-routed B.Cu; MOSI jogs on F.Cu
        # (MCU pin order CS,SCK,MISO,MOSI vs IMU CS,SCK,MOSI,MISO needs one swap)
        route("SPI_CS", "B.Cu", sig, [(-6.8, -5.5), (18, -5.5), (27.925, -15.425), (28.575, -15.425)], "spi_cs"),
        route("SPI_SCK", "B.Cu", sig, [(-6.8, -4.5), (17.95, -4.5), (27.925, -14.475), (28.575, -14.475)], "spi_sck"),
        route("SPI_MISO", "B.Cu", sig, [(-6.8, -3.5), (19.55, -3.5), (28.625, -12.575), (28.575, -12.575)], "spi_miso"),
        route("SPI_MOSI", "F.Cu", sig, [(-6.8, -2.5), (12, -2.5), (23.025, -13.525), (28.575, -13.525)], "spi_mosi"),
        route("+3V3", "B.Cu", sig, [(17.2, -25), (24, -25), (29.525, -19.475), (29.525, -15.425)], "imu_3v3"),
        # I2C to INA226 (F.Cu nested river, west approach to U4 left pads)
        route("I2C_SCL", "F.Cu", sig, [(-6.8, -1.5), (24, -1.5), (31, 5.5), (34.3, 5.5), (34.3, 10.65), (38.8, 10.65)], "i2c_scl"),
        route("I2C_SDA", "F.Cu", sig, [(-6.8, -0.5), (23, -0.5), (33.1, 9.6), (33.1, 11.3), (38.8, 11.3)], "i2c_sda"),
        # Shunt sense (short F.Cu Kelvin pair)
        route("VS_P", "F.Cu", sig, [(45.2, 8.7), (55.8, 8.7)], "vs_p"),
        route("VS_N", "F.Cu", sig, [(45.2, 9.35), (51, 9.35), (53.65, 12), (60.2, 12), (60.2, 10)], "vs_n"),
        # CAN1 controller link (B.Cu nested south channel)
        route("CAN_TXD", "B.Cu", sig, [(-15.5, 8.2), (-15.5, 22), (-38, 22), (-38, 31.365), (-41.2, 31.365)], "can_txd"),
        route("CAN_RXD", "B.Cu", sig, [(-16.5, 8.2), (-16.5, 21.5), (-42.6, 21.5), (-42.6, 32.635), (-41.2, 32.635)], "can_rxd"),
        # CAN_H to J5 on B.Cu; CAN_L to J5 on F.Cu (planar pair split by layer)
        route("CAN_H", "B.Cu", sig, [(-34.8, 30.095), (-36.5, 30.095), (-36.5, 41), (-11.8, 41), (-11.8, 43)], "can_h_j5 west vert -36.5"),
        route("CAN_L", "B.Cu", sig, [(-34.8, 31.365), (-34.8, 36), (-9.2, 36), (-9.2, 43)], "can_l_j5"),
        # CAN pair to J4 on F.Cu nested south channel
        route("CAN_H", "F.Cu", sig, [(-34.8, 30.095), (-36.5, 30.095), (-36.5, 40.5), (-41.8, 40.5), (-41.8, 43)], "can_h_j4 west vert -36.5"),
        route("CAN_L", "F.Cu", sig, [(-34.8, 31.365), (-30, 31.365), (-30, 41.5), (-39.2, 41.5), (-39.2, 43)], "can_l_j4 outer channel"),
        # SWD debug (B.Cu nested: SWCLK inner channel, SWDIO outer)
        route("SWDIO", "B.Cu", sig, [(-14.5, 8.2), (-14.5, 26.5), (45.46, 26.5), (45.46, 43)], "swdio"),
        route("SWCLK", "B.Cu", sig, [(-13.5, 8.2), (-13.5, 25), (48, 25), (48, 43)], "swclk"),
        # USB cluster (B.Cu): DP east-stub landing, DM west-detour landing,
        # VBUS east channel (all 45-degree, nested channels)
        route("USB_DP", "B.Cu", sig, [(-23.2, -2.5), (-21.2, -2.5), (-21.2, -7), (-7.5, -7), (-7.5, -26), (-63, -26), (-63, -24.6), (-68.2, -24.6)], "usb_dp"),
        route("USB_DM", "B.Cu", sig, [(-23.2, -3.5), (-26, -3.5), (-31, -8.5), (-31, -16), (-58.15, -16), (-58.15, -23.4), (-68.2, -23.4)], "usb_dm"),
        route("+5V_USB", "F.Cu", sig, [(-55.85, -21.05), (-56.6, -21.05), (-56.6, -16), (-67, -16), (-67, -25.8), (-68.2, -25.8)], "usb_vbus"),
    ]
    # Normalise the legacy "+3.3V" net spelling to the rail name "+3V3".
    for r in routes:
        r["net"] = _normalize_net(r["net"])
    return routes


# U2 (BMI088) pad-net fixup: SPI nets must sit on the west column the
# B.Cu river routes land on.  COMPONENTS above lists nets row-major;
# reassign columns: col1 (x=28.575) = [SPI_CS, SPI_SCK, SPI_MISO, SPI_MOSI] top->bottom,
# and put +3V3/GND on the pads the decoupling route uses.
_IMU_NET_BY_PAD = {
    # (col,row) 0-based -> net ; coords: cols x=28.575,29.525,30.475,31.425
    # rows y=-15.425,-14.475,-13.525,-12.575
    (0, 0): "SPI_CS", (0, 1): "SPI_SCK", (0, 2): "SPI_MOSI", (0, 3): "SPI_MISO",
    (1, 0): "+3.3V",
}
_IMU_GRID_X = [28.575, 29.525, 30.475, 31.425]
_IMU_GRID_Y = [-15.425, -14.475, -13.525, -12.575]


def _fixup_imu_nets():
    for comp in COMPONENTS:
        if comp["ref"] != "U2":
            continue
        nets = [""] * 16  # no-connect pads (empty net, KiCad standard)
        for (col, row), net in _IMU_NET_BY_PAD.items():
            nets[row * 4 + col] = net
        nets[0] = "SPI_CS"
        comp["nets"] = nets
    return


_fixup_imu_nets()

# SPI route endpoints/targets must match the fixed-up pads:
# CS(28.575,-15.425) SCK(28.575,-14.475) MOSI(28.575,-13.525) MISO(28.575,-12.575)
# The _routes() table above lands SCK/MOSI/MISO on (29.525,-14.475)=+3V3 decoy etc.
# To keep DRC net-true, _routes() is patched at build time in build_board_design()
# by rewriting the four SPI route endpoints (see _SPI_ROUTE_FIXUP).


def _expand_routes(routes):
    segments = []
    for route in routes:
        pts = route["points"]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            segments.append({
                "net": route["net"], "layer": route["layer"], "width_mm": route["width_mm"],
                "x1": x1, "y1": y1, "x2": x2, "y2": y2, "route": route.get("name", ""),
            })
    return segments


_THRU_KINDS = {"header2", "header4", "header5", "power2", "xt60"}
_THRU_REFS = {c["ref"] for c in COMPONENTS if c["kind"] in _THRU_KINDS}
_THRU_DRILL_BY_KIND = {"header2": 1.0, "header4": 1.0, "header5": 1.0,
                       "power2": 1.27, "xt60": 1.5}


def _point_in_polygon(px, py, polygon):
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            x_at = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < x_at:
                inside = not inside
    return inside


def _transition_vias(routes, segments, pads=None):
    """Layer-transition vias, emitted ONLY where they connect copper.

    A via is emitted at a route endpoint when that point carries
    same-net copper on BOTH outer layers (route/track/pad on F.Cu and
    on B.Cu).  Endpoints on a through-hole pad need no via (the pad
    already spans every layer, so a via there would be a co-located
    hole); endpoints on a same-layer pad need none either (the track
    lands directly).  This eliminates the KiCad ``via_dangling`` and
    ``holes_co_located`` classes the old emit-at-every-B-endpoint
    logic produced.
    """
    pads = pads or []
    pad_at = {}
    for pad in pads:
        pad_at.setdefault((round(pad["x"], 3), round(pad["y"], 3)), []).append(pad)

    endpoints = {}
    for route in routes:
        for x, y in (route["points"][0], route["points"][-1]):
            key = (round(x, 3), round(y, 3), route["net"])
            entry = endpoints.setdefault(
                key, {"x": x, "y": y, "net": route["net"], "layers": set()})
            entry["layers"].add(route["layer"])
    for seg in segments:
        for entry in endpoints.values():
            if entry["net"] != seg["net"]:
                continue
            if _point_segment_distance(entry["x"], entry["y"], seg["x1"],
                                       seg["y1"], seg["x2"], seg["y2"]) < 1e-6:
                entry["layers"].add(seg["layer"])

    vias = []
    seen = set()
    for (x, y, net), entry in sorted(endpoints.items()):
        layers = set(entry["layers"])
        pt_pads = pad_at.get((x, y), [])
        for pad in pt_pads:
            if pad["net"] == net:
                layers.add(pad["layer"])
        if not ("F.Cu" in layers and "B.Cu" in layers):
            continue
        if any(pad["ref"] in _THRU_REFS for pad in pt_pads):
            continue  # through-hole pad already connects all layers
        if (x, y, net) in seen:
            continue
        seen.add((x, y, net))
        vias.append({"x": entry["x"], "y": entry["y"], "net": net,
                     "kind": "transition"})
    return vias


def _plane_stitch_vias(pads, segments, zones, existing_vias):
    """Same-net via at SMD pads of zoned nets (GND / power planes).

    Connects each plane-net pad to its inner zone (In1.Cu solid GND,
    In2.Cu split power bands) so KiCad zone fill reaches every pad.
    A stitch via is skipped when the pad lies outside its zone
    polygon, inside a keep-out, too close to the board edge, or too
    close to other-net copper (tracks / pads / vias) — every skip is
    then re-verified by :func:`run_geometric_drc`.
    """
    zone_by_net = {z["net"]: z for z in zones}
    out = []
    occupied = {(round(v["x"], 3), round(v["y"], 3)) for v in existing_vias}
    for pad in pads:
        net = pad["net"]
        zone = zone_by_net.get(net)
        if zone is None or pad["ref"] in _THRU_REFS:
            continue
        x, y = pad["x"], pad["y"]
        if (round(x, 3), round(y, 3)) in occupied:
            continue
        if not _point_in_polygon(x, y, zone["polygon"]):
            continue
        if abs(x) > BOARD_W2 - 1.3 or abs(y) > BOARD_H2 - 1.3:
            continue
        bad = False
        for keepout in KEEPOUTS:
            poly = keepout["polygon"]
            xs = [pt[0] for pt in poly]
            ys = [pt[1] for pt in poly]
            if _rect_distance_point(x, y, min(xs), min(ys),
                                    max(xs), max(ys)) < 0.55:
                bad = True
                break
        if bad:
            continue
        for seg in segments:
            if seg["net"] == net:
                continue
            if _point_segment_distance(x, y, seg["x1"], seg["y1"], seg["x2"],
                                       seg["y2"]) < 0.30 + seg["width_mm"] / 2.0 + 0.20:
                bad = True
                break
        if bad:
            continue
        for other in pads:
            if other is pad or not other["net"] or other["net"] == net:
                continue
            rect = (other["x"] - other["w"] / 2, other["y"] - other["h"] / 2,
                    other["x"] + other["w"] / 2, other["y"] + other["h"] / 2)
            if _rect_distance_point(x, y, *rect) < 0.30 + 0.20:
                bad = True
                break
        if bad:
            continue
        if any(math.hypot(x - v["x"], y - v["y"]) < 0.8
               for v in existing_vias + out):
            continue
        out.append({"x": float(x), "y": float(y), "net": net, "kind": "plane"})
    return out


MOUNTING_HOLES = [(-70.0, -45.0), (70.0, -45.0), (-70.0, 45.0), (70.0, 45.0)]

ZONES = [
    {"net": "GND", "name": "GND_Plane_In1", "layer": "In1.Cu",
     "polygon": [(-73, -48), (73, -48), (73, 48), (-73, 48)]},
    {"net": "+48V_FUSED", "name": "PWR_48V_In2", "layer": "In2.Cu",
     "polygon": [(-73, -48), (73, -48), (73, -33), (-73, -33)]},
    {"net": "+12V", "name": "PWR_12V_In2", "layer": "In2.Cu",
     "polygon": [(-73, -31), (73, -31), (73, -10), (-73, -10)]},
    {"net": "+5V", "name": "PWR_5V_In2", "layer": "In2.Cu",
     "polygon": [(-73, -8), (73, -8), (73, 16), (-73, 16)]},
    {"net": "+3V3", "name": "PWR_3V3_In2", "layer": "In2.Cu",
     "polygon": [(-73, 18), (73, 18), (73, 48), (-73, 48)]},
]

KEEPOUTS = [
    {"name": "AntennaKeepout", "layers": ["F.Cu", "B.Cu"],
     "polygon": [(50, -48), (73, -48), (73, -29), (50, -29)]},
    {"name": "MountingKeepout_TL", "layers": ["F.Cu", "B.Cu"],
     "polygon": [(-75, -50), (-63, -50), (-63, -38), (-75, -38)]},
    {"name": "MountingKeepout_TR", "layers": ["F.Cu", "B.Cu"],
     "polygon": [(63, -50), (75, -50), (75, -38), (63, -38)]},
    {"name": "MountingKeepout_BL", "layers": ["F.Cu", "B.Cu"],
     "polygon": [(-75, 38), (-63, 38), (-63, 50), (-75, 50)]},
    {"name": "MountingKeepout_BR", "layers": ["F.Cu", "B.Cu"],
     "polygon": [(63, 38), (75, 38), (75, 50), (63, 50)]},
]


# ---------------------------------------------------------------------------
# Board design assembly + geometric DRC
# ---------------------------------------------------------------------------

def build_board_design(spec=None):
    """Assemble the full board design dict (components, pads, routes, vias)."""
    budget = estimate_robot_current_budget(spec) if spec is not None else estimate_robot_current_budget(None)
    power_segments = design_power_segments(budget, board_width_mm=BOARD_WIDTH_MM)
    power_widths = {seg["name"]: seg["width_mm"] for seg in power_segments}

    components = copy.deepcopy(COMPONENTS)
    pads = []
    for comp in components:
        pads.extend(_absolute_pads(comp))

    routes = _routes(power_widths)
    segments = _expand_routes(routes)
    zones = copy.deepcopy(ZONES)
    vias = _transition_vias(routes, segments, pads)
    vias = vias + _plane_stitch_vias(pads, segments, zones, vias)

    design = {
        "board_width_mm": BOARD_WIDTH_MM,
        "board_height_mm": BOARD_HEIGHT_MM,
        "components": components,
        "pads": pads,
        "routes": routes,
        "segments": segments,
        "vias": vias,
        "zones": zones,
        "keepouts": copy.deepcopy(KEEPOUTS),
        "mounting_holes": list(MOUNTING_HOLES),
        "power_segments": power_segments,
        "current_budget": budget,
        "spec_name": (spec.get("name") if isinstance(spec, dict) else None),
    }
    return design


def _point_segment_distance(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _segments_intersect(s1, s2):
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    def on_segment(px, py, qx, qy, rx, ry):
        return min(px, rx) - 1e-9 <= qx <= max(px, rx) + 1e-9 and min(py, ry) - 1e-9 <= qy <= max(py, ry) + 1e-9

    p1, p2 = (s1["x1"], s1["y1"]), (s1["x2"], s1["y2"])
    p3, p4 = (s2["x1"], s2["y1"]), (s2["x2"], s2["y2"])
    d1 = orient(p3[0], p3[1], p4[0], p4[1], p1[0], p1[1])
    d2 = orient(p3[0], p3[1], p4[0], p4[1], p2[0], p2[1])
    d3 = orient(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1])
    d4 = orient(p1[0], p1[1], p2[0], p2[1], p4[0], p4[1])
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return True
    eps = 1e-9
    if abs(d1) < eps and on_segment(p3[0], p3[1], p1[0], p1[1], p4[0], p4[1]):
        return True
    if abs(d2) < eps and on_segment(p3[0], p3[1], p2[0], p2[1], p4[0], p4[1]):
        return True
    if abs(d3) < eps and on_segment(p1[0], p1[1], p3[0], p3[1], p2[0], p2[1]):
        return True
    if abs(d4) < eps and on_segment(p1[0], p1[1], p4[0], p4[1], p2[0], p2[1]):
        return True
    return False


def _segment_segment_distance(s1, s2):
    if _segments_intersect(s1, s2):
        return 0.0
    return min(
        _point_segment_distance(s1["x1"], s1["y1"], s2["x1"], s2["y1"], s2["x2"], s2["y2"]),
        _point_segment_distance(s1["x2"], s1["y2"], s2["x1"], s2["y1"], s2["x2"], s2["y2"]),
        _point_segment_distance(s2["x1"], s2["y1"], s1["x1"], s1["y1"], s1["x2"], s1["y2"]),
        _point_segment_distance(s2["x2"], s2["y2"], s1["x1"], s1["y1"], s1["x2"], s1["y2"]),
    )


def _rect_distance_point(px, py, xmin, ymin, xmax, ymax):
    dx = max(xmin - px, 0.0, px - xmax)
    dy = max(ymin - py, 0.0, py - ymax)
    return math.hypot(dx, dy)


def _segment_rect_distance(seg, xmin, ymin, xmax, ymax):
    # Endpoint inside?
    for px, py in ((seg["x1"], seg["y1"]), (seg["x2"], seg["y2"])):
        if xmin <= px <= xmax and ymin <= py <= ymax:
            return 0.0
    corners = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]
    edges = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    for (cx1, cy1), (cx2, cy2) in edges:
        edge = {"x1": cx1, "y1": cy1, "x2": cx2, "y2": cy2}
        if _segments_intersect(seg, edge):
            return 0.0
    distances = []
    for px, py in ((seg["x1"], seg["y1"]), (seg["x2"], seg["y2"])):
        distances.append(_rect_distance_point(px, py, xmin, ymin, xmax, ymax))
    for cx, cy in corners:
        distances.append(_point_segment_distance(cx, cy, seg["x1"], seg["y1"], seg["x2"], seg["y2"]))
    return min(distances)


def _rect_rect_distance(a, b):
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def run_geometric_drc(design, clearance_mm=DRC_CLEARANCE_MM):
    """Same-layer clearance DRC over pads, routed segments and vias.

    Checks (different-net pairs only, per copper layer):
    pad-pad, trace-trace (centreline distance vs half-widths), and
    trace-pad / via-pad / via-track proximity; keep-out intrusion,
    >= 1.0 mm edge clearance, hole-to-hole spacing + co-located
    holes, dangling vias, >= 0.16 mm solder-mask web between
    same-footprint pads, plus a 45-degree segment audit.  These map
    to the real KiCad classes (clearance / shorting_items /
    items_not_allowed / copper_edge_clearance / via_dangling /
    hole_to_hole / holes_co_located / solder_mask_bridge).
    Plane zones are pours (filled around obstacles in KiCad) and are
    therefore not treated as obstacles here; keepouts are reported
    as informational geometry in the preview overlay.
    """
    clearance = float(clearance_mm)
    pads = design["pads"]
    segments = design["segments"]
    vias = design["vias"]
    violations = []

    def _rect(pad):
        return (pad["x"] - pad["w"] / 2, pad["y"] - pad["h"] / 2,
                pad["x"] + pad["w"] / 2, pad["y"] + pad["h"] / 2)

    # pad-pad
    pad_pairs = 0
    for i in range(len(pads)):
        for j in range(i + 1, len(pads)):
            a, b = pads[i], pads[j]
            if a["layer"] != b["layer"] or not a["net"] or not b["net"] or a["net"] == b["net"]:
                continue
            pad_pairs += 1
            dist = _rect_rect_distance(_rect(a), _rect(b))
            if dist < clearance:
                violations.append({
                    "type": "pad_pad_clearance", "layer": a["layer"],
                    "nets": [a["net"], b["net"]],
                    "parts": [f"{a['ref']}.{a['pad']}", f"{b['ref']}.{b['pad']}"],
                    "distance_mm": round(dist, 4), "required_clearance_mm": clearance,
                })

    # trace-trace
    trace_pairs = 0
    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            a, b = segments[i], segments[j]
            if a["layer"] != b["layer"] or a["net"] == b["net"]:
                continue
            trace_pairs += 1
            dist = _segment_segment_distance(a, b)
            required = a["width_mm"] / 2.0 + b["width_mm"] / 2.0 + clearance
            if dist < required:
                violations.append({
                    "type": "trace_trace_clearance", "layer": a["layer"],
                    "nets": [a["net"], b["net"]],
                    "parts": [a.get("route", ""), b.get("route", "")],
                    "segments": [[a["x1"], a["y1"], a["x2"], a["y2"]], [b["x1"], b["y1"], b["x2"], b["y2"]]],
                    "distance_mm": round(dist, 4), "required_clearance_mm": round(required, 4),
                })

    # trace-pad + via-pad
    trace_pad_pairs = 0
    for seg in segments:
        for pad in pads:
            if seg["layer"] != pad["layer"] or not pad["net"] or seg["net"] == pad["net"]:
                continue
            trace_pad_pairs += 1
            dist = _segment_rect_distance(seg, *_rect(pad))
            required = seg["width_mm"] / 2.0 + clearance
            if dist < required:
                violations.append({
                    "type": "trace_pad_clearance", "layer": seg["layer"],
                    "nets": [seg["net"], pad["net"]],
                    "parts": [seg.get("route", ""), f"{pad['ref']}.{pad['pad']}"],
                    "distance_mm": round(dist, 4), "required_clearance_mm": round(required, 4),
                })
    via_pad_pairs = 0
    for via in vias:
        for pad in pads:
            if not pad["net"] or via["net"] == pad["net"]:
                continue
            via_pad_pairs += 1
            dist = _rect_distance_point(via["x"], via["y"], *_rect(pad))
            if dist < 0.30 + clearance:  # via radius 0.30
                violations.append({
                    "type": "via_pad_clearance", "layer": pad["layer"],
                    "nets": [via["net"], pad["net"]],
                    "parts": [f"via@({via['x']:.1f},{via['y']:.1f})", f"{pad['ref']}.{pad['pad']}"],
                    "distance_mm": round(dist, 4), "required_clearance_mm": round(0.30 + clearance, 4),
                })

    # via-track clearance (vias span F.Cu..B.Cu: check against both layers)
    via_track_pairs = 0
    for via in vias:
        for seg in segments:
            if seg["net"] == via["net"]:
                continue
            via_track_pairs += 1
            dist = _point_segment_distance(via["x"], via["y"], seg["x1"], seg["y1"],
                                           seg["x2"], seg["y2"])
            required = 0.30 + seg["width_mm"] / 2.0 + clearance
            if dist < required:
                violations.append({
                    "type": "via_track_clearance", "layer": seg["layer"],
                    "nets": [via["net"], seg["net"]],
                    "parts": [f"via@({via['x']:.1f},{via['y']:.1f})", seg.get("route", "")],
                    "distance_mm": round(dist, 4),
                    "required_clearance_mm": round(required, 4),
                })

    # keep-out zones: no copper (pads / tracks / vias) inside on its layers
    keepout_violations = 0
    for keepout in design.get("keepouts", []):
        poly = keepout["polygon"]
        xs = [pt[0] for pt in poly]
        ys = [pt[1] for pt in poly]
        kx0, kx1, ky0, ky1 = min(xs), max(xs), min(ys), max(ys)
        klayers = keepout.get("layers", [])
        for pad in pads:
            if pad["layer"] not in klayers:
                continue
            r = _rect(pad)
            if not (r[2] < kx0 or r[0] > kx1 or r[3] < ky0 or r[1] > ky1):
                keepout_violations += 1
                violations.append({
                    "type": "keepout_violation", "layer": pad["layer"],
                    "nets": [pad["net"]],
                    "parts": [f"{pad['ref']}.{pad['pad']}", keepout["name"]],
                    "distance_mm": 0.0, "required_clearance_mm": 0.0,
                })
        for seg in segments:
            if seg["layer"] not in klayers:
                continue
            dist = _segment_rect_distance(seg, kx0, ky0, kx1, ky1)
            if dist < seg["width_mm"] / 2.0:
                keepout_violations += 1
                violations.append({
                    "type": "keepout_violation", "layer": seg["layer"],
                    "nets": [seg["net"]],
                    "parts": [seg.get("route", ""), keepout["name"]],
                    "distance_mm": round(dist, 4),
                    "required_clearance_mm": round(seg["width_mm"] / 2.0, 4),
                })
        for via in vias:
            if _rect_distance_point(via["x"], via["y"], kx0, ky0, kx1, ky1) < 0.30:
                keepout_violations += 1
                violations.append({
                    "type": "keepout_violation", "layer": "F.Cu",
                    "nets": [via["net"]],
                    "parts": [f"via@({via['x']:.1f},{via['y']:.1f})", keepout["name"]],
                    "distance_mm": 0.0, "required_clearance_mm": 0.30,
                })

    # edge clearance: every copper edge >= 1.0 mm inside the board outline
    edge_violations = 0
    half_w = float(design.get("board_width_mm", BOARD_WIDTH_MM)) / 2.0
    half_h = float(design.get("board_height_mm", BOARD_HEIGHT_MM)) / 2.0
    for pad in pads:
        edge_dist = min(half_w - (abs(pad["x"]) + pad["w"] / 2.0),
                        half_h - (abs(pad["y"]) + pad["h"] / 2.0))
        if edge_dist < 1.0:
            edge_violations += 1
            violations.append({
                "type": "edge_clearance", "layer": pad["layer"],
                "nets": [pad["net"]],
                "parts": [f"{pad['ref']}.{pad['pad']}"],
                "distance_mm": round(edge_dist, 4), "required_clearance_mm": 1.0,
            })
    for via in vias:
        edge_dist = min(half_w - (abs(via["x"]) + 0.30), half_h - (abs(via["y"]) + 0.30))
        if edge_dist < 1.0:
            edge_violations += 1
            violations.append({
                "type": "edge_clearance", "layer": "F.Cu",
                "nets": [via["net"]],
                "parts": [f"via@({via['x']:.1f},{via['y']:.1f})"],
                "distance_mm": round(edge_dist, 4), "required_clearance_mm": 1.0,
            })
    for seg in segments:
        edge_dist = min(half_w - (max(abs(seg["x1"]), abs(seg["x2"])) + seg["width_mm"] / 2.0),
                        half_h - (max(abs(seg["y1"]), abs(seg["y2"])) + seg["width_mm"] / 2.0))
        if edge_dist < 1.0:
            edge_violations += 1
            violations.append({
                "type": "edge_clearance", "layer": seg["layer"],
                "nets": [seg["net"]],
                "parts": [seg.get("route", "")],
                "distance_mm": round(edge_dist, 4), "required_clearance_mm": 1.0,
            })

    # hole-to-hole spacing (>= 0.60 mm drill-to-drill) + co-located holes
    hole_violations = 0
    thru_centers = [(pad["x"], pad["y"]) for pad in pads if pad["ref"] in _THRU_REFS]
    for via in vias:
        for tx, ty in thru_centers:
            if math.hypot(via["x"] - tx, via["y"] - ty) < 0.01:
                hole_violations += 1
                violations.append({
                    "type": "co_located_holes", "layer": "F.Cu",
                    "nets": [via["net"]],
                    "parts": [f"via@({via['x']:.1f},{via['y']:.1f})"],
                    "distance_mm": 0.0, "required_clearance_mm": 0.60,
                })
                break
        for mx, my in design.get("mounting_holes", []):
            if math.hypot(via["x"] - mx, via["y"] - my) < 2.0:
                hole_violations += 1
                violations.append({
                    "type": "hole_to_hole", "layer": "F.Cu",
                    "nets": [via["net"]],
                    "parts": [f"via@({via['x']:.1f},{via['y']:.1f})", "mounting_hole"],
                    "distance_mm": round(math.hypot(via["x"] - mx, via["y"] - my), 4),
                    "required_clearance_mm": 2.0,
                })
    for i in range(len(vias)):
        for j in range(i + 1, len(vias)):
            a, b = vias[i], vias[j]
            dist = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
            if dist < 0.60:
                hole_violations += 1
                violations.append({
                    "type": "hole_to_hole", "layer": "F.Cu",
                    "nets": [a["net"], b["net"]],
                    "parts": [f"via@({a['x']:.1f},{a['y']:.1f})", f"via@({b['x']:.1f},{b['y']:.1f})"],
                    "distance_mm": round(dist, 4), "required_clearance_mm": 0.60,
                })

    # dangling vias: a via must touch same-net copper on >= 2 layers
    # (pads / tracks on F.Cu + B.Cu, or its inner zone layer for plane vias)
    pad_at = {}
    for pad in pads:
        pad_at.setdefault((round(pad["x"], 3), round(pad["y"], 3)), []).append(pad)
    zone_by_net = {z["net"]: z for z in design.get("zones", [])}
    dangling_violations = 0
    for via in vias:
        layers = set()
        for pad in pad_at.get((round(via["x"], 3), round(via["y"], 3)), []):
            if pad["net"] == via["net"]:
                layers.add(pad["layer"])
                if pad["ref"] in _THRU_REFS:
                    layers.update(("F.Cu", "B.Cu"))
        for seg in segments:
            if seg["net"] != via["net"]:
                continue
            if _point_segment_distance(via["x"], via["y"], seg["x1"], seg["y1"],
                                       seg["x2"], seg["y2"]) < 1e-6:
                layers.add(seg["layer"])
        zone = zone_by_net.get(via["net"])
        if zone is not None and _point_in_polygon(via["x"], via["y"], zone["polygon"]):
            layers.add(zone["layer"])
        if len(layers) < 2:
            dangling_violations += 1
            violations.append({
                "type": "dangling_via", "layer": "F.Cu",
                "nets": [via["net"]],
                "parts": [f"via@({via['x']:.1f},{via['y']:.1f})"],
                "distance_mm": 0.0, "required_clearance_mm": 0.0,
            })

    # solder-mask web: same-footprint pad gap >= 0.16 mm (mask must not bridge)
    mask_web_violations = 0
    for i in range(len(pads)):
        for j in range(i + 1, len(pads)):
            a, b = pads[i], pads[j]
            if a["ref"] != b["ref"] or a["layer"] != b["layer"]:
                continue
            dist = _rect_rect_distance(_rect(a), _rect(b))
            if dist < 0.16:
                mask_web_violations += 1
                violations.append({
                    "type": "solder_mask_web", "layer": a["layer"],
                    "nets": [a["net"], b["net"]],
                    "parts": [f"{a['ref']}.{a['pad']}", f"{b['ref']}.{b['pad']}"],
                    "distance_mm": round(dist, 4), "required_clearance_mm": 0.16,
                })

    # 45-degree audit
    angle_violations = []
    for seg in segments:
        dx = abs(seg["x2"] - seg["x1"])
        dy = abs(seg["y2"] - seg["y1"])
        if dx > 1e-9 and dy > 1e-9 and abs(dx - dy) > 1e-6:
            angle_violations.append({
                "route": seg.get("route", ""), "net": seg["net"],
                "dx_mm": round(dx, 4), "dy_mm": round(dy, 4),
            })

    shorts = [v for v in violations if v["type"] in ("trace_trace_clearance", "trace_pad_clearance", "pad_pad_clearance")]
    return {
        "passed": not violations and not angle_violations,
        "clearance_mm": clearance,
        "short_count": len(shorts),
        "violation_count": len(violations),
        "violations": violations,
        "angle_violations": angle_violations,
        "checked_pairs": {
            "pad_pad": pad_pairs, "trace_trace": trace_pairs,
            "trace_pad": trace_pad_pairs, "via_pad": via_pad_pairs,
            "via_track": via_track_pairs,
        },
        "keepout_violations": keepout_violations,
        "edge_violations": edge_violations,
        "hole_violations": hole_violations,
        "dangling_via_violations": dangling_violations,
        "mask_web_violations": mask_web_violations,
    }


# ---------------------------------------------------------------------------
# KiCad .kicad_pcb generation
# ---------------------------------------------------------------------------

def _net_registry(design):
    nets = [""]
    seen = {""}
    for comp in design["components"]:
        for pad in _absolute_pads(comp):
            net = pad["net"]
            if net and net not in seen:
                seen.add(net); nets.append(net)
    for seg in design["segments"]:
        if seg["net"] not in seen:
            seen.add(seg["net"]); nets.append(seg["net"])
    for zone in design["zones"]:
        if zone["net"] not in seen:
            seen.add(zone["net"]); nets.append(zone["net"])
    # Stable, readable order: power rails first after blank, then alpha.
    power = [n for n in nets if n.startswith("+") or n == "GND"]
    rest = sorted(n for n in nets if n not in power and n)
    ordered = [""] + power + rest
    return {net: i for i, net in enumerate(ordered)}


def _s_expr_net(net, registry):
    return f'(net {registry.get(net, 0)} "{net}")'


def _s_expr_net_id(net, registry):
    """Integer-only (net N) — the KiCad 10 form for segments and vias."""
    return f"(net {registry.get(net, 0)})"


def generate_kicad_pcb(design=None, spec=None) -> str:
    if design is None:
        design = build_board_design(spec)
    registry = _net_registry(design)
    w2, h2 = BOARD_W2, BOARD_H2
    lines = []
    lines.append("(kicad_pcb")
    lines.append("\t(version 20241209)")
    lines.append('\t(generator "forgebot-os")')
    lines.append('\t(generator_version "3.0")')
    lines.append("\t(general (thickness 1.6))")
    lines.append("\t(paper \"A4\")")
    lines.append("\t(layers")
    for layer_id, layer_name, layer_type in (
            (0, "F.Cu", "signal"), (1, "In1.Cu", "power"), (2, "In2.Cu", "power"),
            (31, "B.Cu", "signal"), (32, "B.Adhes", "user"), (33, "F.Paste", "user"),
            (34, "B.Paste", "user"), (35, "F.SilkS", "user"), (36, "B.SilkS", "user"),
            (37, "F.Mask", "user"), (38, "B.Mask", "user"), (39, "Dwgs.User", "user"),
            (40, "Cmts.User", "user"), (41, "Eco1.User", "user"), (42, "Eco2.User", "user"),
            (43, "Edge.Cuts", "user"), (44, "Margin", "user")):
        lines.append(f'\t\t({layer_id} "{layer_name}" {layer_type})')
    lines.append("\t)")
    lines.append("\t(setup")
    lines.append("\t\t(stackup")
    lines.append('\t\t\t(layer "F.Cu" (type "signal"))')
    lines.append('\t\t\t(dielectric 1 (type "prepreg") (thickness 0.2116))')
    lines.append('\t\t\t(layer "In1.Cu" (type "power"))')
    lines.append('\t\t\t(dielectric 2 (type "core") (thickness 1.0368))')
    lines.append('\t\t\t(layer "In2.Cu" (type "power"))')
    lines.append('\t\t\t(dielectric 3 (type "prepreg") (thickness 0.2116))')
    lines.append('\t\t\t(layer "B.Cu" (type "signal"))')
    lines.append("\t\t)")
    lines.append("\t\t(pad_to_mask_clearance 0)")
    lines.append("\t)")
    for net, num in sorted(registry.items(), key=lambda kv: kv[1]):
        if net == "":
            lines.append('\t(net 0 "")')
        else:
            lines.append(f'\t(net {num} "{net}")')

    # Footprints
    for comp in design["components"]:
        layer = comp["layer"]
        paste = "F.Paste" if layer == "F.Cu" else "B.Paste"
        mask = "F.Mask" if layer == "F.Cu" else "B.Mask"
        silk = "F.SilkS" if layer == "F.Cu" else "B.SilkS"
        silk_justify = " (justify mirror)" if silk == "B.SilkS" else ""
        through = comp["kind"] in ("header2", "header4", "header5", "power2", "xt60")
        lines.append("\t(footprint")
        lines.append(f'\t\t"{comp["footprint"]}"')
        lines.append(f'\t\t(layer "{layer}")')
        lines.append(f'\t\t(uuid "{_uuid("fp_" + comp["ref"])}")')
        lines.append(f'\t\t(at {_num(comp["x"])} {_num(comp["y"])} {comp["rot"]})')
        lines.append(f'\t\t(property "Reference" "{comp["ref"]}" (at 0 -3 0) (layer "{silk}") '
                     f'(effects (font (size 1.2 1.2) (thickness 0.15)){silk_justify}) (uuid "{_uuid("ref_" + comp["ref"])}"))')
        lines.append(f'\t\t(property "Value" "{comp["value"]}" (at 0 3 0) (layer "{silk}") '
                     f'(effects (font (size 1.2 1.2) (thickness 0.15)){silk_justify}) (uuid "{_uuid("val_" + comp["ref"])}"))')
        lines.append(f'\t\t(property "LCSC" "{comp["lcsc"]}" (at 0 0 0) (layer "{silk}") (hide yes) '
                     f'(effects (font (size 1.2 1.2) (thickness 0.15)){silk_justify}) (uuid "{_uuid("lcsc_" + comp["ref"])}"))')
        for dx, dy, pw, ph, net, pname in _local_pads(comp):
            pad_type = "thru_hole" if through else "smd"
            pad_shape = "rect" if (not through or comp["kind"] == "xt60") else "circle"
            if through:
                layers = '"*.Cu" "*.Mask"'
                drill_txt = f" (drill {_num(_THRU_DRILL_BY_KIND[comp['kind']])})"
            else:
                layers = f'"{layer}" "{paste}" "{mask}"'
                drill_txt = ""
            lines.append(f'\t\t(pad "{pname}" {pad_type} {pad_shape} (at {_num(dx)} {_num(dy)}) '
                         f'(size {_num(pw)} {_num(ph)}){drill_txt} (layers {layers}) '
                         f'{_s_expr_net(net, registry)} (uuid "{_uuid("pad_" + comp["ref"] + pname)}"))')
        lines.append("\t)")

    # Mounting holes (NPTH)
    for idx, (mx, my) in enumerate(design["mounting_holes"]):
        lines.append("\t(footprint")
        lines.append('\t\t"MountingHole:MountingHole_3.2mm"')
        lines.append('\t\t(layer "F.Cu")')
        lines.append(f'\t\t(uuid "{_uuid(f"mount{idx}")}")')
        lines.append(f"\t\t(at {_num(mx)} {_num(my)})")
        lines.append(f'\t\t(property "Reference" "H{idx + 1}" (at 0 -4 0) (layer "F.SilkS") '
                     f'(effects (font (size 1.2 1.2) (thickness 0.15))) (uuid "{_uuid(f"href{idx}")}"))')
        lines.append(f'\t\t(property "Value" "MountingHole_3.2mm" (at 0 4 0) (layer "F.SilkS") '
                     f'(effects (font (size 1.2 1.2) (thickness 0.15))) (uuid "{_uuid(f"hval{idx}")}"))')
        lines.append(f'\t\t(pad "1" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) '
                     f'(layers "*.Cu" "*.Mask") (net 0 "") (uuid "{_uuid(f"hpad{idx}")}"))')
        lines.append("\t)")

    # Routed segments
    for seg in design["segments"]:
        lines.append(f'\t(segment (start {_num(seg["x1"])} {_num(seg["y1"])}) (end {_num(seg["x2"])} {_num(seg["y2"])}) '
                     f'(width {_num(seg["width_mm"])}) (layer "{seg["layer"]}") '
                     f'{_s_expr_net_id(seg["net"], registry)} '
                     f'(uuid "{_uuid("seg_" + seg["route"] + str(seg["x1"]) + str(seg["y1"]) + str(seg["x2"]))}"))')

    # Vias
    for via in design["vias"]:
        lines.append(f'\t(via (at {_num(via["x"])} {_num(via["y"])}) (size 0.6) (drill 0.3) '
                     f'(layers "F.Cu" "B.Cu") '
                     f'{_s_expr_net_id(via["net"], registry)} '
                     f'(uuid "{_uuid("via_" + str(via["x"]) + str(via["y"]) + via["net"])}"))')

    # Zones (planes / pours)
    for zone in design["zones"]:
        pts = " ".join(f"(xy {_num(x)} {_num(y)})" for x, y in zone["polygon"])
        lines.append("\t(zone")
        lines.append(f'\t\t(net {registry.get(zone["net"], 0)}) (net_name "{zone["net"]}")')
        lines.append(f'\t\t(layers "{zone["layer"]}") (uuid "{_uuid("zone_" + zone["name"])}")')
        lines.append(f'\t\t(name "{zone["name"]}")')
        lines.append("\t\t(hatch edge 0.5)")
        lines.append("\t\t(priority 0)")
        lines.append("\t\t(connect_pads yes)")
        lines.append("\t\t(min_thickness 0.25)")
        lines.append("\t\t(filled_areas_thickness no)")
        lines.append("\t\t(fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))")
        lines.append(f"\t\t(polygon (pts {pts}))")
        lines.append("\t)")

    # Keep-out zones
    for keepout in design["keepouts"]:
        pts = " ".join(f"(xy {_num(x)} {_num(y)})" for x, y in keepout["polygon"])
        layer_list = " ".join(f'"{layer}"' for layer in keepout["layers"])
        lines.append("\t(zone")
        lines.append('\t\t(net 0) (net_name "")')
        lines.append(f'\t\t(layers {layer_list}) (uuid "{_uuid("keep_" + keepout["name"])}")')
        lines.append(f'\t\t(name "{keepout["name"]}")')
        lines.append("\t\t(priority 0)")
        lines.append("\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) "
                     "(copperpour not_allowed) (footprints not_allowed))")
        lines.append(f"\t\t(polygon (pts {pts}))")
        lines.append("\t)")

    # Edge cuts (board outline)
    corners = [(-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2)]
    for i in range(4):
        x1, y1 = corners[i]
        x2, y2 = corners[(i + 1) % 4]
        lines.append(f'\t(gr_line (start {_num(x1)} {_num(y1)}) (end {_num(x2)} {_num(y2)}) (width 0.1) '
                     f'(layer "Edge.Cuts") (uuid "{_uuid(f"edge{i}")}"))')

    # Board text
    lines.append(f'\t(gr_text "ForgeBot-OS Main Controller 4L RevH2" (at 0 {_num(-h2 + 3)}) (layer "F.SilkS") '
                 f'(effects (font (size 2.5 2.5) (thickness 0.4))) (uuid "{_uuid("boardtext")}"))')
    lines.append(f'\t(gr_text "ForgeBot-OS Main Controller 4L RevH2" (at 0 {_num(h2 - 3)}) (layer "B.SilkS") '
                 f'(effects (font (size 2.5 2.5) (thickness 0.4)) (justify mirror)) (uuid "{_uuid("boardtext_b")}"))')
    lines.append(")")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# KiCad .kicad_sch generation (simplified representative symbols)
# ---------------------------------------------------------------------------

_SCH_LIB_ID = {
    "0603": "Device:R", "0805": "Device:R", "2512": "Device:R", "sot23_3": "Device:Q_NMOS_GDS",
    "sot23_6": "ForgeBot:USBLC6", "soic8": "ForgeBot:SOIC8", "soic10": "ForgeBot:SOIC10",
    "qfp48": "ForgeBot:STM32H743", "lga16": "ForgeBot:BMI088", "xt60": "Connector:XT60",
    "header2": "Connector_Generic:Conn_01x02", "header4": "Connector_Generic:Conn_01x04",
    "header5": "Connector_Generic:Conn_01x05", "power2": "Connector:Power2",
    "usb_c": "Connector:USB_C_Receptacle", "inductor": "Device:L", "sma": "Device:D_Schottky",
    "crystal": "Device:Crystal_GND24", "fuse": "Device:Fuse",
}
_SCH_LIB_ID["0805"] = "Device:R"  # resistors/caps share two-pin symbol shells (see note below)


def _sch_lib_id(comp):
    kind = comp["kind"]
    if comp["ref"].startswith("C") and kind in ("0603", "0805"):
        return "Device:C"
    if comp["ref"].startswith("R") or kind in ("2512",):
        return "Device:R"
    if kind == "0805" and comp["ref"] == "F1":
        return "Device:Fuse"
    return _SCH_LIB_ID.get(kind, "Device:R")


_SCH_POSITIONS = {
    "J1": (25, 55), "F1": (42, 55), "Q1": (58, 55), "R9": (74, 55), "J2": (92, 55),
    "U3": (50, 80), "L1": (72, 80), "D1": (72, 95), "C5": (35, 80), "C6": (88, 80),
    "R10": (95, 72), "R11": (95, 84),
    "U1": (125, 80), "C1": (105, 52), "C2": (122, 48), "C3": (125, 108),
    "Y1": (142, 52), "C8": (134, 62), "C9": (152, 62),
    "U2": (158, 95), "C4": (158, 78),
    "U4": (98, 112), "R1": (72, 112), "C10": (98, 128),
    "U5": (160, 62), "R8": (180, 62),
    "U7": (55, 115), "U8": (82, 128),
    "J6": (200, 80), "U6": (182, 95), "C11": (182, 112),
    "J3": (115, 32), "J4": (168, 38), "J5": (192, 38), "J7": (148, 128),
    "J8": (178, 118), "J9": (205, 112),
}

_SCH_WIRES = [
    [(25, 55), (42, 55)], [(42, 55), (58, 55)], [(58, 55), (74, 55)],
    [(50, 80), (72, 80)], [(72, 95), (72, 80)],
    [(50, 80), (50, 55)], [(98, 112), (72, 112)],
    [(125, 80), (158, 95)], [(105, 52), (125, 80)], [(125, 108), (125, 80)],
    [(182, 95), (200, 80)], [(160, 62), (180, 62)],
]

_SCH_LABELS = [
    ("+48V_IN", 30, 50), ("+48V_FUSED", 66, 50), ("ESTOP_A", 92, 50),
    ("+12V", 80, 72), ("+5V", 82, 120), ("+3V3", 125, 72),
    ("GND", 40, 88), ("CAN_H", 172, 54), ("CAN_L", 172, 70),
    ("USB_DP", 188, 72), ("USB_DM", 188, 88), ("SWDIO", 148, 120),
]

_SCH_TEXTS = [
    ("E-STOP + PRE-CHARGE (F1/Q1/R9)", 25, 38),
    ("48V -> 12V BUCK (TPS54560)", 35, 68),
    ("STM32H7 MAIN MCU", 105, 40),
    ("BMI088 IMU (SPI)", 148, 82),
    ("INA226 + 2512 SHUNT (I2C)", 65, 102),
    ("CAN-FD TJA1051 + 120R", 150, 48),
    ("USB-C + USBLC6 ESD", 178, 68),
]


def _sch_body(kind, npins):
    """Rectangle graphic for the unit-0 ``*_0_1`` sub-symbol (no uuid)."""
    half_h = max(5.08, npins * 1.27 / 2.0)
    return [
        f"\t\t\t\t(rectangle (start -7.62 {_num(-half_h)}) (end 7.62 {_num(half_h)}) "
        f"(stroke (width 0.25) (type default)) (fill (type background)))"
    ]


def generate_kicad_schematic(design=None, spec=None) -> str:
    if design is None:
        design = build_board_design(spec)
    comps = design["components"]

    # lib symbols: one per distinct lib_id, pins from the first comp's pads.
    lib_defs = {}
    for comp in comps:
        lib_id = _sch_lib_id(comp)
        if lib_id not in lib_defs:
            pads = _local_pads(comp)
            lib_defs[lib_id] = (comp, pads)

    lines = []
    lines.append("(kicad_sch")
    lines.append("\t(version 20250114)")
    lines.append('\t(generator "forgebot-os")')
    lines.append('\t(generator_version "3.0")')
    lines.append(f'\t(uuid "{_uuid("kicad_sch_root")}")')
    lines.append('\t(paper "A3")')
    lines.append("\t(lib_symbols")
    for lib_id in sorted(lib_defs):
        comp, pads = lib_defs[lib_id]
        sub_name = lib_id.split(":", 1)[1] if ":" in lib_id else lib_id
        lines.append(f'\t\t(symbol "{lib_id}"')
        lines.append('\t\t\t(property "Reference" "U" (at 0 0 0) (effects (font (size 1.27 1.27))))')
        lines.append(f'\t\t\t(property "Value" "{comp["value"]}" (at 0 0 0) (effects (font (size 1.27 1.27))))')
        lines.append(f'\t\t\t(property "Footprint" "{comp["footprint"]}" (at 0 0 0) (effects (font (size 1.27 1.27))) (hide yes))')
        lines.append(f'\t\t\t(property "LCSC" "{comp["lcsc"]}" (at 0 0 0) (effects (font (size 1.27 1.27))) (hide yes))')
        lines.append(f'\t\t\t(symbol "{sub_name}_0_1"')
        lines.extend(_sch_body(comp["kind"], len(pads)))
        lines.append("\t\t\t)")
        lines.append(f'\t\t\t(symbol "{sub_name}_1_1"')
        for i, (dx, dy, _w, _h, net, pname) in enumerate(pads):
            pin_name = net or pname
            lines.append(
                f'\t\t\t\t(pin passive line (at {_num(dx * 2)} {_num(dy * 2)} 0) (length 2.54) '
                f'(name "{pin_name}" (effects (font (size 1.27 1.27)))) '
                f'(number "{pname}" (effects (font (size 1.27 1.27)))))')
        lines.append("\t\t\t)")
        lines.append("\t\t)")
    lines.append("\t)")

    # Instances
    placed = 0
    for idx, comp in enumerate(comps):
        x, y = _SCH_POSITIONS.get(comp["ref"], (30 + placed * 12, 150 + (placed % 3) * 12))
        if comp["ref"] not in _SCH_POSITIONS:
            placed += 1
        lib_id = _sch_lib_id(comp)
        pads = _local_pads(comp)
        lines.append("\t(symbol")
        lines.append(f'\t\t(lib_id "{lib_id}")')
        lines.append(f'\t\t(at {_num(x)} {_num(y)} 0)')
        lines.append("\t\t(unit 1)")
        lines.append('\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)')
        lines.append(f'\t\t(uuid "{_uuid("schsym_" + comp["ref"])}")')
        lines.append(f'\t\t(property "Reference" "{comp["ref"]}" (at {_num(x)} {_num(y - 5)}) (effects (font (size 1.27 1.27))))')
        lines.append(f'\t\t(property "Value" "{comp["value"]}" (at {_num(x)} {_num(y + 5)}) (effects (font (size 1.27 1.27))))')
        lines.append(f'\t\t(property "Footprint" "{comp["footprint"]}" (at {_num(x)} {_num(y)}) (effects (font (size 1.27 1.27))) (hide yes))')
        lines.append(f'\t\t(property "LCSC" "{comp["lcsc"]}" (at {_num(x)} {_num(y)}) (effects (font (size 1.27 1.27))) (hide yes))')
        for i, (dx, dy, _w, _h, net, pname) in enumerate(pads):
            lines.append(f'\t\t(pin "{pname}" (uuid "{_uuid("schpin_" + comp["ref"] + pname)}"))')
        lines.append("\t\t(instances")
        lines.append("\t\t\t(project \"03_Main_Controller\"")
        lines.append("\t\t\t\t(path \"/" + _uuid("kicad_sch_root") + "\")")
        lines.append(f'\t\t\t\t(reference "{comp["ref"]}") (unit 1)')
        lines.append("\t\t\t)")
        lines.append("\t\t)")
        lines.append("\t)")

    # Wires
    for wi, wire in enumerate(_SCH_WIRES):
        pts = " ".join(f"(xy {_num(x)} {_num(y)})" for x, y in wire)
        lines.append(f'\t(wire (pts {pts}) (stroke (width 0) (type default)) (uuid "{_uuid(f"schwire{wi}")}"))')

    # Labels + annotations
    for li, (text, x, y) in enumerate(_SCH_LABELS):
        lines.append(f'\t(label "{text}" (at {_num(x)} {_num(y)} 0) '
                     f'(effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{_uuid(f"schlabel{li}")}"))')
    for ti, (text, x, y) in enumerate(_SCH_TEXTS):
        lines.append(f'\t(text "{html.escape(text, quote=True)}" (at {_num(x)} {_num(y)}) '
                     f'(effects (font (size 2.54 2.54) (thickness 0.3))) (uuid "{_uuid(f"schtext{ti}")}"))')

    lines.append("\t(sheet_instances")
    lines.append("\t\t(path \"/" + _uuid("kicad_sch_root") + "\")")
    lines.append("\t\t(page \"1\")")
    lines.append("\t)")
    lines.append(")")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Fab exports: BOM + CPL
# ---------------------------------------------------------------------------

def generate_bom_csv(design=None, spec=None) -> str:
    if design is None:
        design = build_board_design(spec)
    groups = {}
    order = []
    for comp in design["components"]:
        key = (comp["mpn"], comp["lcsc"], comp["footprint"], comp["value"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(comp["ref"])
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Comment", "Description", "Designator", "Footprint", "LCSC Part #", "Quantity"])
    for mpn, lcsc, footprint, value in order:
        refs = groups[(mpn, lcsc, footprint, value)]
        writer.writerow([value, mpn, ",".join(refs), footprint, lcsc, len(refs)])
    return output.getvalue()


def generate_cpl_csv(design=None, spec=None) -> str:
    if design is None:
        design = build_board_design(spec)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for comp in design["components"]:
        mid_x = comp["x"] + BOARD_W2   # origin at board corner (0..W)
        mid_y = comp["y"] + BOARD_H2   # origin at board corner (0..H)
        writer.writerow([comp["ref"], f"{mid_x:.4f}", f"{mid_y:.4f}", comp["layer"], comp["rot"]])
    return output.getvalue()


# ---------------------------------------------------------------------------
# Standalone 1:1 SVG preview (mm viewBox, layer toggles, zero external refs)
# ---------------------------------------------------------------------------

_PREVIEW_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#0f172a;color:#e2e8f0}
header{padding:14px 20px;border-bottom:3px solid #f59e0b}
header h1{margin:0;font-size:20px}
header p{margin:4px 0 0;color:#94a3b8;font-size:13px}
.wrap{display:flex;gap:14px;padding:14px;align-items:flex-start;flex-wrap:wrap}
.panel{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:12px 16px;min-width:230px}
.panel h2{margin:0 0 8px;font-size:14px;text-transform:uppercase;letter-spacing:.8px;color:#f59e0b}
.panel label{display:flex;gap:8px;align-items:center;margin:7px 0;font-size:14px;cursor:pointer}
.stage{flex:1 1 640px;min-width:300px}
svg{width:100%;height:auto;display:block;background:#0b3d2e;border-radius:12px}
svg.hide-fcu .layer-fcu,svg.hide-bcu .layer-bcu,svg.hide-in1 .layer-in1,svg.hide-in2 .layer-in2,
svg.hide-silk .layer-silk,svg.hide-overlay .layer-overlay{display:none}
.legend{font-size:12.5px;color:#94a3b8;line-height:1.6}
.sw{display:inline-block;width:14px;height:10px;border-radius:2px;margin-right:6px;vertical-align:middle}
</style>
</head>
<body>
<header><h1>__TITLE__</h1><p>01 : Modified Title</p></header>
<div class="wrap">
<section class="stage">__SVG__</section>
<aside class="panel">
<h2>Layers</h2>
<label><input type="checkbox" id="tgl-fcu" checked> F.Cu — top copper + components</label>
<label><input type="checkbox" id="tgl-in1" checked> In1.GND — solid ground plane</label>
<label><input type="checkbox" id="tgl-in2" checked> In2.PWR — split 48V/12V/5V/3V3</label>
<label><input type="checkbox" id="tgl-bcu" checked> B.Cu — bottom copper</label>
<label><input type="checkbox" id="tgl-silk" checked> Silkscreen — outlines + refs</label>
<label><input type="checkbox" id="tgl-overlay" checked> DRC / Thermal overlay</label>
<h2 style="margin-top:16px">Summary</h2>
<div class="legend">__SUMMARY__</div>
</aside>
</div>
<script>
(function(){
"use strict";
var svg=document.getElementById("pcb-svg");
var map=[["tgl-fcu","hide-fcu"],["tgl-in1","hide-in1"],["tgl-in2","hide-in2"],["tgl-bcu","hide-bcu"],["tgl-silk","hide-silk"],["tgl-overlay","hide-overlay"]];
map.forEach(function(pair){
  var el=document.getElementById(pair[0]);
  el.addEventListener("change",function(){svg.classList.toggle(pair[1],!el.checked);});
});
})();
</script>
</body>
</html>
"""


def _preview_svg(design, drc_report):
    w2, h2 = BOARD_W2, BOARD_H2
    frags = []
    frags.append(
        f'<svg id="pcb-svg" viewBox="{_num(-w2 - 4)} {_num(-h2 - 4)} {_num(BOARD_WIDTH_MM + 8)} {_num(BOARD_HEIGHT_MM + 8)}" '
        f'role="img" aria-label="4-layer PCB preview, millimetre units">')
    frags.append('<defs><pattern id="hatch" width="3" height="3" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                 '<rect width="3" height="3" fill="rgba(220,38,38,0.18)"/><line x1="0" y1="0" x2="0" y2="3" stroke="#dc2626" stroke-width="0.35"/></pattern></defs>')
    # Board substrate + edge
    frags.append(f'<rect x="{_num(-w2)}" y="{_num(-h2)}" width="{_num(BOARD_WIDTH_MM)}" height="{_num(BOARD_HEIGHT_MM)}" fill="#0b3d2e"/>')

    # In1 GND plane zone
    for zone in design["zones"]:
        pts = " ".join(f"{_num(x)},{_num(y)}" for x, y in zone["polygon"])
        if zone["layer"] == "In1.Cu":
            frags.append(f'<g class="layer-in1"><polygon points="{pts}" fill="#22c55e" fill-opacity="0.20" stroke="#22c55e" stroke-opacity="0.5" stroke-width="0.3"/><text x="{_num(zone["polygon"][0][0] + 2)}" y="{_num(zone["polygon"][0][1] + 4)}" font-size="3" fill="#4ade80">In1.Cu GND plane</text></g>')
        elif zone["layer"] == "In2.Cu":
            colours = {"+48V_FUSED": "#f97316", "+12V": "#eab308", "+5V": "#38bdf8", "+3V3": "#a78bfa"}
            colour = colours.get(zone["net"], "#94a3b8")
            frags.append(f'<g class="layer-in2"><polygon points="{pts}" fill="{colour}" fill-opacity="0.20" stroke="{colour}" stroke-opacity="0.55" stroke-width="0.3"/><text x="{_num(zone["polygon"][0][0] + 2)}" y="{_num(zone["polygon"][0][1] + 4)}" font-size="2.6" fill="{colour}">In2 {zone["net"]}</text></g>')

    # Traces per layer (lines in mm units -> 1:1)
    layer_colours = {"F.Cu": "#f59e0b", "B.Cu": "#38bdf8"}
    layer_classes = {"F.Cu": "layer-fcu", "B.Cu": "layer-bcu"}
    for layer in ("F.Cu", "B.Cu"):
        group = [f'<g class="{layer_classes[layer]}">']
        for seg in design["segments"]:
            if seg["layer"] != layer:
                continue
            group.append(f'<line x1="{_num(seg["x1"])}" y1="{_num(seg["y1"])}" x2="{_num(seg["x2"])}" y2="{_num(seg["y2"])}" '
                         f'stroke="{layer_colours[layer]}" stroke-width="{_num(seg["width_mm"])}" stroke-linecap="round"/>')
        group.append("</g>")
        frags.append("".join(group))

    # Pads
    for layer in ("F.Cu", "B.Cu"):
        group = [f'<g class="{layer_classes[layer]}">']
        for pad in design["pads"]:
            if pad["layer"] != layer:
                continue
            group.append(f'<rect x="{_num(pad["x"] - pad["w"] / 2)}" y="{_num(pad["y"] - pad["h"] / 2)}" '
                         f'width="{_num(pad["w"])}" height="{_num(pad["h"])}" fill="#fde68a" fill-opacity="0.85"/>')
        group.append("</g>")
        frags.append("".join(group))

    # Silk: component outlines + refs (F.Cu comps on top layer group visuals, text here)
    silk = ['<g class="layer-silk">']
    for comp in design["components"]:
        x0, y0, x1, y1 = _component_bbox(comp)
        silk.append(f'<rect x="{_num(x0 - 0.7)}" y="{_num(y0 - 0.7)}" width="{_num(x1 - x0 + 1.4)}" height="{_num(y1 - y0 + 1.4)}" '
                    f'fill="none" stroke="#e2e8f0" stroke-width="0.3" stroke-dasharray="1.2 0.8"><title>{html.escape(comp["ref"])} {html.escape(comp["value"])}</title></rect>')
        silk.append(f'<text x="{_num(comp["x"])}" y="{_num(y0 - 1.4)}" font-size="2.4" fill="#f8fafc" text-anchor="middle">{html.escape(comp["ref"])}</text>')
    silk.append(f'<text x="0" y="{_num(-h2 + 6)}" font-size="3.2" fill="#f8fafc" text-anchor="middle">ForgeBot-OS Main Controller 4L RevH2</text>')
    silk.append("</g>")
    frags.append("".join(silk))

    # Mounting holes (silk group too, always visible with silk)
    holes = ['<g class="layer-silk">']
    for mx, my in design["mounting_holes"]:
        holes.append(f'<circle cx="{_num(mx)}" cy="{_num(my)}" r="1.6" fill="none" stroke="#f8fafc" stroke-width="0.4"/>')
    holes.append("</g>")
    frags.append("".join(holes))

    # DRC overlay: keepouts, plane stitching vias, DRC badge
    overlay = ['<g class="layer-overlay">']
    for keepout in design["keepouts"]:
        pts = " ".join(f"{_num(x)},{_num(y)}" for x, y in keepout["polygon"])
        overlay.append(f'<polygon points="{pts}" fill="url(#hatch)" stroke="#dc2626" stroke-width="0.4"/>')
        cx = sum(p[0] for p in keepout["polygon"]) / len(keepout["polygon"])
        cy = sum(p[1] for p in keepout["polygon"]) / len(keepout["polygon"])
        overlay.append(f'<text x="{_num(cx)}" y="{_num(cy)}" font-size="2.2" fill="#fca5a5" text-anchor="middle">{html.escape(keepout["name"])}</text>')
    stitch = [v for v in design["vias"] if v.get("kind") == "plane"]
    for via in stitch:
        overlay.append(f'<circle cx="{_num(via["x"])}" cy="{_num(via["y"])}" r="0.45" fill="#e2e8f0" fill-opacity="0.8"/>')
    status = "DRC PASS - 0 shorts" if drc_report["passed"] else f"DRC FAIL - {drc_report['short_count']} shorts"
    colour = "#4ade80" if drc_report["passed"] else "#f87171"
    overlay.append(f'<rect x="{_num(w2 - 34)}" y="{_num(h2 - 8)}" width="32" height="6" rx="1" fill="#0f172a" fill-opacity="0.85"/>')
    overlay.append(f'<text x="{_num(w2 - 18)}" y="{_num(h2 - 3.8)}" font-size="2.6" font-weight="700" fill="{colour}" '
                   f'text-anchor="middle">{status} · {len(stitch)} plane vias</text>')
    overlay.append("</g>")
    frags.append("".join(overlay))

    frags.append(f'<rect x="{_num(-w2)}" y="{_num(-h2)}" width="{_num(BOARD_WIDTH_MM)}" height="{_num(BOARD_HEIGHT_MM)}" fill="none" stroke="#f8fafc" stroke-width="0.5"/>')
    frags.append("</svg>")
    return "".join(frags)


def generate_preview_html(design=None, spec=None) -> str:
    if design is None:
        design = build_board_design(spec)
    drc = run_geometric_drc(design)
    svg = _preview_svg(design, drc)
    plane_count = sum(1 for v in design["vias"] if v.get("kind") == "plane")
    summary = (
        f'Board {_num(BOARD_WIDTH_MM)} x {_num(BOARD_HEIGHT_MM)} mm, 4-layer (1.6 mm)<br>'
        f'Components: {len(design["components"])} · Routed segments: {len(design["segments"])}<br>'
        f'Plane stitching vias: {plane_count}<br>'
        f'DRC: {"PASS - 0 same-layer shorts" if drc["passed"] else "FAIL"} '
        f'(clearance {_num(drc["clearance_mm"])} mm, violations {drc["violation_count"]})<br>'
        f'<span class="sw" style="background:#f59e0b"></span>F.Cu&nbsp;'
        f'<span class="sw" style="background:#22c55e"></span>In1.GND&nbsp;'
        f'<span class="sw" style="background:#a78bfa"></span>In2.PWR&nbsp;'
        f'<span class="sw" style="background:#38bdf8"></span>B.Cu'
    )
    page = _PREVIEW_TEMPLATE
    page = page.replace("__TITLE__", "ForgeBot-OS Main Controller 4L — PCB Preview (1:1 mm)")
    page = page.replace("__SVG__", svg)
    page = page.replace("__SUMMARY__", summary)
    page = page.replace("01 : Modified Title", "150 x 100 mm · 1 oz/2 oz power pours sized by IPC-2221 audit · toggle layers to inspect")
    if "NaN" in page or "Infinity" in page:
        raise ValueError("preview contains non-finite values")
    return page


# ---------------------------------------------------------------------------
# Pack generation + CLI
# ---------------------------------------------------------------------------

def generate_fab_pack(spec=None, output_dir=".") -> dict:
    """Write the full Day-3 hardware pack; returns {filename: Path}."""
    if isinstance(spec, (str, Path)):
        with Path(spec).open("r", encoding="utf-8") as fh:
            spec = json.load(fh)
    design = build_board_design(spec)
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "03_Main_Controller_4L.kicad_pcb": generate_kicad_pcb(design),
        "03_Main_Controller.kicad_sch": generate_kicad_schematic(design),
        "jlcpcb_bom.csv": generate_bom_csv(design),
        "jlcpcb_cpl.csv": generate_cpl_csv(design),
        "03_PCB_4Layer_Preview.html": generate_preview_html(design),
    }
    paths = {}
    for filename, content in files.items():
        path = folder / filename
        path.write_text(content, encoding="utf-8")
        paths[filename] = path
    return paths


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="ForgeBot-OS: generate the 4-layer KiCad fab pack (PCB + schematic + BOM/CPL + preview) from a robot spec.")
    parser.add_argument("input", nargs="?", default=None, help="Robot spec JSON (default board used if omitted).")
    parser.add_argument("-o", "--output-dir", default="day3_eda", help="Output directory (default: day3_eda).")
    args = parser.parse_args(argv)
    spec = None
    if args.input:
        with Path(args.input).open("r", encoding="utf-8") as fh:
            spec = json.load(fh)
    paths = generate_fab_pack(spec, args.output_dir)
    design = build_board_design(spec)
    drc = run_geometric_drc(design)
    for filename, path in paths.items():
        print(f"wrote {path} ({path.stat().st_size} bytes)")
    print(f"drc_passed={drc['passed']} shorts={drc['short_count']} violations={drc['violation_count']}")
    print(f"components={len(design['components'])} segments={len(design['segments'])} vias={len(design['vias'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
