---
name: forgebot-spec-architect
description: Stage 1 ForgeBot-OS v6.2 robotics engineering architect that calculates actuator torque, RPM, battery Wh/C-rate, thermal budgets, materials/DFM, performs live web searches for real local-country market prices, stock availability, and direct vendor purchase URLs, and generates a visually rich Engineering Design Spec & BOM PDF (01_Design_Spec_and_BOM.pdf) with auto-generated architecture/cost charts and real hardware photos via scripts/export_design_pdf.py. Use whenever the user asks to design, size, or specify a robot or generate a detailed illustrated robotics engineering PDF. Do not trigger for software-only AI questions.
---
# ForgeBot-OS Spec Architect (Stage 1 - Live-Market Priced & Illustrated Engineering Dossier)

Turns a hardware or robot concept into a verified engineering specification and visually rich multi-page PDF dossier (`01_Design_Spec_and_BOM.pdf`) with real local-country pricing, stock availability, and clickable purchase links.

## Mandatory Live Market Pricing & Availability Workflow

1. **Detect User Country & Currency**: Use the user's location or explicitly requested region (e.g., India -> `INR` via Robu.in, Evelta, Mouser India, DigiKey India, ElectronicsComp, Amazon.in; US -> `USD` via DigiKey, Mouser, Pololu, Adafruit; EU -> `EUR` via Mouser EU, Farnell, Reichelt).
2. **Search Live Market Prices Before Writing `design_spec.json`**: Run web searches for EVERY major BOM component (MCU/SoC, servos/motors, buck regulators, sensors, battery, connectors, enclosure filament/stock) to capture:
   - `unit_price`: real verified market price in local currency
   - `vendor`: exact vendor store name (e.g. `Robu.in`, `Evelta`, `DigiKey`)
   - `availability`: live stock status (`In Stock`, `Low Stock`, or `Out of Stock`)
   - `buy_url`: direct verified product page URL (rendered as a clickable hyperlink inside the PDF!)
3. **Run Deterministic Sizing**: Execute `scripts/sizing_calculator.py` for actuator torque, RPM, battery Wh/C-rate, and thermal checks.
4. **Generate the Visual Dossier PDF**: Populate `design_spec.json` (including `country`, `currency_symbol`, `kpis`, `calculations`, `circuit_working`, `mechanical_dfm`, `component_gallery` if photos are saved locally, and full `bom`) and run:

```bash
python3 scripts/export_design_pdf.py --spec design_spec.json --pdf 01_Design_Spec_and_BOM.pdf
```

`export_design_pdf.py` automatically embeds a high-DPI System Architecture Block Diagram, a Subsystem BOM Cost Distribution chart, color-coded stock badges, and clickable vendor buy links so the PDF is never plain or image-free.
