"""Stage 0.2: Ready-Made Online COTS Electronics Module Catalog."""

COTS_CATALOG = {
    "mcu": {
        "module_name": "ESP32-S3-DevKitC-1 (USB-C Ready-Made Dev Board)",
        "footprint_mm": [28.0, 63.0],
        "mount": "Dual 2.54mm Female Pin Header Sockets / M2.5 cradle",
        "wiring": "Plug-in 2.54mm Dupont / JST-XH harness (zero SMD soldering)",
        "search_query": "ESP32-S3 DevKitC-1 board buy online",
    },
    "buck": {
        "module_name": "LM2596S / XL4015 Adjustable DC-DC Buck Module (Pre-Assembled)",
        "footprint_mm": [43.0, 21.0],
        "mount": "2x M3 standoff holes (diagonal)",
        "wiring": "Screw terminals IN+/IN-/OUT+/OUT- (16 AWG silicone wire)",
        "search_query": "LM2596 XL4015 DC-DC buck converter module buy online",
    },
    "motor_driver": {
        "module_name": "TB6612FNG / BTS7960 Ready-Made Motor Driver Module",
        "footprint_mm": [20.5, 20.5],
        "mount": "2x M3 bosses or 2.54mm header socket",
        "wiring": "Screw terminals for motor power + 2.54mm PWM/DIR jumper wires",
        "search_query": "TB6612FNG BTS7960 motor driver module buy online",
    },
    "sensor": {
        "module_name": "BNO085 / MPU6050 + INA226 I2C Sensor Breakout Modules",
        "footprint_mm": [25.0, 20.0],
        "mount": "2x M3 heat-set insert bosses",
        "wiring": "4-pin I2C STEMMA QT / JST-SH or Dupont (VCC, GND, SDA, SCL)",
        "search_query": "MPU6050 BNO085 INA226 breakout module buy online",
    },
    "power_bms": {
        "module_name": "3S 20A LiPo/18650 BMS Protection Board + XT60 Pigtail",
        "footprint_mm": [59.0, 20.0],
        "mount": "3D-printed battery bay clip + kapton tape",
        "wiring": "Pre-soldered XT60 + balance JST-XH connector",
        "search_query": "3S 20A BMS board XT60 connector buy online",
    },
}


def map_component_to_cots(comp):
    kind = str(comp.get("kind", "")).lower()
    name = str(comp.get("name", "")).lower()
    if kind in ("mcu", "sbc") or "esp32" in name or "stm32" in name:
        return COTS_CATALOG["mcu"]
    if kind in ("buck", "ldo", "pmic") or "buck" in name or "5v" in name or "1117" in name:
        return COTS_CATALOG["buck"]
    if "motor" in kind or "drv" in name or "hbridge" in kind or "esc" in name:
        return COTS_CATALOG["motor_driver"]
    if "bms" in name or "battery" in kind:
        return COTS_CATALOG["power_bms"]
    return COTS_CATALOG["sensor"]
