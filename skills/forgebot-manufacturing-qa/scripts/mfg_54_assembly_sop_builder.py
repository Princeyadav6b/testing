"""Stage 5.4: Step-by-Step Mechanical & Electrical Assembly SOP (Mode-Aware)."""

def build_assembly_sop(design_spec):
    name = design_spec.get("robot_name", "ForgeBot")
    mode = str(design_spec.get("build_mode", "custom_scratch")).lower()
    if mode == "cots_assemble":
        return [
            f"Step 1 - 3D Print Body & Frame: Print all {name} chassis/enclosure STL parts in PETG/PLA+ and press M3 brass inserts at 210 C.",
            "Step 2 - Bench-Test Bought Online Modules: Power buck converter module alone and dial output trimpot to exact 5.00 V with a multimeter.",
            "Step 3 - Mount Off-the-Shelf Modules: Screw DevKit, motor driver, buck module, and sensor breakouts onto 3D-printed M3 standoffs.",
            "Step 4 - Plug-and-Play Harness Wiring: Connect modules using keyed JST-XH / Dupont / XT60 wires following 03_COTS_Module_Wiring_Guide.md.",
            "Step 5 - Pre-Power Polarity Check: Verify red (+V) and black (GND) on every screw terminal before plugging in battery pack.",
        ]
    return [
        f"Step 1 - Dry-Fit & Heat-Set Inserts: Press all M3 brass inserts flush into {name} enclosure bosses at 210 C; verify 0.25 mm clearance.",
        "Step 2 - Structural Chassis & Actuators: Mount motors/actuators with blue threadlocker; torque M4 fasteners to 1.8 N-m.",
        "Step 3 - PCB Standoff Mounting: Secure custom PCB(s) on M3 brass standoffs; confirm perimeter USB-C/RJ45/microSD ports align with shell cutouts.",
        "Step 4 - Harness Routing & Strain Relief: Route high-current power wires away from I2C/SPI/antenna zones; zip-tie every 40 mm.",
        "Step 5 - Pre-Power Polarity Audit: Visually verify red (+V) and black (GND) on every terminal block before connecting battery or bench PSU.",
    ]
