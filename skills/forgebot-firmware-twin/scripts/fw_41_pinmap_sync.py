"""Stage 4.1: Pinmap & Hardware Bus Synchronizer (Circuit -> Firmware)."""

def extract_pinmap(fw_spec, circuit_spec):
    pins = dict(fw_spec.get("pins", {}))
    defaults = {
        "PIN_ESTOP": 4,
        "PIN_I2C_SDA": 8,
        "PIN_I2C_SCL": 9,
        "PIN_UART_TX": 43,
        "PIN_UART_RX": 44,
        "PIN_PWM_L": 12,
        "PIN_DIR_L": 13,
        "PIN_PWM_R": 14,
        "PIN_DIR_R": 15,
        "PIN_STATUS_LED": 48,
    }
    for k, v in defaults.items():
        pins.setdefault(k, v)
    # Extract extra signal hints from circuit_spec harnesses/nets
    net_names = []
    for b in circuit_spec.get("boards", [circuit_spec]):
        for c in b.get("connections", []):
            net = str(c.get("net", "")).upper()
            if net and net not in net_names:
                net_names.append(net)
    mcu = fw_spec.get("mcu", "ESP32-S3-WROOM-1")
    return {"mcu": mcu, "pins": pins, "nets": net_names[:24]}

def render_pin_defines(pin_ctx):
    lines = ["// --- Stage 4.1: Pin-Synced Hardware Mapping ---"]
    lines.append(f"// Target MCU: {pin_ctx['mcu']}")
    for k, v in pin_ctx["pins"].items():
        lines.append(f"#define {k:<18} {v}")
    return "\n".join(lines)
