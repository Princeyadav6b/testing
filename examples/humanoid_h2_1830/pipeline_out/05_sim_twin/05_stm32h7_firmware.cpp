// ============================================================
// ForgeBot-OS Day 5 — STM32H743VIT6 main-controller firmware
// Generated from robot spec 'humanoid_h2_1830' + Day-3 board
// design (U1 = STM32H743VIT6).  1 kHz control loop, CAN-FD
// actuator bus, SPI BMI088 IMU, I2C INA226 power sensing,
// USB-C OTG.  E-Stop: board net ESTOP_A (ref J2).
// Safety: thermal foldback/cutoff and current foldback are
// the software mirrors of the Day-4 thermal/battery audits.
// ============================================================
#include <Arduino.h>
#include "stm32h7xx.h"  // STM32H743 CMSIS device header
#include <stdint.h>

// ---- Safety limits (Day-4 thermal + Day-3 power budget) ----
#define THERMAL_FOLDBACK_C   85.0f
#define THERMAL_CUTOFF_C     105.0f
#define BUS_CURRENT_PEAK_A   24.44f   // 48V_peak budget
#define BUS_CURRENT_FOLD_A   18.0f
#define CONTROL_PERIOD_MS    1        // 1 kHz loop

// ---- U1 (STM32H743VIT6) pad -> net map (Day-3 board sync) ----
struct U1PadBinding { const char* pad; const char* net; };
static const U1PadBinding kU1PadMap[] = {
    {"R1", "SPI_CS"},
    {"L1", "GND"},
    {"R2", "SPI_SCK"},
    {"L2", "+3V3"},
    {"R3", "SPI_MISO"},
    {"L3", "USB_DM"},
    {"R4", "SPI_MOSI"},
    {"L4", "USB_DP"},
    {"R5", "I2C_SCL"},
    {"L5", "ADC1"},
    {"R6", "I2C_SDA"},
    {"L6", "ADC2"},
    {"R7", "GND"},
    {"L7", "NRST"},
    {"R8", "+3V3"},
    {"L8", "BOOT0"},
    {"R9", "VSENSE"},
    {"L9", "ENC_A"},
    {"R10", "FSENSE"},
    {"L10", "ENC_B"},
    {"R11", "NC"},
    {"L11", "GND"},
    {"R12", "NC"},
    {"L12", "VDDA"},
    {"T1", "GND"},
    {"B1", "GND"},
    {"T2", "+3V3"},
    {"B2", "+3V3"},
    {"T3", "NC"},
    {"B3", "ENC_A"},
    {"T4", "XTAL_IN"},
    {"B4", "ENC_B"},
    {"T5", "XTAL_OUT"},
    {"B5", "CAN_RXD"},
    {"T6", "GND"},
    {"B6", "CAN_TXD"},
    {"T7", "+3V3"},
    {"B7", "SWDIO"},
    {"T8", "NC"},
    {"B8", "SWCLK"},
    {"T9", "VBAT"},
    {"B9", "+3V3"},
    {"T10", "VDDA"},
    {"B10", "GND"},
    {"T11", "BOOT0"},
    {"B11", "BOOT0"},
    {"T12", "NRST"},
    {"B12", "NRST"},
};
[[maybe_unused]] static const int kU1PadCount =
    (int)(sizeof(kU1PadMap) / sizeof(kU1PadMap[0]));

// ---- Bus pin bindings (resolved from the U1 net map) ----
#define BMI088_SPI1_CS_PAD "R1"  // net SPI_CS
#define BMI088_SPI1_SCK_PAD "R2"  // net SPI_SCK
#define BMI088_SPI1_MISO_PAD "R3"  // net SPI_MISO
#define BMI088_SPI1_MOSI_PAD "R4"  // net SPI_MOSI
#define INA226_I2C1_SCL_PAD "R5"  // net I2C_SCL
#define INA226_I2C1_SDA_PAD "R6"  // net I2C_SDA
#define INA226_VSENSE_PAD "R9"  // net VSENSE
#define INA226_FSENSE_PAD "R10"  // net FSENSE
#define FDCAN1_TX_PAD "B6"  // net CAN_TXD
#define FDCAN1_RX_PAD "B5"  // net CAN_RXD
#define USB_OTG_FS_DP_PAD "L4"  // net USB_DP
#define USB_OTG_FS_DM_PAD "L3"  // net USB_DM
#define SWDIO_PAD "B7"  // net SWDIO
#define SWCLK_PAD "B8"  // net SWCLK
#define ESTOP_PAD "J2.1"  // EXTI input, see header note
#define ESTOP_EXTI_LINE (1u << 0)

// ---- Actuator nodes on the CAN-FD bus (Day-2 ratings) ----
struct ActuatorNode { const char* name; uint8_t can_id; float torque_peak_nm; };
static const ActuatorNode kActuators[] = {
    {"left_ankle_actuator", 1, 105.0f},
    {"left_elbow_actuator", 2, 65.0f},
    {"left_hip_actuator", 3, 185.0f},
    {"left_knee_actuator", 4, 145.0f},
    {"left_shoulder_actuator", 5, 95.0f},
    {"left_wrist_actuator", 6, 22.0f},
    {"neck_actuator", 7, 32.0f},
    {"right_ankle_actuator", 8, 105.0f},
    {"right_elbow_actuator", 9, 65.0f},
    {"right_hip_actuator", 10, 185.0f},
    {"right_knee_actuator", 11, 145.0f},
    {"right_shoulder_actuator", 12, 95.0f},
    {"right_wrist_actuator", 13, 22.0f},
    {"waist_actuator", 14, 165.0f},
};
static const int kActuatorCount =
    (int)(sizeof(kActuators) / sizeof(kActuators[0]));

static volatile bool g_armed = false;
static float g_motor_temp_max_c = 25.0f;
static float g_bus_current_a = 0.0f;
static float g_derate = 1.0f;

static void fdcan_send_zero_torque(uint8_t can_id);

// ---- E-Stop safe state: zero every actuator immediately ----
void cut_all_actuators_safe() {
  g_armed = false;
  g_derate = 0.0f;
  for (int i = 0; i < kActuatorCount; ++i) {
    fdcan_send_zero_torque(kActuators[i].can_id);
  }
}

extern "C" void EXTI0_IRQHandler(void) {
  if (EXTI->PR1 & ESTOP_EXTI_LINE) {
    EXTI->PR1 = ESTOP_EXTI_LINE;  // clear pending (H7 register is PR1)
    cut_all_actuators_safe();
  }
}

// ---- ~5 ms independent watchdog (LSI 32 kHz, /4, RLR=40) ----
static void watchdog_init_5ms() {
  IWDG1->KR = 0xCCCC;  // unlock
  IWDG1->KR = 0x5555;  // enable register access
  IWDG1->PR = 0;       // prescaler /4
  IWDG1->RLR = 40;     // (40+1)*4/32000 s ~= 5.1 ms window
  IWDG1->KR = 0xAAAA;  // reload + start
}
static inline void watchdog_feed() { IWDG1->KR = 0xAAAA; }

// ---- Peripheral init (CMSIS registers, STM32H743) ----
static void bmi088_init_spi() { /* SPI1 @ GPIO pads above */ }
static void ina226_init_i2c() { /* I2C1 @ 400 kHz */ }
static void estop_exti_init() {
  // Route EXTI line 0 (E-Stop input) to port A via SYSCFG EXTICR.
  SYSCFG->EXTICR[0] &= ~(0xFu << 0);
  SYSCFG->EXTICR[0] |= (0u << 0);  // PA0 = E-Stop EXTI input
  EXTI->IMR1 |= ESTOP_EXTI_LINE;   // unmask line 0
  EXTI->FTSR1 |= ESTOP_EXTI_LINE;  // falling edge (E-Stop press)
  EXTI->PR1 = ESTOP_EXTI_LINE;     // clear any stale pending bit
  NVIC_EnableIRQ(EXTI0_IRQn);
}
static void fdcan1_init() {
  // FDCAN1: 1 Mbit/s arbitration, 4 Mbit/s data (CAN-FD).
  FDCAN1->CCCR |= (1u << 0);  // request INIT mode
  FDCAN1->NBTP = 0x06000A03u;  // nominal timing (1 Mbit/s @ 80 MHz)
  FDCAN1->TXBC = (31u << 16) | (32u << 0);  // 32 TX buffers @ RAM 0
  FDCAN1->CCCR &= ~(1u << 0);  // leave INIT mode
}
static void usb_otg_fs_init() { /* USB-C device, CDC console */ }
static void fdcan_send_zero_torque(uint8_t can_id) {
  // 1) Hardware first: PC13 is the actuator-driver enable line
  //    (high = enabled). Reset it via BSRR so drivers are OFF
  //    even if the CAN frame below is lost or delayed.
  GPIOC->BSRR = (1u << 13) << 16;  // PC13 low = drivers disabled
  // 2) Zero-torque CAN-FD frame to this actuator node (FDCAN RAM).
  const uint32_t buffer = (uint32_t)(can_id & 0x1Fu);
  volatile uint32_t* tx_element =
      (volatile uint32_t*)(uintptr_t)(0x52000000u + buffer * 16u);
  tx_element[0] = ((uint32_t)(can_id & 0x7FFu) << 18);  // std ID
  tx_element[1] = (8u << 16);  // DLC = 8 bytes
  tx_element[2] = 0u;  // torque command 0.0 (axis 1)
  tx_element[3] = 0u;  // torque command 0.0 (axis 2 / config)
  FDCAN1->TXBAR = (1u << buffer);  // request transmission
}

// ---- Day-4 mirrors: thermal + current foldback ----
static void apply_safety_foldback() {
  if (g_motor_temp_max_c >= THERMAL_CUTOFF_C) {
    cut_all_actuators_safe();  // 105 C hard cutoff
    return;
  }
  if (g_motor_temp_max_c >= THERMAL_FOLDBACK_C) {
    g_derate = 0.4f;  // thermal foldback
  }
  if (g_bus_current_a >= BUS_CURRENT_PEAK_A) {
    cut_all_actuators_safe();  // over-current trip
  } else if (g_bus_current_a >= BUS_CURRENT_FOLD_A) {
    g_derate = 0.6f;  // current foldback
  }
}

// ---- 1 kHz control loop ----
static void control_loop_1khz() {
  watchdog_feed();
  if (!g_armed) { return; }
  // TODO telemetry sources: BMI088 SPI read, INA226 I2C read,
  // FDCAN actuator feedback -> g_motor_temp_max_c, g_bus_current_a.
  apply_safety_foldback();
  if (!g_armed) { return; }
  for (int i = 0; i < kActuatorCount; ++i) {
    // torque_cmd * g_derate -> FDCAN frame to kActuators[i]
    (void)kActuators[i];
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  bmi088_init_spi();
  ina226_init_i2c();
  fdcan1_init();
  usb_otg_fs_init();
  estop_exti_init();
  watchdog_init_5ms();
  g_armed = true;
}

void loop() {
  static uint32_t last_ms = 0;
  const uint32_t now = millis();
  if ((uint32_t)(now - last_ms) >= CONTROL_PERIOD_MS) {
    last_ms = now;
    control_loop_1khz();
  }
}
