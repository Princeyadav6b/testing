# Actuator, Torque, and Power Sizing Reference

Use this reference during Steps 4 and 5, and verify numbers with `scripts/sizing_calculator.py`.

## 1. Wheeled / Tracked Mobile Robot Sizing

Given:
- Total robot mass including payload: `m` (kg)
- Gravity: `g = 9.81` m/s^2
- Wheel radius: `r = D / 2` (m)
- Target max linear speed: `v` (m/s)
- Target linear acceleration: `a` (m/s^2)
- Maximum slope angle: `theta` (degrees)
- Rolling resistance coefficient `C_rr`:
  - Smooth hard indoor floor (rubber wheel): `0.015 - 0.025`
  - Carpet / rough concrete: `0.04 - 0.06`
  - Grass / gravel / dirt: `0.08 - 0.15`
  - Tracked vehicle on dirt: `0.10 - 0.18`
- Number of driven wheels: `N_w`
- Gearbox / drivetrain efficiency: `eta` (typically `0.75 - 0.85` for planetary/spur, `0.40 - 0.65` for worm)
- Safety factor: `SF` (`1.5` for measured prototypes, `2.0` for estimated builds, `2.5+` for rough impact terrain)

### Formulas

1. **Tractive forces**:
   - Incline force: `F_slope = m * g * sin(theta)`
   - Rolling resistance: `F_roll = C_rr * m * g * cos(theta)`
   - Acceleration force: `F_accel = m * a`
   - Total tractive force: `F_total = F_slope + F_roll + F_accel`
2. **Required torque per driven wheel (at wheel shaft)**:
   - `T_wheel_raw = (F_total * r) / N_w`
   - `T_wheel_req = (T_wheel_raw / eta) * SF` (N-m)
3. **Required wheel RPM**:
   - `RPM_wheel = (v / (2 * pi * r)) * 60`
4. **Mechanical power per wheel**:
   - `omega = (RPM_wheel * 2 * pi) / 60` (rad/s)
   - `P_mech_wheel = T_wheel_req * omega` (W)
5. **Traction sanity check**:
   - Verify `F_total <= mu_tire * m_driven * g * cos(theta)` (rubber on dry concrete `mu_tire ~ 0.7-0.8`, smooth tile `0.4-0.5`). If tractive force exceeds grip, wheels will spin regardless of motor torque.

## 2. Robotic Arm / Legged Joint Sizing

For any revolute joint `i` supporting downstream links `k = i..n` plus payload `p`, calculate the **worst-case horizontal fully extended posture**:

1. **Static gravitational torque**:
   - `T_grav = sum(m_k * g * d_k) + m_payload * g * d_payload`
   - Where `d_k` is the horizontal distance from joint `i` axis to the Center of Mass (CoM) of each downstream link, downstream motor, and end-effector.
2. **Dynamic (inertial) torque**:
   - Approximate rod inertia about its end: `J_link = (1/3) * m_link * L^2`
   - Point mass inertia (motor/payload): `J_point = m * d^2`
   - `T_dyn = J_total * alpha` (where `alpha` is target angular acceleration in rad/s^2).
3. **Required joint rated torque**:
   - `T_joint_req = ((T_grav + T_dyn) / eta) * SF`
   - Note: Never size on stall torque. Select an actuator + reducer whose **continuous rated torque >= T_joint_req** (and peak torque handles impacts/emergency stops).

## 3. Actuator Technology Selection Guide

| Actuator Type | Best For | Pros | Cons |
| :--- | :--- | :--- | :--- |
| Brushed DC Gearmotor + Encoder | Wheeled rovers, student AMRs, simple lifts | Cheap, simple H-bridge control, easy to source | Brush wear, lower efficiency, needs external encoder |
| BLDC + Planetary/Cycloidal + FOC | Quadrupeds, agile AMRs, cobot arms | High torque density, backdrivable, quiet, long life | Needs FOC driver (ODrive/VESC/Moteus) and tuning |
| Stepper Motor (NEMA 17/23) | Desktop arms, CNC/gantry, precise slow positioning | High holding torque, open-loop position accuracy | Heavy, hot, loses steps if overloaded, low high-RPM torque |
| Smart Serial Bus Servo (Dynamixel, Feetech) | Compact arms, pan-tilt heads, small humanoids | Integrated motor + gearbox + encoder + daisy-chain bus | Moderate torque/speed limits for heavy payloads |
| Hobby PWM Servo (MG996R, DS3225) | Light grippers, steering, micro-bots (<2 kg) | Very low cost, plug-and-play PWM | No position feedback, high backlash, stalls easily |

## 4. Battery and Power System Sizing

### Step-by-Step Formulas

1. **Duty-cycle energy**:
   - `E_load = (P_active * t_active) + (P_idle * t_idle)` (Wh)
   - Account for DC-DC converter and wiring losses (`eta_conv ~ 0.85 - 0.90`):
   - `E_gross = E_load / eta_conv` (Wh)
2. **Usable capacity and margins**:
   - Depth of Discharge (`DoD`): `0.80` for LiPo / Li-ion NMC, `0.85 - 0.90` for LiFePO4.
   - Aging / cold margin: `1.20` (20% headroom).
   - `E_pack = (E_gross / DoD) * 1.20` (Wh)
   - `C_Ah = E_pack / V_nom` (Ah)
3. **C-Rate verification**:
   - `I_cont = P_active / V_nom` (A)
   - `I_peak = P_peak / V_nom` (A)
   - Required continuous C-rate: `C_cont = I_cont / C_Ah`
   - Required peak C-rate: `C_peak = I_peak / C_Ah`
   - Choose a battery pack whose rated continuous and burst C-rates comfortably exceed `C_cont` and `C_peak`.

### Battery Chemistry Quick Comparison

| Chemistry | Cell Nominal (V) | Common Packs | Energy Density | Cycle Life | Best For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| LiPo | 3.7 V (full 4.2 V) | 3S (11.1V), 4S (14.8V), 6S (22.2V) | High | 300-500 | Drones, high-burst quadrupeds, fast rovers |
| Li-ion (18650 / 21700 NMC) | 3.6-3.7 V | 3S-12S packs | Highest | 500-1000 | Long-runtime AMRs, inspection robots |
| LiFePO4 (LFP) | 3.2 V (full 3.65 V) | 4S (12.8V), 8S (25.6V) | Medium | 2000-4000 | Heavy indoor/warehouse AMRs, high safety |

### Wire Gauge (AWG) and Protection Quick Rule

- Up to 5 A: 20-22 AWG (logic/sensors)
- 5-15 A: 16 AWG (small motors)
- 15-30 A: 14 AWG (medium drive rails)
- 30-50 A: 12 AWG (high-power drive rails)
- 50-80 A: 10 AWG (heavy battery mains)
- **Main fuse**: Rate at `1.25x to 1.5x` max continuous current, placed as close to the battery positive terminal as possible.
- **E-stop**: Cut power to motor drivers (via high-current switch or contactor/relay), while optionally keeping logic powered so telemetry and diagnostics stay alive.
