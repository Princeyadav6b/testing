#!/usr/bin/env python3
"""
Stage 3.1b: Intelligent Best-In-Class Robotics Component & Circuit Architect (v9.6).
Automatically selects optimal real-world production ICs, power stages, protection devices,
sensors, and industrial connectors for each robot class (Rover/AMR, Cobot Arm, Drone, Hub)
instead of repeating minimal generic parts.
"""


def build_pro_circuit_spec(robot_name="ForgeRover-X9 Tactical AMR", archetype="rover", build_mode="custom_scratch"):
    arch = str(archetype or "rover").lower()

    if arch in ("rover", "amr", "ugv"):
        comps = [
            # Power Entry & Protection
            {"id": "J_BAT", "ref": "J1", "name": "AMASS XT60 24V Battery", "category": "power", "pins": ["VBAT", "GND"]},
            {"id": "D_TVS", "ref": "D1", "name": "SMBJ28A Surge TVS", "category": "power", "pins": ["VBAT", "GND"]},
            {"id": "Q_ESTOP", "ref": "Q1", "name": "IRF3205 E-Stop MOSFET Cutoff", "category": "power", "pins": ["GATE", "VBAT", "VBAT_SW"]},
            {"id": "C_BULK1", "ref": "C1", "name": "470uF 35V Electrolytic", "category": "power", "pins": ["VBAT_SW", "GND"]},
            {"id": "U_INA", "ref": "U1", "name": "INA226 Current Power Monitor", "category": "power", "pins": ["VBAT_SW", "GND", "SDA", "SCL"]},
            {"id": "U_BUCK5", "ref": "U2", "name": "TPS54560 24V-5V 5A Buck", "category": "power", "pins": ["VBAT_SW", "5V", "GND", "EN"]},
            {"id": "U_BUCK33", "ref": "U3", "name": "TPS62130 5V-3V3 3A Buck", "category": "power", "pins": ["5V", "3V3", "GND", "EN"]},
            # Compute, Control & Telemetry
            {"id": "U_MCU", "ref": "U4", "name": "STM32H743VIT6 LQFP64 MCU", "category": "control", "pins": ["3V3", "GND", "CAN_TX", "CAN_RX", "SDA", "SCL", "PWM_FL", "PWM_FR", "PWM_RL", "PWM_RR", "SWDIO", "SWCLK"]},
            {"id": "U_ESP", "ref": "U5", "name": "ESP32-S3-WROOM-1 Telemetry", "category": "control", "pins": ["3V3", "GND", "UART_TX", "UART_RX", "USB_DP", "USB_DN"]},
            {"id": "U_IMU", "ref": "U6", "name": "ICM-42688-P 6-Axis IMU", "category": "sensor", "pins": ["3V3", "GND", "SDA", "SCL", "INT1", "INT2"]},
            {"id": "U_CAN", "ref": "U7", "name": "SN65HVD230 CAN-FD Transceiver", "category": "comm", "pins": ["3V3", "GND", "CAN_TX", "CAN_RX", "CANH", "CANL"]},
            # Dual Industrial Motor Drivers (4WD)
            {"id": "U_DRV1", "ref": "U8", "name": "DRV8874 Dual H-Bridge Front", "category": "actuation", "pins": ["VBAT_SW", "GND", "PWM_FL", "PWM_FR", "M_FL_A", "M_FL_B", "M_FR_A", "M_FR_B"]},
            {"id": "U_DRV2", "ref": "U9", "name": "DRV8874 Dual H-Bridge Rear", "category": "actuation", "pins": ["VBAT_SW", "GND", "PWM_RL", "PWM_RR", "M_RL_A", "M_RL_B", "M_RR_A", "M_RR_B"]},
            # Perimeter I/O, Sensors, Debug & Safety
            {"id": "J_USB", "ref": "J2", "name": "USB-C Telemetry & Flash", "category": "comm", "pins": ["5V", "GND", "USB_DP", "USB_DN"]},
            {"id": "J_ETH", "ref": "J3", "name": "RJ45 Ethernet 3D LiDAR", "category": "comm", "pins": ["TXP", "TXN", "RXP", "RXN", "GND", "3V3"]},
            {"id": "J_SD", "ref": "J4", "name": "microSD Telemetry Blackbox", "category": "storage", "pins": ["3V3", "GND", "SPI_CLK", "SPI_MOSI", "SPI_MISO", "SPI_CS"]},
            {"id": "J_CAN", "ref": "J5", "name": "JST-XH CAN-FD Expansion", "category": "comm", "pins": ["5V", "GND", "CANH", "CANL"]},
            {"id": "J_MFRONT", "ref": "J6", "name": "JST-XH Front Motors & Enc", "category": "actuation", "pins": ["M_FL_A", "M_FL_B", "M_FR_A", "M_FR_B", "3V3", "GND"]},
            {"id": "J_MREAR", "ref": "J7", "name": "JST-XH Rear Motors & Enc", "category": "actuation", "pins": ["M_RL_A", "M_RL_B", "M_RR_A", "M_RR_B", "3V3", "GND"]},
            {"id": "J_SWD", "ref": "J8", "name": "SWD 2x5 ARM Debug Port", "category": "debug", "pins": ["3V3", "SWDIO", "GND", "SWCLK"]},
            {"id": "BZ_ALM", "ref": "BZ1", "name": "Piezo Buzzer E-Stop Alarm", "category": "ui", "pins": ["5V", "GND"]},
            {"id": "SW_ADDR", "ref": "SW1", "name": "DIP-4 Node ID Switch", "category": "ui", "pins": ["GND", "3V3"]},
        ]
        wires = [
            {"from": "J_BAT.VBAT", "to": "D_TVS.VBAT", "net": "VBAT", "width_mm": 1.2},
            {"from": "J_BAT.VBAT", "to": "Q_ESTOP.VBAT", "net": "VBAT", "width_mm": 1.2},
            {"from": "Q_ESTOP.VBAT_SW", "to": "C_BULK1.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
            {"from": "Q_ESTOP.VBAT_SW", "to": "U_INA.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
            {"from": "U_INA.VBAT_SW", "to": "U_BUCK5.VBAT_SW", "net": "VBAT_SW", "width_mm": 0.8},
            {"from": "U_INA.VBAT_SW", "to": "U_DRV1.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
            {"from": "U_INA.VBAT_SW", "to": "U_DRV2.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
            {"from": "U_BUCK5.5V", "to": "U_BUCK33.5V", "net": "5V", "width_mm": 0.6},
            {"from": "U_BUCK5.5V", "to": "J_USB.5V", "net": "5V", "width_mm": 0.5},
            {"from": "U_BUCK5.5V", "to": "J_CAN.5V", "net": "5V", "width_mm": 0.5},
            {"from": "U_BUCK5.5V", "to": "BZ_ALM.5V", "net": "5V", "width_mm": 0.4},
            {"from": "U_BUCK33.3V3", "to": "U_MCU.3V3", "net": "3V3", "width_mm": 0.45},
            {"from": "U_BUCK33.3V3", "to": "U_ESP.3V3", "net": "3V3", "width_mm": 0.45},
            {"from": "U_BUCK33.3V3", "to": "U_IMU.3V3", "net": "3V3", "width_mm": 0.35},
            {"from": "U_BUCK33.3V3", "to": "U_CAN.3V3", "net": "3V3", "width_mm": 0.35},
            {"from": "U_BUCK33.3V3", "to": "J_SD.3V3", "net": "3V3", "width_mm": 0.35},
            {"from": "U_BUCK33.3V3", "to": "J_SWD.3V3", "net": "3V3", "width_mm": 0.3},
            {"from": "U_MCU.SDA", "to": "U_IMU.SDA", "net": "I2C_SDA", "width_mm": 0.25},
            {"from": "U_MCU.SDA", "to": "U_INA.SDA", "net": "I2C_SDA", "width_mm": 0.25},
            {"from": "U_MCU.SCL", "to": "U_IMU.SCL", "net": "I2C_SCL", "width_mm": 0.25},
            {"from": "U_MCU.SCL", "to": "U_INA.SCL", "net": "I2C_SCL", "width_mm": 0.25},
            {"from": "U_MCU.CAN_TX", "to": "U_CAN.CAN_TX", "net": "CAN_TX", "width_mm": 0.25},
            {"from": "U_MCU.CAN_RX", "to": "U_CAN.CAN_RX", "net": "CAN_RX", "width_mm": 0.25},
            {"from": "U_CAN.CANH", "to": "J_CAN.CANH", "net": "CANH", "width_mm": 0.3},
            {"from": "U_CAN.CANL", "to": "J_CAN.CANL", "net": "CANL", "width_mm": 0.3},
            {"from": "U_MCU.PWM_FL", "to": "U_DRV1.PWM_FL", "net": "PWM_FL", "width_mm": 0.25},
            {"from": "U_MCU.PWM_FR", "to": "U_DRV1.PWM_FR", "net": "PWM_FR", "width_mm": 0.25},
            {"from": "U_MCU.PWM_RL", "to": "U_DRV2.PWM_RL", "net": "PWM_RL", "width_mm": 0.25},
            {"from": "U_MCU.PWM_RR", "to": "U_DRV2.PWM_RR", "net": "PWM_RR", "width_mm": 0.25},
            {"from": "U_DRV1.M_FL_A", "to": "J_MFRONT.M_FL_A", "net": "M_FL_A", "width_mm": 0.8},
            {"from": "U_DRV1.M_FR_A", "to": "J_MFRONT.M_FR_A", "net": "M_FR_A", "width_mm": 0.8},
            {"from": "U_DRV2.M_RL_A", "to": "J_MREAR.M_RL_A", "net": "M_RL_A", "width_mm": 0.8},
            {"from": "U_DRV2.M_RR_A", "to": "J_MREAR.M_RR_A", "net": "M_RR_A", "width_mm": 0.8},
            {"from": "U_ESP.USB_DP", "to": "J_USB.USB_DP", "net": "USB_DP", "width_mm": 0.25},
            {"from": "U_ESP.USB_DN", "to": "J_USB.USB_DN", "net": "USB_DN", "width_mm": 0.25},
            {"from": "U_MCU.SWDIO", "to": "J_SWD.SWDIO", "net": "SWDIO", "width_mm": 0.25},
            {"from": "U_MCU.SWCLK", "to": "J_SWD.SWCLK", "net": "SWCLK", "width_mm": 0.25},
        ]
        return {"name": f"{robot_name} Mainboard", "robot_name": robot_name, "archetype": "rover", "build_mode": build_mode, "components": comps, "wires": wires}

    # Cobot / 6-DOF Industrial Arm Controller
    comps = [
        {"id": "J_PWR", "ref": "J1", "name": "24V Industrial Power Terminal", "category": "power", "pins": ["VBAT", "GND"]},
        {"id": "D_TVS", "ref": "D1", "name": "SMBJ28A Surge TVS", "category": "power", "pins": ["VBAT", "GND"]},
        {"id": "Q_ESTOP", "ref": "Q1", "name": "IRF3205 E-Stop Safety MOSFET", "category": "power", "pins": ["GATE", "VBAT", "VBAT_SW"]},
        {"id": "Q_VAC", "ref": "Q2", "name": "IRLR2905 Vacuum Valve MOSFET", "category": "actuation", "pins": ["VALVE_EN", "VBAT_SW", "VALVE_OUT"]},
        {"id": "C_BULK", "ref": "C1", "name": "470uF 35V Electrolytic", "category": "power", "pins": ["VBAT_SW", "GND"]},
        {"id": "U_INA", "ref": "U1", "name": "INA226 Current Power Monitor", "category": "power", "pins": ["VBAT_SW", "GND", "SDA", "SCL"]},
        {"id": "U_BUCK5", "ref": "U2", "name": "TPS54560 24V-5V Buck", "category": "power", "pins": ["VBAT_SW", "5V", "GND", "EN"]},
        {"id": "U_BUCK33", "ref": "U3", "name": "TPS62130 5V-3V3 Buck", "category": "power", "pins": ["5V", "3V3", "GND", "EN"]},
        {"id": "U_MCU", "ref": "U4", "name": "STM32G474RET6 LQFP64 FOC MCU", "category": "control", "pins": ["3V3", "GND", "CAN_TX", "CAN_RX", "SDA", "SCL", "VALVE_EN", "SWDIO", "SWCLK"]},
        {"id": "U_CAN1", "ref": "U5", "name": "SN65HVD230 CAN-FD Bus A", "category": "comm", "pins": ["3V3", "GND", "CAN_TX", "CAN_RX", "CANH", "CANL"]},
        {"id": "U_IMU", "ref": "U6", "name": "ICM-42688-P Base IMU", "category": "sensor", "pins": ["3V3", "GND", "SDA", "SCL"]},
        {"id": "J_USB", "ref": "J2", "name": "USB-C Host Link", "category": "comm", "pins": ["5V", "GND", "USB_DP", "USB_DN"]},
        {"id": "J_ETH", "ref": "J3", "name": "RJ45 EtherCAT / ROS2 LAN", "category": "comm", "pins": ["TXP", "TXN", "RXP", "RXN", "GND", "3V3"]},
        {"id": "J_ARM1", "ref": "J4", "name": "JST-XH J1-J3 CAN Daisy-Chain", "category": "actuation", "pins": ["VBAT_SW", "GND", "CANH", "CANL"]},
        {"id": "J_ARM2", "ref": "J5", "name": "JST-XH J4-J6 Wrist CAN", "category": "actuation", "pins": ["VBAT_SW", "GND", "CANH", "CANL"]},
        {"id": "J_VAC", "ref": "J6", "name": "JST-XH Pneumatic Solenoid", "category": "actuation", "pins": ["VBAT_SW", "VALVE_OUT"]},
        {"id": "J_SWD", "ref": "J7", "name": "SWD 2x5 ARM Debug", "category": "debug", "pins": ["3V3", "SWDIO", "GND", "SWCLK"]},
        {"id": "BZ_ALM", "ref": "BZ1", "name": "Piezo Buzzer Safety Alarm", "category": "ui", "pins": ["5V", "GND"]},
    ]
    wires = [
        {"from": "J_PWR.VBAT", "to": "D_TVS.VBAT", "net": "VBAT", "width_mm": 1.2},
        {"from": "J_PWR.VBAT", "to": "Q_ESTOP.VBAT", "net": "VBAT", "width_mm": 1.2},
        {"from": "Q_ESTOP.VBAT_SW", "to": "C_BULK.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
        {"from": "Q_ESTOP.VBAT_SW", "to": "U_INA.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
        {"from": "U_INA.VBAT_SW", "to": "U_BUCK5.VBAT_SW", "net": "VBAT_SW", "width_mm": 0.8},
        {"from": "U_INA.VBAT_SW", "to": "J_ARM1.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
        {"from": "U_INA.VBAT_SW", "to": "J_ARM2.VBAT_SW", "net": "VBAT_SW", "width_mm": 1.0},
        {"from": "U_BUCK5.5V", "to": "U_BUCK33.5V", "net": "5V", "width_mm": 0.6},
        {"from": "U_BUCK5.5V", "to": "J_USB.5V", "net": "5V", "width_mm": 0.5},
        {"from": "U_BUCK5.5V", "to": "BZ_ALM.5V", "net": "5V", "width_mm": 0.4},
        {"from": "U_BUCK33.3V3", "to": "U_MCU.3V3", "net": "3V3", "width_mm": 0.45},
        {"from": "U_BUCK33.3V3", "to": "U_CAN1.3V3", "net": "3V3", "width_mm": 0.35},
        {"from": "U_BUCK33.3V3", "to": "U_IMU.3V3", "net": "3V3", "width_mm": 0.35},
        {"from": "U_MCU.SDA", "to": "U_INA.SDA", "net": "I2C_SDA", "width_mm": 0.25},
        {"from": "U_MCU.SDA", "to": "U_IMU.SDA", "net": "I2C_SDA", "width_mm": 0.25},
        {"from": "U_MCU.SCL", "to": "U_INA.SCL", "net": "I2C_SCL", "width_mm": 0.25},
        {"from": "U_MCU.SCL", "to": "U_IMU.SCL", "net": "I2C_SCL", "width_mm": 0.25},
        {"from": "U_MCU.CAN_TX", "to": "U_CAN1.CAN_TX", "net": "CAN_TX", "width_mm": 0.25},
        {"from": "U_MCU.CAN_RX", "to": "U_CAN1.CAN_RX", "net": "CAN_RX", "width_mm": 0.25},
        {"from": "U_CAN1.CANH", "to": "J_ARM1.CANH", "net": "CANH", "width_mm": 0.3},
        {"from": "U_CAN1.CANL", "to": "J_ARM1.CANL", "net": "CANL", "width_mm": 0.3},
        {"from": "U_CAN1.CANH", "to": "J_ARM2.CANH", "net": "CANH", "width_mm": 0.3},
        {"from": "U_CAN1.CANL", "to": "J_ARM2.CANL", "net": "CANL", "width_mm": 0.3},
        {"from": "U_MCU.VALVE_EN", "to": "Q_VAC.VALVE_EN", "net": "VALVE_EN", "width_mm": 0.25},
        {"from": "Q_VAC.VALVE_OUT", "to": "J_VAC.VALVE_OUT", "net": "VALVE_OUT", "width_mm": 0.6},
        {"from": "U_MCU.SWDIO", "to": "J_SWD.SWDIO", "net": "SWDIO", "width_mm": 0.25},
        {"from": "U_MCU.SWCLK", "to": "J_SWD.SWCLK", "net": "SWCLK", "width_mm": 0.25},
    ]
    return {"name": f"{robot_name} Controller", "robot_name": robot_name, "archetype": arch, "build_mode": build_mode, "components": comps, "wires": wires}
