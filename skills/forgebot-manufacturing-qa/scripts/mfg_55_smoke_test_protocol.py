"""Stage 5.5: Current-Limited Bench PSU Smoke-Test & Rail Verification."""

def build_smoke_test_steps():
    return [
        {"step": "1. Dead-Short Continuity Check", "method": "Multimeter Ohms mode (power OFF)", "pass_criteria": "VIN-GND > 500 Ohm, 5V-GND > 200 Ohm, 3V3-GND > 200 Ohm"},
        {"step": "2. Current-Limited Power-Up", "method": "Bench PSU set to nominal V, current limit 0.30 A", "pass_criteria": "No current-limit trip, thermal camera / finger check < 40 C"},
        {"step": "3. Power Rail Regulation", "method": "Multimeter DC Volts on TP_5V & TP_3V3", "pass_criteria": "5.00 V (+/- 3%), 3.30 V (+/- 2%), ripple < 50 mVpp"},
        {"step": "4. MCU Enumeration & Flash", "method": "USB-C cable to host PC", "pass_criteria": "COM/ttyACM port detected; Stage 4 firmware flashes cleanly"},
        {"step": "5. Actuator & E-Stop Test", "method": "Raise PSU limit to 2.0 A; trigger E-Stop button", "pass_criteria": "PWM drops to 0 within 10 ms; watchdog trips after 300 ms silence"},
    ]
