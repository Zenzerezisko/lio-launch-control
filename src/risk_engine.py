"""Deterministic launch risk analysis over the Soony snapshot."""
from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "Data" / "live"
DATA = DATA_ROOT / "soony"
SUPPLIERS = DATA_ROOT / "suppliers"
REPORTS = ROOT / "reports"


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def analyze(today: date | None = None) -> dict:
    products = read_csv(DATA / "master" / "products.csv")
    launches = [p for p in products if p.get("lifecycle", "").lower() == "launch"]
    launch_date = min((p.get("launch_date", "") for p in launches if p.get("launch_date")), default="")
    stock = read_csv(DATA / "erp" / "stock_snapshot.csv")
    bom = read_csv(DATA / "master" / "bom.csv")
    packout = read_csv(DATA / "erp" / "packout_log.csv")
    shipments = read_csv(DATA / "erp" / "open_shipments.csv")
    components = {r.get("component_id", ""): r for r in read_csv(DATA / "master" / "components.csv")}

    # Use the snapshot's own as-of date to keep historical challenge data coherent.
    as_of = max((r.get("snapshot_date", "") for r in stock), default="") or date.today().isoformat()
    snapshot_today = today.isoformat() if today else as_of
    target = {p.get("product_id", ""): int(num(p.get("day_one_qty"))) for p in launches}
    packed: dict[str, int] = {}
    for r in packout:
        product = r.get("product_id", "")
        packed[product] = packed.get(product, 0) + int(num(r.get("units_packed")))
    remaining = {pid: max(qty - packed.get(pid, 0), 0) for pid, qty in target.items()}
    inventory: dict[str, float] = {}
    for r in stock:
        material = r.get("material_id", "")
        inventory[material] = inventory.get(material, 0) + num(r.get("quantity"))

    component_suppliers: dict[str, list[dict]] = {}
    supplier_profiles: dict[str, dict] = {}
    embedded_items: dict[str, dict] = {}
    for folder in sorted(SUPPLIERS.glob("*")):
        profiles = read_csv(folder / "profile.csv")
        if not profiles:
            continue
        profile = profiles[0]
        sid = profile.get("supplier_id", "")
        supplier_profiles[sid] = profile
        for r in read_csv(folder / "components.csv"):
            component_suppliers.setdefault(r.get("component_id", ""), []).append({**r, "supplier_id": sid})
            note = r.get("note", "")
            parent_match = re.search(r"fitted by supplier into\s+(CMP-[A-Z0-9-]+)", note, re.IGNORECASE)
            if parent_match and "not ordered" in note.lower() and "stocked separately" in note.lower():
                embedded_items[r.get("component_id", "")] = {
                    "id": r.get("component_id", ""), "description": r.get("description", ""),
                    "assembly_id": parent_match.group(1).upper(), "supplier_id": sid, "note": note,
                }

    requirements: dict[str, float] = {}
    product_components: dict[str, set[str]] = {pid: set() for pid in target}
    for r in bom:
        pid, cid = r.get("parent_id", ""), r.get("child_id", "")
        if pid not in remaining or not cid:
            continue
        if cid in embedded_items:
            # Supplier data says this BOM line is fitted into a procured parent
            # assembly, so it is not a separately stocked/ordered demand.
            continue
        requirements[cid] = requirements.get(cid, 0) + remaining[pid] * num(r.get("qty_per"))
        product_components[pid].add(cid)

    alternatives = {}
    for cid, listed in component_suppliers.items():
        options = []
        for entry in listed:
            profile = supplier_profiles.get(entry["supplier_id"], {})
            if profile.get("status", "").lower() != "active":
                continue
            options.append({
                "supplier_id": entry["supplier_id"], "name": profile.get("name", entry["supplier_id"]),
                "qualification": profile.get("qualification_status", "unknown"),
                "share": num(entry.get("share")), "lead_time_days": int(num(entry.get("lead_time_days"))) or None,
                "moq": int(num(entry.get("moq"))) or None,
                "currency": entry.get("currency", ""), "unit_price": num(entry.get("unit_price")) if entry.get("unit_price") else None,
            })
        alternatives[cid] = options

    shortage_rows = []
    for cid, required in requirements.items():
        available = inventory.get(cid, 0)
        shortage = max(required - available, 0)
        if shortage <= 0:
            continue
        affected = [pid for pid, ids in product_components.items() if cid in ids]
        component_alts = [s for s in alternatives.get(cid, []) if s["qualification"].lower() == "qualified"]
        shortage_rows.append({
            "id": cid, "description": components.get(cid, {}).get("description", ""),
            "required": int(required), "available": int(available), "shortage": int(shortage),
            "products": affected, "alternatives": component_alts,
            "critical": components.get(cid, {}).get("critical", "").upper() == "Y",
        })
    shortage_rows.sort(key=lambda x: (not x["critical"], -x["shortage"]))

    risk_rows = []
    for r in shipments:
        eta = r.get("eta", "")
        status = (r.get("status") or "").lower()
        material_ids = [x for x in (r.get("material_ids") or "").split("|") if x]
        affected = [{"id": cid, "description": components.get(cid, {}).get("description", ""),
                     "shortage": next((x["shortage"] for x in shortage_rows if x["id"] == cid), 0)} for cid in material_ids]
        late = bool(launch_date and eta and eta > launch_date)
        delayed = status in {"delayed", "exception", "hold"}
        unresolved = status not in {"arrived", "received", "delivered", "closed"}
        shortage_related = any(x["shortage"] > 0 for x in affected)
        if not (delayed or (late and unresolved) or (shortage_related and unresolved)):
            continue
        risk_rows.append({
            "id": r.get("shipment_id", ""), "supplier_id": r.get("supplier_id", ""),
            "carrier_id": r.get("carrier_id", ""), "mode": r.get("mode", ""), "route_id": r.get("route_id", ""),
            "origin": r.get("origin", ""), "destination": r.get("destination", ""), "eta": eta,
            "status": r.get("status", ""), "note": r.get("note", ""), "materials": affected,
            "has_shortage": shortage_related, "priority": "Critical" if shortage_related else ("High" if delayed or late else "Review"),
            "products": sorted({pid for m in material_ids for pid in product_components if m in product_components[pid]}),
        })
    priority = {"Critical": 0, "High": 1, "Review": 2}
    risk_rows.sort(key=lambda x: (priority[x["priority"]], x["eta"]))

    supplier_po_rows = read_csv(DATA / "erp" / "purchase_orders_2025H2-2026.csv")
    supplier_perf = {}
    for row in supplier_po_rows:
        if row.get("status", "").lower() != "delivered" or not row.get("actual_delivery_date") or not row.get("promised_date"):
            continue
        sid = row.get("supplier_id", "")
        metric = supplier_perf.setdefault(sid, {"delivered": 0, "late": 0})
        metric["delivered"] += 1
        metric["late"] += int(row["actual_delivery_date"] > row["promised_date"])
    supplier_rows = []
    for sid, profile in supplier_profiles.items():
        perf = supplier_perf.get(sid, {"delivered": 0, "late": 0})
        supplier_rows.append({"id": sid, "name": profile.get("name", sid), "status": profile.get("status", "unknown"),
                              "qualification": profile.get("qualification_status", "unknown"),
                              "delivered_orders": perf["delivered"], "late_orders": perf["late"],
                              "on_time_rate": round(100 * (perf["delivered"] - perf["late"]) / perf["delivered"], 1) if perf["delivered"] else None})
    supplier_rows.sort(key=lambda x: (x["on_time_rate"] is None, x["on_time_rate"] or 0))

    supplier_alerts = []
    for folder in sorted(SUPPLIERS.glob("*")):
        profiles = read_csv(folder / "profile.csv")
        if not profiles:
            continue
        profile = profiles[0]
        sid = profile.get("supplier_id", "")
        for notice in read_csv(folder / "components_delta.csv"):
            cid = notice.get("component_id", "")
            embedded = embedded_items.get(cid)
            assembly_id = embedded.get("assembly_id") if embedded else cid
            affected = [pid for pid, ids in product_components.items() if assembly_id in ids or cid in ids]
            supplier_alerts.append({
                "id": f"{sid}-{cid}", "supplier_id": sid, "supplier_name": profile.get("name", sid),
                "component_id": cid, "assembly_id": assembly_id, "products": affected,
                "old_lead_time_days": int(num(notice.get("lead_time_days_old"))) or None,
                "new_lead_time_days": int(num(notice.get("lead_time_days_new"))) or None,
                "qualification": profile.get("qualification_status", "unknown"), "note": notice.get("note", ""),
                "embedded": bool(embedded),
            })

    updates = read_csv(DATA / "master" / "components_update_2026-11-21.csv")
    bom_delta = read_csv(DATA / "master" / "bom_delta_2026-11-21.csv")
    engineering = [{"component": r.get("component_id"), "field": r.get("field"), "old": r.get("old"), "new": r.get("new"), "changed_by": r.get("changed_by"), "severity": "Specification revision requires controlled handling"} for r in updates]
    engineering += [{"component": r.get("child_id"), "field": "BOM revision", "old": r.get("rev_old"), "new": r.get("rev_new"), "changed_by": r.get("change_id"), "severity": r.get("reason", "Engineering change") } for r in bom_delta]

    production = [{"id": pid, "target": qty, "packed": packed.get(pid, 0), "remaining": remaining[pid],
                   "progress_percent": round(packed.get(pid, 0) * 100 / qty, 1) if qty else 0} for pid, qty in target.items()]
    total_target = sum(p["target"] for p in production)
    production_progress = min(sum(p["packed"] for p in production) / total_target, 1) if total_target else 0
    total_required = sum(requirements.values())
    covered = sum(min(inventory.get(cid, 0), qty) for cid, qty in requirements.items())
    material_coverage = min(covered / total_required, 1) if total_required else 1
    # Conservative combined signal: the weaker of completed production and
    # on-hand coverage for the remaining BOM demand.
    readiness = round(min(production_progress, material_coverage) * 100, 1)
    return {"as_of": as_of, "today": snapshot_today, "launch_date": launch_date, "production": production,
            "readiness_percent": readiness, "production_progress_percent": round(production_progress * 100, 1),
            "material_coverage_percent": round(material_coverage * 100, 1),
            "readiness_method": "Lower of completed launch target and on-hand coverage for remaining BOM demand.",
            "shortages": shortage_rows, "risks": risk_rows, "supplier_alerts": supplier_alerts,
            "embedded_components": list(embedded_items.values()),
            "suppliers": supplier_rows, "engineering_changes": engineering,
            "data_source": "Soony local snapshot: Data/live/soony", "limitations": ["Open shipment ETA is not a confirmed delivery date.", "Supplier component listing does not confirm current capacity or available quantity."]}


if __name__ == "__main__":
    result = analyze()
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "risk_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Risk analysis saved to {REPORTS / 'risk_report.json'}")
