"""Stage 4.6: PlatformIO Build Configuration Generator."""

def build_platformio_ini(fw_spec):
    mcu = str(fw_spec.get("mcu", "ESP32-S3")).upper()
    if "STM32" in mcu:
        env_name, platform, board, fw = "stm32f4", "ststm32", "blackpill_f411ce", "arduino"
    elif "RP2040" in mcu:
        env_name, platform, board, fw = "rp2040", "raspberrypi", "pico", "arduino"
    else:
        env_name, platform, board, fw = "esp32s3", "espressif32", "esp32-s3-devkitc-1", "arduino"
    return f"""; ForgeBot-OS v8.0 Stage 4.6 - PlatformIO Configuration
[env:{env_name}]
platform = {platform}
board = {board}
framework = {fw}
monitor_speed = 115200
build_flags =
    -DFORGEBOT_V8=1
    -DCORE_DEBUG_LEVEL=1
lib_deps =
    robtillaart/INA226@^0.6.0
    adafruit/Adafruit BNO08x@^1.2.5
"""
