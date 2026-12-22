# ForgeBot-OS: 100 Hard-Won Hardware, Robotics, PCB and Sim-to-Real Rules

Field rules distilled from building and auditing robots end-to-end: parametric CAD and DFM audits,
IPC-2221 power-integrity checks and geometric DRC on 4-layer boards, joint-torque/thermal/battery/FEA/ZMP
physics audits, and cross-domain parity gates between URDF, MJCF, Isaac Lab, and STM32H7 firmware.
Rule IDs are stable: MECH 001-025 (mechanical/CAD/DFM), EDA 001-030 (4-layer KiCad and power),
PHYS 001-025 (physics, actuators, thermal, battery), SIM 001-020 (sim-to-real, firmware, safety).
The hardware_rules_auditor module maps automated Day 1-6 checks onto a subset of these IDs;
the remaining rules are advisory and require human design review.

## MECH — Mechanical, CAD and DFM (25 rules)

Structure, materials, fasteners, and assembly discipline.

### MECH-001 — Dowel pins (H7/g6) locate precision interfaces
**Rule:** Use reamed H7 bores with g6 dowel pins to locate repeatable joints; bolts provide clamping force, dowels provide location. Never use clearance bolt holes as the locating feature.

### MECH-002 — Zero-gap mating interfaces
**Rule:** Mating faces must meet flush with no floating parts, air gaps, or point contacts in the load path. A visible gap at a bolted interface means the stack-up is wrong, not that the bolts should pull it closed.

### MECH-003 — Minimize distal inertia
**Rule:** Keep mass close to the base, hip, or shoulder. Mass at the foot, hand, or tool tip costs torque through both its weight and its lever arm, so lighten distal links first.

### MECH-004 — Low, central mass placement
**Rule:** Place batteries and dense parts low and near the centroid of the support polygon. Every centimetre of CoM height must be bought back with support width or tipping margin.

### MECH-005 — Minimum wall thickness with ribs
**Rule:** Shells need at least the process minimum wall (2 mm in ForgeBot DFM audits) and stiffness should come from ribs and folds, not from making the whole wall thick and heavy.

### MECH-006 — Cable bend radius and strain relief
**Rule:** Dynamic cables need a bend radius of at least 10x cable diameter and strain relief at both ends. Connectors must never carry cable weight or act as the strain-relief anchor.

### MECH-007 — Fastener grade, preload and threadlocker
**Rule:** Specify fastener class, washer, torque value, and threadlocker for every structural joint, then witness-mark critical bolts. A bolt without a torque spec is an uncontrolled experiment.

### MECH-008 — Service hatches for electronics and batteries
**Rule:** Every PCB, battery, and fuse must be removable through a hatch or panel without dismantling the structure. If service requires removing a limb, the design is not finished.

### MECH-009 — Interference-free tolerance stacks
**Rule:** Design worst-case tolerance stacks with positive clearance everywhere. Severe volumetric overlap between parts is a design error to fix in CAD, never something to absorb by force at assembly.

### MECH-010 — Gusseted, triangulated load paths
**Rule:** Carry moments with flanges, gussets, and triangulation back into the main frame. Point joints and single ears bend; closed sections and gussets carry load.

### MECH-011 — Poka-yoke (mistake-proof) assembly
**Rule:** Asymmetric connectors, keyed flats, and one-way brackets make wrong assembly physically impossible. Colour coding alone is not mistake-proofing.

### MECH-012 — Heat-set inserts instead of printed threads
**Rule:** Metal heat-set inserts or captive nuts carry repeated service loads; printed plastic threads strip and creep. Size insert engagement for pull-out, not just screw fit.

### MECH-013 — Fillet radii at internal corners
**Rule:** Every internal corner in a loaded part gets a real fillet radius. Sharp internal corners are crack starters under cyclic robotics loads.

### MECH-014 — Continuous load paths and lightening pockets
**Rule:** Remove material only where stress flow allows it, and keep a continuous path from actuator to ground. Pockets need ribs at their edges or they become buckling initiators.

### MECH-015 — Material matched to creep and temperature
**Rule:** PLA creeps under sustained load and softens near warm motors; nylon absorbs moisture; carbon fibre needs galvanic isolation from aluminium. Pick materials for the actual duty, not the prototype photo.

### MECH-016 — Flat, parallel actuator mounting faces
**Rule:** Actuator faces must be flat and parallel so bearing loads stay axial. Shim or face-machine critical mounts instead of bending a bracket to meet the motor.

### MECH-017 — Belt and chain tensioning access
**Rule:** Provide an idler or slotted mount with tool access to set tension, plus a guard so a thrown belt cannot saw through a cable. Over-tensioning is as destructive as slack.

### MECH-018 — Bearings supported against moment loads
**Rule:** Moment-loaded shafts need a spaced bearing pair or a proper bearing set on both sides. A single short bearing carrying a cantilever moment will brinell and wobble early.

### MECH-019 — Harness segregation and clamping
**Rule:** Route power and signal looms separately, clamp them at regular intervals, and keep them out of pinch points at rotating joints. A harness needs a designed path, not whatever gap was available.

### MECH-020 — Thermal expansion relief
**Rule:** Dissimilar materials (carbon on aluminium, steel bolts in printed bosses) need slots, floating mounts, or compliance so temperature swings do not preload the assembly.

### MECH-021 — Ingress protection and drip loops
**Rule:** Orient connectors downward or shield them, loop cables so water drips off before the connector, and vent enclosures at low points. Assume water finds every upward-facing seam.

### MECH-022 — Fastener engagement length
**Rule:** Steel threads need at least 1.5x diameter engagement and a washer under the head; never bottom a screw in a blind hole. Engagement length, not screw length, is the strength number.

### MECH-023 — Replaceable wear parts
**Rule:** Feet pads, tyres, gripper fingers, and skid plates are sacrificial consumables: bolt them on, stock spares, and design replacement to take minutes, not a rebuild.

### MECH-024 — Mechanical hard stops before joint limits
**Rule:** Physical hard stops absorb over-travel energy before the joint electronics or gear teeth do. Set them inside the electrical limit with a small, deliberate margin.

### MECH-025 — Revision-controlled drawings and first-article measurement
**Rule:** Release drawings with a revision, then measure the first article against CAD (callipers or CMM) before building more. Unmeasured first articles export their errors to the whole fleet.

## EDA — 4-Layer KiCad PCB and Power (30 rules)

Power integrity, layout, and board-level protection discipline.

### EDA-001 — Buck regulator next to the battery input
**Rule:** Place the buck converter directly at the battery input connector so the high-current input loop is millimetres long. Long battery leads to a distant regulator are an antenna and a voltage-drop problem.

### EDA-002 — Solid ground plane return paths
**Rule:** Run a solid ground plane under signal and power traces so every current has a tight, low-inductance return directly beneath it. Split planes only at a deliberate single join point, never under a crossing signal.

### EDA-003 — IPC-2221 copper sizing for current
**Rule:** Size trace width from IPC-2221 (or IPC-2152) for the actual current, copper weight, and allowed temperature rise, then add margin. Copper necks at connectors and vias, not the trace body, usually set the real limit.

### EDA-004 — 48V regenerative braking clamp
**Rule:** A back-driven motor pumps energy into the bus. Provide a TVS clamp, braking resistor, or active clamp sized for worst-case regeneration so the DC link cannot overvoltage the capacitors and driver.

### EDA-005 — Pre-charge and main contactor
**Rule:** Charge the DC-link capacitance through a pre-charge resistor before closing the main contactor, and fuse the pack so a shorted bridge is a blown fuse, not a fire. Inrush current is a design case, not a surprise.

### EDA-006 — TVS at every external entry point
**Rule:** Put a TVS diode at the connector it protects, before the trace runs anywhere. Protection placed late or far away protects the schematic, not the board.

### EDA-007 — ESD placement at the board edge
**Rule:** ESD devices sit at the edge connector they guard, with a stub shorter than the trace they protect and a return straight into the plane. Long ESD stubs are decorations.

### EDA-008 — CAN-FD 120 ohm termination at both ends
**Rule:** Terminate CAN-FD with 120 ohm at the two physical ends of the bus only, with stubs kept as short as the layout allows. Termination in the middle, or doubled termination, rings the bus at FD rates.

### EDA-009 — Antenna edge keep-out
**Rule:** Keep the antenna keep-out at the board edge free of copper, ground pours, batteries, and carbon structure on every layer. An antenna over a ground plane is a paperweight with a part number.

### EDA-010 — Thermal vias under exposed pads
**Rule:** Fan out thermal vias under exposed-pad packages into inner and outer copper, and stitch the pours. A hot regulator with one thermal via is a heater with a datasheet problem.

### EDA-011 — Partition power, analog and digital returns
**Rule:** Keep motor current loops, analog sense returns, and digital ground currents in separate regions joined at one controlled point near the controller. Shared return paths turn motor current into sensor noise.

### EDA-012 — Kelvin (4-wire) current sensing
**Rule:** Sense shunt voltage with dedicated Kelvin taps at the shunt pads so load current never flows in the sense path. Non-Kelvin sensing measures the copper too, and it drifts with temperature.

### EDA-013 — Bulk capacitance at the motor bridges
**Rule:** Place low-ESR bulk capacitance directly at each motor bridge supply pins to swallow commutation current pulses locally. The battery and its leads cannot supply microsecond pulses.

### EDA-014 — Minimal gate-drive loops
**Rule:** Put gate drivers millimetres from their MOSFETs, with tiny gate loops, gate resistors at the pin, and Kelvin source returns. A big gate loop rings, heats, and mis-switches at exactly the wrong moment.

### EDA-015 — Branch fusing and reverse-polarity protection
**Rule:** Fuse each high-current branch and protect the input against reversed battery with an ideal-diode MOSFET or bridge. One unprotected branch turns a wiring mistake into a board fire.

### EDA-016 — Differential pair discipline
**Rule:** Route differential pairs coupled, length-matched, and impedance-controlled, crossing plane splits symmetrically if at all. A length-mismatched pair at CAN-FD or USB speeds is a reflection generator.

### EDA-017 — Decoupling at every IC pin
**Rule:** Every IC supply pin gets a local 100 nF ceramic within a few millimetres, plus bulk capacitance per rail. Decoupling placed for the schematic convenience does not decouple the pin.

### EDA-018 — Mounting hole keep-outs
**Rule:** Keep copper, traces, and pours clear of mounting holes by the board-house clearance, and decide deliberately whether the hole is grounded or isolated. A screw through an accidental ground pour is a short waiting for vibration.

### EDA-019 — Connector current derating
**Rule:** Run connectors at no more than roughly 70 percent of rated current per pin, and calculate sharing explicitly when paralleling pins. Connector ratings assume ideal conditions that robots never provide.

### EDA-020 — Protected battery sense taps
**Rule:** Fuse and twist BMS sense taps, route them away from motor phases, and respect their tiny voltage ratings. A chafed sense tap at pack voltage is a direct short across cells.

### EDA-021 — Creepage and clearance for bus voltage
**Rule:** Space high-voltage copper by creepage and clearance rules for the actual bus voltage, pollution degree, and coating. 48V in a dusty, vibrating robot is not benign bench electronics.

### EDA-022 — Crystal guard ring and quiet routing
**Rule:** Surround crystals with a grounded guard, keep load capacitors tight, and ban switching traces underneath. A crystal routed under a buck switching node will misbehave intermittently forever.

### EDA-023 — USB-C protection and orientation
**Rule:** Protect VBUS and data at the shell with ESD parts, terminate CC correctly for source/sink role, and current-limit VBUS. Hand-soldered USB-C that only works with one cable orientation is not done.

### EDA-024 — Current-sense amplifier layout
**Rule:** Route shunt sense inputs as a tight, quiet pair away from phase nodes, with the amplifier RC filter at its pins. Sense-amplifier inputs rectify switching noise into fake current readings.

### EDA-025 — Test points and polarity silkscreen on every net that matters
**Rule:** Bring out test points for every rail and critical net, and silkscreen polarity, pin 1, and connector orientation. The board you cannot probe is the board you cannot debug at 2 a.m.

### EDA-026 — Copper pour and thermal relief balance
**Rule:** Size pour antipads and thermal reliefs so the board both manufactures and solders: reliefs too tight starve hand rework, solid connections to planes starve the iron. Check both before release.

### EDA-027 — No vias in pads
**Rule:** Keep vias out of SMD pads (dog-bone fanout instead) unless the fab fills and plates them. A via in a pad wicks solder away and creates intermittent joints that pass visual inspection.

### EDA-028 — Motor leads twisted and away from encoders
**Rule:** Twist motor phase pairs, keep them away from encoder and IMU wiring, and shield long runs. Switching motor current beside a magnetic encoder is self-inflicted EMI.

### EDA-029 — IMU on a rigid, quiet zone
**Rule:** Mount the IMU on the stiffest, quietest part of the structure, away from belts and motor vibration, with its axes documented in silkscreen. A wobbly IMU mount corrupts every downstream estimator.

### EDA-030 — Board revision in silkscreen and BOM
**Rule:** Silkscreen the board revision and put matching revision codes on the BOM and CPL. Mixed-revision boards in one robot fleet make firmware pin maps a guessing game.

## PHYS — Physics, Actuators, Thermal and Battery (25 rules)

Torque, thermal, energy, stiffness, and stability budgets.

### PHYS-001 — Torque safety factor of at least 1.25 on gated joints
**Rule:** Size every gated actuator so rated torque beats the worst-case required torque by at least 1.25x. Below that margin, friction, temperature, and payload uncertainty eat the robot.

### PHYS-002 — RMS current (I-squared-R) thermal sizing
**Rule:** Motors heat with the square of RMS current over the whole duty cycle, not with peak torque. Size windings and cooling for RMS, or the motor cooks during ordinary operation.

### PHYS-003 — Thermal foldback before component damage
**Rule:** Firmware must derate current as temperature rises and cut drive before insulation, magnets, or drivers are damaged. Thermal protection is a control feature, not a shutdown surprise.

### PHYS-004 — Voltage-sag brownout margin
**Rule:** Worst-case pack, harness, and connector sag under peak current must stay above the controller brownout threshold with margin. A robot that reboots when it jumps has a power problem, not a software problem.

### PHYS-005 — Mission energy reserve
**Rule:** Plan battery runtime to end the mission with 20 to 30 percent reserve at end-of-discharge voltage, at worst-case payload and temperature. A runtime number without a reserve is a stranded robot.

### PHYS-006 — Beam stiffness: deflection at most L/180
**Rule:** Stiffness gates before strength on long links: keep cantilever deflection under dynamic load at or below L/180. A link can have infinite strength and still be unusably springy.

### PHYS-007 — Structural yield and buckling margins
**Rule:** Structural members carry a yield safety factor of at least 2 plus an explicit Euler buckling check on slender parts. Buckling is silent right up to the moment it is total.

### PHYS-008 — ZMP and support-polygon margin
**Rule:** Keep the zero moment point inside the convex support hull with measured margin in static and dynamic gait cases. Margin in millimetres, not vibes, is the tipping specification.

### PHYS-009 — Low centre of mass for tipping resistance
**Rule:** Tipping angle is set by CoM height versus support half-width. Lowering the CoM or widening the stance is worth more than any controller trick after the fact.

### PHYS-010 — Contact friction and patch area
**Rule:** Required friction (tangential over normal force) must stay below available mu on the worst surface, with contact patch area sized for pressure, not just geometry. Wheels and feet are torque transmitters.

### PHYS-011 — Gravity, payload and dynamics torque budget
**Rule:** Joint torque budgets must include gravity, worst-case payload at full reach, a dynamic factor, and friction, simultaneously. Summing best cases produces a robot that folds at first contact.

### PHYS-012 — Reflected rotor inertia through gearing
**Rule:** Rotor inertia reflects through the square of the gear ratio and dominates acceleration torque on high-ratio joints. Quote reflected inertia alongside torque or the dynamics model is fiction.

### PHYS-013 — Backdrivability and reflected damping
**Rule:** Know whether each joint can be back-driven by gravity or by a human push, and how much reflected damping the gearing adds. Non-backdrivable joints need brakes; backdrivable ones need damping.

### PHYS-014 — Hard stops absorb impact energy
**Rule:** Over-travel and landing energy must end in mechanical hard stops designed to absorb it, not in gear teeth, encoder discs, or endstop switches. Calculate the energy, then design the stop.

### PHYS-015 — Continuous versus peak actuator ratings
**Rule:** Never plan sustained motion on a peak rating. Continuous torque, its duration, and the thermal time constant define what the joint can actually do all day.

### PHYS-016 — Thermal path and ambient derating
**Rule:** Rate motors at maximum ambient with the real thermal path (conduction into the frame, airflow inside the enclosure). A datasheet number at 25 degrees in open air is marketing.

### PHYS-017 — Cable and hose reaction forces in torque budgets
**Rule:** Dress packs, hoses, and umbilicals push and pull on joints with spring forces that vary with pose. Measure or bound their torque and add it to the budget; it is not zero.

### PHYS-018 — Landing and impact dynamic factor
**Rule:** Drop, stumble, and landing loads exceed static weight by a measured dynamic factor. Size structure and joints for impacts, because gravity-only sizing fails on the first fall.

### PHYS-019 — Avoid structural resonance with actuation
**Rule:** Keep structural modes away from gait, step, and commutation excitation frequencies, and add damping where modes are close. A resonant link turns small torques into large deflections.

### PHYS-020 — Protective stop energy limits
**Rule:** Limit momentum and pressure so a protective stop protects people and property. Speed-and-separation thinking belongs in the torque budget from day one.

### PHYS-021 — Battery C-rate and cell self-heating
**Rule:** Check continuous and peak C-rates against cell limits including self-heating at temperature extremes. Datasheet capacity at 0.2C says nothing about a 3C climbing robot.

### PHYS-022 — Regeneration raises the bus voltage
**Rule:** Every braking or lowering event returns energy to the bus. Coordinate motor regeneration with the clamp and capacitor rating so the bus cannot be pumped overvoltage by gravity.

### PHYS-023 — Breakaway friction and stiction
**Rule:** Static friction and stiction set the minimum controllable torque and cause stick-slip at low speed. Budget breakaway torque explicitly or low-speed control will hunt forever.

### PHYS-024 — Worst-case payload envelope
**Rule:** Compute torques at maximum reach with the heaviest allowed payload and the most unfavourable CoM tolerance. Envelope corners, not nominal poses, break actuators.

### PHYS-025 — Holding torque heating at standstill
**Rule:** Holding against gravity draws continuous current and heats motors while the robot does nothing. Use brakes, mechanical locks, or foldback current for long holds.

## SIM — Sim-to-Real, Firmware and Safety (20 rules)

Parity gates, solver discipline, domain randomization, and safe states.

### SIM-001 — Positive-definite inertia matrices
**Rule:** Every body inertia in MJCF and URDF must be positive-definite with strictly positive diagonal terms; a zero or negative diaginertia makes the solver explode or silently lie. Floor dummy inertias above zero and audit them.

### SIM-002 — URDF to MJCF to Isaac joint parity
**Rule:** Joint names, order, limits, and effort limits must match 1-to-1 across URDF, MJCF, and the Isaac configuration, proven by an automated parity gate. Any drift between domains invalidates training on the twin.

### SIM-003 — Anti-crawling contact terminations
**Rule:** Terminate contact pairs deliberately with contype/conaffinity masks so bodies collide only with intended partners. Unmasked self-contact lets limbs crawl and push through each other in ways hardware never will.

### SIM-004 — Collision geometry separate from visuals
**Rule:** Simulate with simplified convex colliders and render with detailed visuals; never collide the render mesh. Contact between decorative meshes is slow, wrong, and different from the robot.

### SIM-005 — Solver buffers sized for the worst case
**Rule:** Set nconmax and njmax from the true worst-case contact and constraint count of a fall or pile-up, not from a calm standing pose. A solver that runs out of buffers mid-episode corrupts the run silently.

### SIM-006 — Calibrated contact parameters
**Rule:** Contact stiffness, damping, and friction must come from measurement or identification, not solver defaults. Default contact parameters train policies for a robot that does not exist.

### SIM-007 — 1-to-1 PCB to firmware pin synchronization
**Rule:** The firmware pin map must be generated from, and audited against, the PCB netlist with a parity gate on every net. Hand-typed pin tables drift the first time the board revs.

### SIM-008 — Hardware E-Stop ISR independent of the planner
**Rule:** The emergency stop must be a hardware interrupt path that cuts gate-drive power directly, independent of the motion planner, ROS graph, or any software loop. If stopping needs the planner alive, it is not an E-Stop.

### SIM-009 — Watchdog and safe state on heartbeat loss
**Rule:** A hardware watchdog must force a safe, braked state when the control heartbeat stops, and brownout reset must boot into that same safe state. Silence from the controller must never mean full torque.

### SIM-010 — Independent firmware thermal cutoff
**Rule:** Thermal cutoff reads sensors directly in firmware and removes drive at the limit, independent of the host planner. The host can request torque; only firmware decides whether the motor is allowed to be hot.

### SIM-011 — Action latency modelled and randomized
**Rule:** Model command transport, firmware, and actuation latency, and randomize it during training. Zero-latency simulation trains policies that oscillate on real delays.

### SIM-012 — Friction, backlash and dead-zone randomization
**Rule:** Randomize joint friction, backlash, and dead-zones across their plausible hardware ranges. Policies robust to these ranges survive contact with a real gearbox.

### SIM-013 — Mass, inertia and CoM randomization
**Rule:** Randomize link masses, inertias, and centre-of-mass positions by at least 10 to 20 percent around nominal. The built robot is never the CAD robot; train for the distribution, not the drawing.

### SIM-014 — Torque, velocity and current limit parity
**Rule:** Simulator joint limits must reproduce the firmware current limits and torque-speed curves, not just URDF effort numbers. A twin that allows torque the driver refuses teaches impossible motion.

### SIM-015 — Fixed physics timestep for stiff contacts
**Rule:** Run a fixed, deterministic physics timestep small enough for the stiffest contact in the model, and record it with the results. Variable timesteps make episodes incomparable and contacts unstable.

### SIM-016 — Sensor noise, bias and latency models
**Rule:** IMU, encoder, and camera models need measured noise density, bias drift, and latency. Perfect sensors in simulation hide estimator bugs that hardware exposes instantly.

### SIM-017 — Command-versus-measured logging and replay
**Rule:** Log commanded and measured torque, current, and position on hardware, and replay them through the twin. Sim-to-real claims without a replay diff are anecdotes, not evidence.

### SIM-018 — Safe boot pose in simulation and firmware
**Rule:** Both the twin and the firmware must start from a crouched, braked, low-energy pose inside joint limits. A boot state that springs upright on power-up will eventually do it near a person.

### SIM-019 — Artifact version and hash synchronization
**Rule:** Stamp URDF, MJCF, Isaac config, and firmware with matching version hashes and gate every export on a parity audit. Unversioned twins diverge from hardware the day after release.

### SIM-020 — Geofence and interlock mirrored in sim and hardware
**Rule:** Virtual fences, keep-out zones, and hardware interlocks must exist in both domains with the same geometry. A fence that only exists in simulation stops nothing.
