# Robot Power Distribution, Protection, and Wire Sizing Reference

Use this reference during Steps 1 to 3 to size copper wires, fuses, buck converters, and protection hardware accurately.

## 1. Copper Wire Gauge (AWG) Ampacity and Resistance Table

| AWG | Area (mm2) | Resistance (Ohm/m) | Max Chassis Current (A) | Typical Robot Application |
| :--- | :--- | :--- | :--- | :--- |
| 10 AWG | 5.26 | 0.00328 | 55 A | Heavy battery mains, 48V/24V high-power AMRs |
| 12 AWG | 3.31 | 0.00521 | 40 A | Main 6S battery bus, E-stop, main fuse, XT90/XT60 |
| 14 AWG | 2.08 | 0.00829 | 30 A | Medium motor driver feeds, XT60 harnesses |
| 16 AWG | 1.31 | 0.01317 | 20 A | Individual DC/BLDC motor leads, 5V 5A+ SBC power |
| 18 AWG | 0.82 | 0.02095 | 14 A | Small gearmotors, buck converter inputs, 5V rails |
| 20 AWG | 0.52 | 0.03331 | 9 A | Moderate 5V/12V sensor power, cooling fans |
| 22 AWG | 0.33 | 0.05296 | 5 A | MCU power, LiDAR power, CAN bus power |
| 24 AWG | 0.20 | 0.08422 | 3 A | Encoder power, UART/I2C/SPI signal harnesses |
| 26 AWG | 0.13 | 0.13390 | 2 A | Low-current logic signals, limit switches |

### Round-Trip Voltage Drop Formula

For a DC power run of one-way length `L` (meters) carrying current `I` (Amps) over copper wire of resistance `R_m` (Ohm/m):

- `V_drop = 2 * L * I * R_m`
- `V_drop_pct = (V_drop / V_rail) * 100`
- **Target limits**: Keep `V_drop_pct <= 3.0%` on motor power rails and `<= 1.5%` on 5V SBC/MCU logic rails.

## 2. Fuse, E-Stop, and Protection Sizing Rules

- **Main Battery Fuse**: Place within 50 mm of Battery `+` (or BMS `P+`). Size at `1.25x to 1.50x` total continuous current, and strictly below the ampacity of the main wire gauge.
- **Branch Fuses**: Protect each motor driver rail and buck converter input separately.
- **Emergency Stop (E-Stop)**: Wire a latching Normally-Closed (NC) mushroom switch in series with the motor power rail (directly for `< 15A` switches, or driving a relay/contactor/high-side MOSFET for `> 15A`). Keep logic/SBC powered upstream of the E-stop so telemetry stays online.
- **Bulk Decoupling & Transient Suppression**:
  - Place `470 uF to 2200 uF` low-ESR electrolytic capacitors (rated `>= 1.5x` full-charge battery voltage) at each motor driver `VIN/GND`.
  - Add a unidirectional TVS diode (standoff slightly above full-charge pack voltage, e.g. SMBJ28A for 6S Li-ion) on the motor bus.
- **Star Grounding**: Route heavy motor-driver `GND` returns directly back to the main star ground busbar, never daisy-chained through MCU/sensor grounds.

## 3. Converter Thermal Loss Formula

For any switching buck/boost converter supplying `P_out` Watts at efficiency `eta` (0.85 - 0.92):

- `P_in = P_out / eta`
- `P_loss_heat = P_in - P_out` (Watts dissipated as heat)
- `I_in_batt = P_in / V_batt` (Amps drawn from battery rail)
- If `P_loss_heat > 2.5 W`, specify a heatsink or forced airflow.
