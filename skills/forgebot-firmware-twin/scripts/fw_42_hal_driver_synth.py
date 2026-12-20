"""Stage 4.2: MCU HAL & Peripheral Driver Synthesizer."""

def render_hal_init(pin_ctx):
    return """// --- Stage 4.2: HAL Peripheral Initialization ---
void hal_init_peripherals() {
  Serial.begin(115200);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  pinMode(PIN_ESTOP, INPUT_PULLUP);
  pinMode(PIN_DIR_L, OUTPUT);
  pinMode(PIN_DIR_R, OUTPUT);
  pinMode(PIN_PWM_L, OUTPUT);
  pinMode(PIN_PWM_R, OUTPUT);
  pinMode(PIN_STATUS_LED, OUTPUT);
  digitalWrite(PIN_STATUS_LED, HIGH);
}
"""
