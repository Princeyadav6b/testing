"""Stage 5.4: Step-by-Step Mechanical & Electrical Assembly SOP."""

def build_assembly_sop(design_spec):
    name = design_spec.get("robot_name", "ForgeBot")
    return [
        f"Step 1 - Dry-Fit & Heat-Set Inserts: Press all M3 brass inserts flush into {name} enclosure bosses at 210 C; verify 0.25 mm clearance.",
        "Step 2 - Structural Chassis & Actuators: Mount motors/actuators with blue threadlocker; torque M4 fasteners to 1.8 N-m.",
        "Step 3 - PCB Standoff Mounting: Secure PCB(s) on M3 brass standoffs; confirm perimeter USB-C/RJ45/microSD ports align with shell cutouts.",
        "Step 4 - Harness Routing & Strain Relief: Route high-current power wires away from I2C/SPI/antenna zones; zip-tie every 40 mm.",
        "Step 5 - Pre-Power Polarity Audit: Visually verify red (+V) and black (GND) on every terminal block before connecting battery or bench PSU.",
    ]
