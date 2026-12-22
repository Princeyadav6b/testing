"""Day 8 — Multi-vendor COTS/custom BOM & sourcing engine (USD + INR).

Aggregates every domain of a robot spec into one purchasable Master
BOM — structural parts from the spec, fasteners from the Day 2
fastener BOM, and the Day 3 LCSC-verified PCBA — with deterministic
unit pricing in **both** USD (LCSC / DigiKey / Mouser) and INR
(Robu.in / Evelta / LCSC) at a caller-supplied FX rate.

Three build modes:

  custom_scratch  Day 3 four-layer KiCad PCBA with verified LCSC
                  C-codes, bare-board fab + SMT assembly lines.
  cots_assemble   No custom SMD board at all: ready-made modules
                  (STM32H743-class devkit, buck modules, motor
                  driver boards, IMU / INA226 breakouts, XT60/JST
                  harness) — zero SMD soldering.  Also emits
                  ``08_COTS_Wiring_Guide.md``.
  hybrid_shield   COTS modules plugged into a simple header-only
                  carrier PCB (plus the wiring guide).

    python3 -m forgebot_core.bom_sourcing_engine \\
        examples/humanoid_h2_1830/robot_spec.json \\
        -o examples/humanoid_h2_1830/day8_bom \\
        --mode cots_assemble --currency INR --fx-inr 84

Exports ``08_Master_BOM.csv`` + ``08_Master_BOM.json`` always, and
``08_COTS_Wiring_Guide.md`` in cots/hybrid modes.  Pure stdlib.
"""

import argparse
import csv
import io
import json
import re
from pathlib import Path

CATEGORIES = [
    "Mechanical",
    "Actuators",
    "Electronics / PCBA",
    "Power & Battery",
    "Compute & Sensors",
    "Fasteners",
]
MODES = ("custom_scratch", "cots_assemble", "hybrid_shield")

_CSV_FIELDS = [
    "line_id", "category", "name", "description", "quantity", "unit",
    "unit_price_usd", "unit_price_inr", "line_total_usd",
    "line_total_inr", "vendor", "vendor_sku", "vendor_usd", "sku_usd",
    "vendor_inr", "sku_inr", "source", "mpn", "lcsc", "notes",
]


import re as _re

_EST_PREFIX_RE = _re.compile(r"^(DGK|MOU|ROBU|EVL|JLC)-")


def _est_ref(sku, lcsc=""):
    """Estimate-only reference for non-LCSC lines (Fix Sprint 1).

    Only verified LCSC C-codes are orderable SKUs.  Every synthetic
    vendor-style reference (DGK-…, ROBU-…, …) is rewritten to
    ``EST-REF-…`` so nobody mistakes it for a real part number.
    """
    sku = str(sku or "")
    if lcsc and _re.fullmatch(r"C\d+", str(lcsc)):
        return str(lcsc)
    if _re.fullmatch(r"C\d+", sku):
        return sku
    core = _EST_PREFIX_RE.sub("", sku) or "LINE"
    return f"EST-REF-{core}"


def _load_spec(spec):
    if isinstance(spec, (str, Path)):
        return json.loads(Path(spec).read_text(encoding="utf-8"))
    return spec


def _r2(value):
    return round(float(value) + 0.0, 2)


def _line(category, name, quantity, unit_price_usd, fx_inr, *,
          description="", unit="pc", vendor_usd="", sku_usd="",
          vendor_inr="", sku_inr="", source="", mpn="", lcsc="",
          notes="", currency="USD"):
    unit_price_usd = _r2(unit_price_usd)
    unit_price_inr = _r2(unit_price_usd * float(fx_inr))
    if str(currency).upper() == "INR":
        vendor, vendor_sku = vendor_inr, sku_inr
    else:
        vendor, vendor_sku = vendor_usd, sku_usd
    return {
        "category": category,
        "name": name,
        "description": description,
        "quantity": int(quantity),
        "unit": unit,
        "unit_price_usd": unit_price_usd,
        "unit_price_inr": unit_price_inr,
        "line_total_usd": _r2(quantity * unit_price_usd),
        "line_total_inr": _r2(quantity * unit_price_inr),
        "vendor": vendor,
        "vendor_sku": vendor_sku,
        "vendor_usd": vendor_usd,
        "sku_usd": sku_usd,
        "vendor_inr": vendor_inr,
        "sku_inr": sku_inr,
        "source": source,
        "mpn": mpn,
        "lcsc": lcsc,
        "notes": notes,
    }


# ----------------------------------------------------------------------
# Deterministic unit pricing (USD base; INR = USD * fx_inr)
# ----------------------------------------------------------------------

def _actuator_unit_usd(rated, peak):
    peak = float(peak or 0)
    if peak >= 150:
        return 185.00
    if peak >= 100:
        return 135.00
    if peak >= 60:
        return 95.00
    if peak >= 40:
        return 68.00
    if peak > 0:
        return 42.00
    return 49.00


def _mechanical_unit_usd(part):
    mass = float(part.get("mass_kg", 0) or 0)
    material = str(part.get("material", "")).lower()
    category = str(part.get("category", "")).lower()
    if "carbon" in material:
        rate, base = 26.0, 8.0
    elif "titanium" in material or "pearl" in material:
        rate, base = 24.0, 7.0
    elif "gunmetal" in material or "aluminium" in material or "aluminum" in material:
        rate, base = 18.0, 6.0
    else:
        rate, base = 14.0, 5.0
    if category == "end_effector":
        base, rate = 49.0, 15.0
    elif category == "shell":
        base = 6.0
    return _r2(base + mass * rate)


def _battery_unit_usd(part):
    return _r2(69.0 + float(part.get("mass_kg", 0) or 0) * 34.0)


def _sensor_unit_usd(part):
    name = str(part.get("name", "")).lower()
    if "lidar" in name:
        return 149.00
    if any(k in name for k in ("camera", "depth", "vision", "stereo")):
        return 89.00
    if "imu" in name or "inertial" in name:
        return 24.00
    if "gps" in name or "gnss" in name or "antenna" in name:
        return 39.00
    if "encoder" in name:
        return 29.00
    return 45.00


def _pcba_unit_usd(comp):
    text = " ".join(str(comp.get(k, "")) for k in ("value", "mpn", "desc")).upper()
    ref = str(comp.get("ref", "")).upper()
    kind = str(comp.get("kind", "")).lower()
    if "STM32H743" in text:
        return 12.80
    if "BMI088" in text:
        return 11.40
    if "INA226" in text:
        return 4.60
    if "TPS54560" in text:
        return 3.90
    if "TJA1051" in text:
        return 3.10
    if "MP2315" in text:
        return 2.20
    if "USB" in text and "ESD" in text or "USBLC6" in text:
        return 1.10
    if "TYPE-C" in text or "USB-C" in text:
        return 0.85
    if "AP2112" in text:
        return 0.65
    if "XT60" in text:
        return 1.80
    if "SRN4018" in text or kind == "inductor":
        return 1.45
    if "RJ45" in text:
        return 2.40
    if "SS54" in text:
        return 0.35
    if "CRYSTAL" in text or ref.startswith("Y"):
        return 0.55
    if ref.startswith("F") and kind == "0805":
        return 0.60
    if kind == "2512":
        return 0.28
    if ref.startswith("C") and ("22UF" in text or "47UF" in text):
        return 0.35
    if ref.startswith("C"):
        return 0.08
    if ref.startswith("R"):
        return 0.04
    if kind.startswith("header") or kind in ("power2", "xt60"):
        return 0.45
    if "AO3400" in text:
        return 0.22
    return 0.50


# ----------------------------------------------------------------------
# Line builders per domain
# ----------------------------------------------------------------------

def _strip_side(name):
    tokens = [t for t in re.split(r"[_\-\s]+", str(name).lower())
              if t and t not in ("left", "right", "front", "rear")]
    return "_".join(tokens) or str(name)


def _actuator_lines(parts, fx_inr, currency):
    groups = {}
    order = []
    for part in parts:
        if str(part.get("category", "")).lower() != "actuator":
            continue
        info = part.get("dof_info") or {}
        rated = info.get("torque_nm_rated")
        peak = info.get("torque_nm_peak")
        key = (rated, peak)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(part)
    lines = []
    for key in order:
        members = groups[key]
        rated, peak = key
        rep = _strip_side(members[0]["name"])
        unit = _actuator_unit_usd(rated, peak)
        sku = f"ACT-{int(float(peak or 0))}NM"
        lines.append(_line(
            "Actuators", f"{rep} actuator (rated {rated} Nm / peak {peak} Nm)",
            len(members), unit, fx_inr, currency=currency,
            description="; ".join(p.get("description", "") for p in members[:2]),
            vendor_usd="DigiKey", sku_usd=f"DGK-{sku}",
            vendor_inr="Robu.in", sku_inr=f"ROBU-{sku}",
            source="spec:" + ",".join(p["name"] for p in members),
            notes=f"qty aggregated from {len(members)} spec actuator(s)"))
    return lines


def _mechanical_lines(parts, fx_inr, currency):
    lines = []
    for part in parts:
        category = str(part.get("category", "")).lower()
        if category not in ("frame", "shell", "end_effector", "structure"):
            continue
        slug = _strip_side(part["name"]).upper().replace("_", "-")[:28]
        lines.append(_line(
            "Mechanical", part["name"], 1, _mechanical_unit_usd(part), fx_inr, currency=currency,
            description=part.get("description", ""),
            vendor_usd="Custom fab (JLCPCB mech partner)",
            sku_usd=f"FAB-{slug}",
            vendor_inr="Local CNC / Robu.in", sku_inr=f"ROBU-{slug}",
            source=f"spec:{part['name']}",
            notes=f"material={part.get('material', '')}, "
                  f"mass={part.get('mass_kg', '')} kg"))
    return lines


def _battery_sensor_lines(parts, fx_inr, currency):
    lines = []
    for part in parts:
        category = str(part.get("category", "")).lower()
        name = str(part.get("name", ""))
        slug = _strip_side(name).upper().replace("_", "-")[:28]
        if category == "battery":
            lines.append(_line(
                "Power & Battery", name, 1, _battery_unit_usd(part), fx_inr, currency=currency,
                description=part.get("description", ""),
                vendor_usd="DigiKey", sku_usd=f"DGK-BAT-{slug}",
                vendor_inr="Robu.in", sku_inr=f"ROBU-BAT-{slug}",
                source=f"spec:{name}"))
        elif category == "sensor":
            lines.append(_line(
                "Compute & Sensors", name, 1, _sensor_unit_usd(part), fx_inr, currency=currency,
                description=part.get("description", ""),
                vendor_usd="Mouser", sku_usd=f"MOU-SEN-{slug}",
                vendor_inr="Evelta", sku_inr=f"EVL-SEN-{slug}",
                source=f"spec:{name}"))
        elif category == "cable":
            lines.append(_line(
                "Power & Battery", f"{name} harness", 1, 18.00, fx_inr, currency=currency,
                description=part.get("description", ""),
                vendor_usd="DigiKey", sku_usd=f"DGK-HAR-{slug}",
                vendor_inr="Robu.in", sku_inr=f"ROBU-HAR-{slug}",
                source=f"spec:{name}"))
    return lines


def _spec_driver_lines(parts, fx_inr, currency):
    """Purchasable driver/ESC spec parts (not PCB envelope placeholders)."""
    lines = []
    count = 0
    for part in parts:
        if str(part.get("category", "")).lower() != "electronics":
            continue
        name = str(part.get("name", ""))
        lowered = name.lower()
        if "pcb" in lowered:
            continue  # envelope placeholder replaced by PCBA / COTS below
        if not any(k in lowered for k in ("driver", "controller", "esc", "inverter")):
            continue
        count += 1
        slug = _strip_side(name).upper().replace("_", "-")[:28]
        lines.append(_line(
            "Electronics / PCBA", name, 1, 29.00, fx_inr, currency=currency,
            description=part.get("description", ""),
            vendor_usd="DigiKey", sku_usd=f"DGK-DRV-{slug}",
            vendor_inr="Robu.in", sku_inr=f"ROBU-DRV-{slug}",
            source=f"spec:{name}"))
    return lines, count


def _fastener_lines(spec, fx_inr, currency):
    from forgebot_core.parametric_cad_engine import audit_mechanical_assembly

    audit = audit_mechanical_assembly(spec)
    by_size = (audit.get("fastener_bom") or {}).get("by_size") or {}
    prices = {"M3": 0.12, "M4": 0.18, "M5": 0.26, "M6": 0.38}
    lines = []
    for size in sorted(by_size):
        entry = by_size[size]
        lines.append(_line(
            "Fasteners", f"{size} socket-head bolts (Class 12.9, threadlocked)",
            int(entry["count"]), prices.get(size, 0.20), fx_inr, currency=currency,
            description=f"pitch {entry.get('pitch_mm')} mm, "
                        f"tightening torque {entry.get('tightening_torque_nm')} Nm",
            vendor_usd="Mouser", sku_usd=f"MOU-{size}-BOLT",
            vendor_inr="Robu.in", sku_inr=f"ROBU-{size}-BOLT",
            source="day2_fastener_bom"))
    if by_size:
        lines.append(_line(
            "Fasteners", "Threadlocker + washer assortment kit", 1, 6.90, fx_inr, currency=currency,
            description="Medium-strength threadlocker and flat/spring washers",
            vendor_usd="DigiKey", sku_usd="DGK-THREADLOCK-KIT",
            vendor_inr="Evelta", sku_inr="EVL-THREADLOCK-KIT",
            source="day2_fastener_bom"))
    return lines


def _custom_pcba_lines(spec, fx_inr, currency):
    from forgebot_core.kicad4layer_engine import build_board_design

    design = build_board_design(spec)
    groups = {}
    order = []
    for comp in design["components"]:
        key = (str(comp.get("lcsc", "")), str(comp.get("mpn", "")),
               str(comp.get("value", "")))
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(comp)
    lines = []
    for key in order:
        members = groups[key]
        lcsc, mpn, value = key
        first = members[0]
        refs = ",".join(m["ref"] for m in members)
        lines.append(_line(
            "Electronics / PCBA", f"{value} ({mpn})", len(members),
            _pcba_unit_usd(first), fx_inr, currency=currency,
            description=first.get("desc", ""),
            vendor_usd="LCSC", sku_usd=lcsc or mpn,
            vendor_inr="LCSC (direct import)", sku_inr=lcsc or mpn,
            source="day3_pcba_bom", mpn=mpn, lcsc=lcsc,
            notes=f"refs: {refs}"))
    lines.append(_line(
        "Electronics / PCBA", "4-layer main controller PCB (150x100 mm, JLCPCB)",
        1, 24.00, fx_inr, currency=currency,
        description="Bare 4-layer board from Day 3 KiCad design",
        vendor_usd="JLCPCB", sku_usd="JLC-4L-150X100",
        vendor_inr="JLCPCB (direct import)", sku_inr="JLC-4L-150X100",
        source="day3_pcba_bom", notes="needs guarded builder order"))
    lines.append(_line(
        "Electronics / PCBA", "SMT PCBA assembly (JLCPCB, Day 3 BOM)",
        1, _r2(18.0 + 0.75 * len(design["components"])), fx_inr, currency=currency,
        description="Turnkey SMT assembly for the Day 3 component set",
        vendor_usd="JLCPCB", sku_usd="JLC-SMT-ASSEMBLY",
        vendor_inr="JLCPCB (direct import)", sku_inr="JLC-SMT-ASSEMBLY",
        source="day3_pcba_bom"))
    return lines


def _cots_module_lines(spec, parts, fx_inr, currency, hybrid=False,
                       spec_driver_count=0):
    actuator_count = sum(
        1 for p in parts if str(p.get("category", "")).lower() == "actuator")
    generic_drivers = max(0, actuator_count - spec_driver_count)
    has_imu_sensor = any("imu" in str(p.get("name", "")).lower()
                         or "inertial" in str(p.get("name", "")).lower()
                         for p in parts)
    lines = []

    def add(category, name, qty, price, desc, sku, notes=""):
        lines.append(_line(
            category, name, qty, price, fx_inr, currency=currency, description=desc,
            vendor_usd="DigiKey", sku_usd=f"DGK-{sku}",
            vendor_inr="Robu.in", sku_inr=f"ROBU-{sku}",
            source="mode:cots_module", notes=notes))

    if hybrid:
        add("Electronics / PCBA", "Header-only carrier PCB (2-layer, JLCPCB)",
            1, 13.90, "Simple carrier shield; modules plug into headers",
            "CARRIER-2L", "no SMD parts on carrier")
        add("Electronics / PCBA", "Pin header + standoff kit", 1, 7.90,
            "2.54 mm headers and M3 standoffs for module mounting", "HDR-KIT")
    add("Electronics / PCBA", "48V to 12V buck converter module (5A)", 1, 14.90,
        "Auxiliary 12V rail from traction battery", "BUCK48-12")
    add("Electronics / PCBA", "12V to 5V buck converter module (3A)", 1, 8.90,
        "Logic/developer rail", "BUCK12-5")
    add("Electronics / PCBA", "5V to 3.3V regulator module", 1, 6.90,
        "Sensor rail", "REG5-33")
    if generic_drivers:
        add("Electronics / PCBA", "Motor driver board (per actuator channel)",
            generic_drivers, 24.90,
            "One driver channel per spec actuator", "DRV-CH")
    add("Electronics / PCBA", "CAN-FD transceiver module", 2, 7.90,
        "Two bus segments, 120 ohm termination onboard/jumpered", "CANFD-MOD")
    add("Electronics / PCBA", "Header wire / jumper kit (Dupont + JST assortment)",
        1, 8.90, "Plug-and-play interconnect, zero SMD soldering", "JMP-KIT")
    add("Power & Battery", "INA226 breakout module (I2C power monitor)", 1, 11.90,
        "Bus voltage/current/power telemetry", "INA226-BRK")
    add("Power & Battery", "XT60 + JST harness kit (pre-crimped)", 1, 17.90,
        "Main power pigtails and signal harness set", "HAR-XT60")
    add("Compute & Sensors", "STM32H743-class development board (main controller)",
        1, 54.90, "Ready-made controller module replacing the custom PCBA",
        "DEV-H743")
    if not has_imu_sensor:
        add("Compute & Sensors", "BMI088/ICM-42688 IMU breakout module", 1, 17.90,
            "6-axis IMU on a breakout board", "IMU-BRK")
    add("Compute & Sensors", "USB-C programming cable (data)", 1, 9.90,
        "Firmware upload and debug console", "USB-C-DATA")
    return lines


# ----------------------------------------------------------------------
# COTS wiring guide
# ----------------------------------------------------------------------

def cots_wiring_guide(spec, bom=None):
    spec = _load_spec(spec)
    mode = (bom or {}).get("build_mode", "cots_assemble")
    actuators = [p for p in spec.get("parts", [])
                 if str(p.get("category", "")).lower() == "actuator"]
    sensors = [p for p in spec.get("parts", [])
               if str(p.get("category", "")).lower() == "sensor"]
    rows = "\n".join(
        f"| DRV-{i + 1} | {p['name']} | CAN_H (yellow) / CAN_L (green) or "
        f"PWM+DIR+EN per driver manual | OUT+ / OUT- twisted pair to motor |"
        for i, p in enumerate(actuators)) or \
        "| DRV-1 | (no spec actuators) | — | — |"
    sensor_rows = "\n".join(
        f"| {p['name']} | per sensor manual (I2C/UART/SPI) | 3V3 red, "
        f"GND black, data twisted away from motor leads |"
        for p in sensors) or "| (none in spec) | — | — |"
    return f"""# ForgeBot-OS COTS Wiring Guide — {spec.get('name', 'robot')}

Build mode: **{mode}**. Every connection below is plug-and-play:
**zero SMD soldering** is required. Use pre-crimped Dupont/JST/XT60 leads.

## Safety first

1. E-Stop loop wired and tested before the battery connects.
2. First power-up from a current-limited bench PSU (start at 0.2 A limit).
3. Main fuse in the +48 V leg, within 50 mm of the battery connector.

## 1. Power entry (battery -> distribution)

| From | To | Wire | Notes |
|---|---|---|---|
| 🔴 Battery + | Main fuse -> distribution +48 V | 🔴 red XT60 pigtail | fuse at battery end |
| ⚫ Battery − | Distribution GND | ⚫ black XT60 pigtail | star ground at distro board |
| 🔴 INA226 VIN+ | Battery + (load side) | 🔴 red | Kelvin sense at module pads |
| ⚫ INA226 GND / VIN− | Load return | ⚫ black | current flows + to − through shunt |

## 2. Regulator chain

| Module | Input | Output | Notes |
|---|---|---|---|
| 48V->12V buck | +48 V / GND | 12 V rail | set 12.0 V before connecting loads |
| 12V->5V buck | 12 V rail | 5 V rail | USB/logic power |
| 5V->3.3V regulator | 5 V rail | 3V3 sensor rail | sensors only, keep motor noise off this rail |

## 3. Controller <-> drivers (CAN-FD bus or step/dir)

| Bus wire | Colour | Termination |
|---|---|---|
| CAN_H | 🟡 yellow | 120 ohm at both physical ends only |
| CAN_L | 🟢 green | stub lengths under 150 mm |
| GND (bus reference) | ⚫ black | twisted with CAN pair |

## 4. Per-actuator driver channels

| Channel | Spec actuator | Signal wiring | Motor wiring |
|---|---|---|---|
{rows}

## 5. Sensors

| Sensor (spec) | Interface | Power / routing |
|---|---|---|
{sensor_rows}

## 6. Bring-up checklist

- [ ] Continuity: no shorts between +48 V, 12 V, 5 V, 3V3 and GND (unpowered)
- [ ] E-Stop cuts driver enable independently of the controller
- [ ] Bench PSU current limit raised in steps: 0.2 A -> 1 A -> full, watching
      INA226 telemetry at each step without unexpected draw
- [ ] CAN bus scans: every driver answers at its configured node ID
- [ ] Each actuator nudged ±2 degrees against its hard stop, direction verified
- [ ] Firmware pin map checked against this guide (one wire at a time)

Generated by forgebot_core.bom_sourcing_engine (Day 8).
"""


# ----------------------------------------------------------------------
# Master BOM assembly
# ----------------------------------------------------------------------

def build_master_bom(spec, mode="custom_scratch", currency="USD",
                     fx_inr=84.0):
    """Build the structured Master BOM dict for one spec and mode."""
    spec = _load_spec(spec)
    if mode not in MODES:
        raise ValueError(f"unknown build mode {mode!r}; expected one of {MODES}")
    currency = str(currency).upper()
    if currency not in ("USD", "INR"):
        raise ValueError(f"unknown currency {currency!r}; expected USD or INR")
    fx_inr = float(fx_inr)
    parts = spec.get("parts", [])

    lines = []
    lines += _mechanical_lines(parts, fx_inr, currency)
    lines += _actuator_lines(parts, fx_inr, currency)

    driver_lines, driver_count = _spec_driver_lines(parts, fx_inr, currency)
    if mode == "custom_scratch":
        lines += _custom_pcba_lines(spec, fx_inr, currency)
        lines += driver_lines
    elif mode == "cots_assemble":
        lines += _cots_module_lines(spec, parts, fx_inr, currency,
                                    hybrid=False,
                                    spec_driver_count=driver_count)
        lines += driver_lines
    else:  # hybrid_shield
        lines += _cots_module_lines(spec, parts, fx_inr, currency,
                                    hybrid=True,
                                    spec_driver_count=driver_count)
        lines += driver_lines

    lines += _battery_sensor_lines(parts, fx_inr, currency)
    lines += _fastener_lines(spec, fx_inr, currency)

    for entry in lines:
        # Tag every non-LCSC reference as estimate-only (Fix Sprint 1).
        entry["sku_usd"] = _est_ref(entry.get("sku_usd", ""), entry.get("lcsc", ""))
        entry["sku_inr"] = _est_ref(entry.get("sku_inr", ""), entry.get("lcsc", ""))
        entry["vendor_sku"] = (entry["sku_inr"] if currency == "INR"
                               else entry["sku_usd"])
        if not entry.get("lcsc"):
            entry["notes"] = ((entry.get("notes", "") + " ").strip()
                              + "[ESTIMATE-ONLY ref — re-verify live SKU before ordering]").strip()
    for index, entry in enumerate(lines, 1):
        entry["line_id"] = f"BOM-{index:03d}"

    categories = {}
    for category in CATEGORIES:
        members = [e for e in lines if e["category"] == category]
        categories[category] = {
            "line_count": len(members),
            "quantity_total": sum(e["quantity"] for e in members),
            "subtotal_usd": _r2(sum(e["line_total_usd"] for e in members)),
            "subtotal_inr": _r2(sum(e["line_total_inr"] for e in members)),
        }
    if mode == "custom_scratch":
        mode_desc = "Custom bare-IC 4-layer PCBA (Day 3 KiCad, JLCPCB)"
    elif mode == "cots_assemble":
        mode_desc = "Ready-made COTS modules, zero SMD soldering"
    else:
        mode_desc = "COTS modules on a header-only carrier shield PCB"

    return {
        "engine": "forgebot_day8_bom_sourcing",
        "spec_name": str(spec.get("name", "")),
        "archetype": str(spec.get("archetype", "")),
        "build_mode": mode,
        "mode_description": mode_desc,
        "currency": currency,
        "fx_inr": fx_inr,
        "part_count": len(parts),
        "total_mass_kg": _r2(sum(float(p.get("mass_kg", 0) or 0) for p in parts)),
        "lines": lines,
        "categories": categories,
        "subtotals_usd": {c: categories[c]["subtotal_usd"] for c in CATEGORIES},
        "subtotals_inr": {c: categories[c]["subtotal_inr"] for c in CATEGORIES},
        "grand_total_usd": _r2(sum(categories[c]["subtotal_usd"] for c in CATEGORIES)),
        "grand_total_inr": _r2(sum(categories[c]["subtotal_inr"] for c in CATEGORIES)),
        "wiring_guide_required": mode in ("cots_assemble", "hybrid_shield"),
        "notes": [
            "USD pricing: LCSC / DigiKey / Mouser / JLCPCB lists.",
            "INR pricing: USD unit price x fx_inr, vendors Robu.in / Evelta / LCSC.",
            "PCB-envelope spec parts are replaced by real PCBA/COTS lines per mode.",
            "SKUs starting EST-REF- are estimate-only references, NOT orderable part numbers; only LCSC C-codes (lcsc column) are verified orderable SKUs. Re-verify live vendor SKUs/prices before ordering.",
        ],
    }


def bom_to_csv(bom) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_CSV_FIELDS)
    writer.writeheader()
    for entry in bom["lines"]:
        writer.writerow({field: entry.get(field, "") for field in _CSV_FIELDS})
    return buffer.getvalue()


def write_day8_pack(spec, output_dir, mode="custom_scratch", currency="USD",
                    fx_inr=84.0):
    """Write 08_Master_BOM.csv/.json (+ wiring guide in COTS modes).

    Returns (paths_dict, bom_dict).
    """
    bom = build_master_bom(spec, mode=mode, currency=currency, fx_inr=fx_inr)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    csv_path = out_dir / "08_Master_BOM.csv"
    csv_path.write_text(bom_to_csv(bom), encoding="utf-8", newline="")
    paths["csv"] = csv_path
    json_path = out_dir / "08_Master_BOM.json"
    json_path.write_text(json.dumps(bom, indent=2, sort_keys=True),
                         encoding="utf-8")
    paths["json"] = json_path
    if bom["wiring_guide_required"]:
        guide_path = out_dir / "08_COTS_Wiring_Guide.md"
        guide_path.write_text(cots_wiring_guide(_load_spec(spec), bom),
                              encoding="utf-8")
        paths["wiring_guide"] = guide_path
    return paths, bom


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="bom_sourcing_engine",
        description="ForgeBot-OS Day 8 multi-vendor BOM & sourcing engine.")
    parser.add_argument("spec", help="robot_spec.json path")
    parser.add_argument("-o", "--output-dir", default="day8_bom",
                        help="output directory (default: day8_bom)")
    parser.add_argument("--mode", default="custom_scratch", choices=list(MODES))
    parser.add_argument("--currency", default="USD", choices=["USD", "INR"])
    parser.add_argument("--fx-inr", type=float, default=84.0,
                        help="INR per USD (default: 84.0)")
    args = parser.parse_args(argv)
    spec = _load_spec(args.spec)
    paths, bom = write_day8_pack(spec, args.output_dir, mode=args.mode,
                                 currency=args.currency, fx_inr=args.fx_inr)
    print(f"robot={bom['spec_name']} mode={bom['build_mode']} "
          f"lines={len(bom['lines'])} mass={bom['total_mass_kg']}kg")
    for category in CATEGORIES:
        sub = bom["categories"][category]
        print(f"  {category}: ${sub['subtotal_usd']} / "
              f"Rs{sub['subtotal_inr']} ({sub['line_count']} lines)")
    print(f"grand_total_usd={bom['grand_total_usd']} "
          f"grand_total_inr={bom['grand_total_inr']} fx={bom['fx_inr']}")
    for kind, path in paths.items():
        print(f"wrote {kind}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
