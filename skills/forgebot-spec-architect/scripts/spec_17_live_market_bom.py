#!/usr/bin/env python3
"""Stage 1.7: Local-Country Live Market BOM Normalizer, Currency & Stock Classifier."""
import re

def parse_price(val):
    if isinstance(val, (int, float)):
        return float(val)
    m = re.search(r"[\d,]+(?:\.\d+)?", str(val or "0"))
    return float(m.group(0).replace(",", "")) if m else 0.0

def normalize_currency(raw):
    c = str(raw or "INR ").strip()
    if c.upper() == "INR" or c == "₹":
        return "INR "
    if c.upper() == "USD" or c == "$":
        return "$"
    if c.upper() == "EUR" or c == "€":
        return "EUR "
    return c + (" " if len(c) > 1 and not c.endswith(" ") else "")

def summarize_bom(bom):
    total = 0.0
    in_stock = 0
    for r in (bom or []):
        qty = parse_price(r.get("qty", 1)) or 1.0
        unit = parse_price(r.get("unit_price", r.get("price", r.get("unit_usd", 0))))
        sub = parse_price(r.get("subtotal", r.get("total", 0))) or (qty * unit)
        total += sub
        if "in stock" in str(r.get("availability", r.get("stock", ""))).lower():
            in_stock += 1
    return {"item_count": len(bom or []), "grand_total": round(total, 2), "in_stock_count": in_stock}
