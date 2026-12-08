"""Central autonomy policy, recommendation generation, and append-only audit."""
from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from risk_engine import ROOT, analyze

REPORTS = ROOT / "reports"
STATE_FILE = REPORTS / "action_state.json"
AUDIT_FILE = REPORTS / "audit_log.jsonl"


def fingerprint(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def load_state():
    try:
        value = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(state):
    REPORTS.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def audit(event_type, entity_id, details, event_id=None):
    REPORTS.mkdir(parents=True, exist_ok=True)
    if event_id and AUDIT_FILE.exists():
        try:
            if any(json.loads(line).get("event_id") == event_id for line in AUDIT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()):
                return
        except (OSError, json.JSONDecodeError):
            pass
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), "event_id": event_id or str(uuid4()),
             "type": event_type, "entity_id": entity_id, "details": details}
    with AUDIT_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def policy_check(action_type, context=None, manager_decision=None):
    """Only deterministic rules set authority; recommendations cannot change this policy."""
    if action_type in {"refresh_analysis", "internal_alert", "status_update"}:
        return {"allowed": True, "level": 1, "label": "Level 1 · Autonomous", "reason": "Internal monitoring action."}
    if action_type in {"expedite", "inventory_reallocation", "supplier_quote"}:
        limits = (context or {}).get("approved_limits", {})
        permitted = bool(limits.get(action_type))
        if permitted:
            return {"allowed": True, "level": 2, "label": "Level 2 · Conditional", "reason": "Action is within configured, pre-approved limits."}
        return {"allowed": False, "level": 2, "label": "Level 2 · Conditional", "reason": "Required approved limits or capacity confirmation are not present; manager review is required."}
    if action_type in {"onboard_supplier", "major_purchase_order", "contract_change", "specification_change", "major_cancellation"}:
        return {"allowed": False, "level": 3, "label": "Level 3 · Manager approval", "reason": "This action always requires explicit manager approval."}
    if action_type == "manager_approval" and manager_decision in {"approved", "rejected"}:
        return {"allowed": True, "level": 3, "label": "Level 3 · Manager approval", "reason": "Decision recorded by manager; external execution remains separate."}
    return {"allowed": False, "level": 3, "label": "Level 3 · Manager approval", "reason": "Action is not authorized by the configured policy."}


def build_dashboard():
    data = analyze()
    state = load_state()
    actions = []
    for shortage in data["shortages"]:
        aid = "ACT-SHORTAGE-" + shortage["id"]
        candidate_text = ", ".join(f"{a['name']} ({a['qualification']}; listed lead time {a['lead_time_days']} days)" for a in shortage["alternatives"]) or "No qualified alternate listing found in the snapshot."
        actions.append({"id": aid, "issue_id": "SHORTAGE-" + shortage["id"], "title": f"Resolve {shortage['id']} shortage",
                        "description": f"Short {shortage['shortage']:,} units affecting {', '.join(shortage['products']) or 'launch production'}. Investigate expedite options and obtain a dated capacity/price quote. Qualified listed supplier candidates: {candidate_text}",
                        "action_type": "supplier_quote", "level": 2, "autonomy": "Level 2 · Conditional",
                        "approval_required": True, "state": state.get(aid, {"decision": "pending"})})
    for alert in data["supplier_alerts"]:
        aid = "ACT-SOURCE-" + alert["id"]
        assembly = alert["assembly_id"] or alert["component_id"]
        action_description = f"Confirm {alert['supplier_name']}'s capacity and a dated delivery commitment for {assembly}"
        if alert["new_lead_time_days"]:
            action_description += f" (supplier listing changed lead time from {alert['old_lead_time_days']} to {alert['new_lead_time_days']} days)"
        if alert["embedded"]:
            action_description += f"; {alert['component_id']} is fitted into the assembly and must not be treated as a separately stocked or purchased item"
        action_description += f". Supplier note: {alert['note']}"
        actions.append({"id": aid, "issue_id": alert["id"], "title": f"Confirm supplier risk for {assembly}",
                        "description": action_description, "action_type": "supplier_quote", "level": 2,
                        "autonomy": "Level 2 · Conditional", "approval_required": True,
                        "state": state.get(aid, {"decision": "pending"})})
    for risk in data["risks"]:
        aid = "ACT-SHIP-" + risk["id"]
        actions.append({"id": aid, "issue_id": risk["id"], "title": f"Investigate shipment {risk['id']}",
                        "description": f"Request an ETA and capacity/route option for {risk['id']}. This demo cannot contact the carrier or change the booking.",
                        "action_type": "expedite", "level": 2, "autonomy": "Level 2 · Conditional",
                        "approval_required": True, "state": state.get(aid, {"decision": "pending"})})
    # Stable issue events make repeated dashboard refreshes idempotent in the audit.
    for item in data["shortages"]:
        audit("issue_detected", "SHORTAGE-" + item["id"], item, "issue-shortage-" + item["id"] + "-" + fingerprint(item))
    for item in data["risks"]:
        audit("issue_detected", item["id"], item, "issue-shipment-" + item["id"] + "-" + fingerprint(item))
    for item in data["embedded_components"]:
        audit("issue_reclassified", item["id"], {
            "classification": "embedded_in_procured_assembly",
            "assembly_id": item["assembly_id"],
            "reason": item["note"],
            "effect": "Exclude from separate on-hand shortage demand; track supplier/export risk against the assembly.",
        }, "reclassification-" + item["id"] + "-embedded")
    for item in actions:
        details = {k: item[k] for k in ("issue_id", "title", "description", "autonomy", "approval_required")}
        audit("recommendation_created", item["id"], details, "recommendation-" + item["id"] + "-" + fingerprint(details))
    data["actions"] = actions
    data["pending_approvals"] = sum(a["approval_required"] and a["state"].get("decision", "pending") == "pending" for a in actions)
    data["autonomy_policy"] = [
        {"level": 1, "name": "Autonomous", "scope": "Monitoring, refresh, recalculation, internal alerts, status updates"},
        {"level": 2, "name": "Conditional", "scope": "Expedite or reallocation only within configured limits"},
        {"level": 3, "name": "Manager approval", "scope": "Supplier onboarding, major spend/PO, contracts, specifications, major cancellations"},
    ]
    data["ai_status"] = "Using grounded, deterministic explanations from the supplied data. No OpenAI API credential is configured; the policy engine remains authoritative for every permission."
    try:
        data["audit_file"] = str(AUDIT_FILE.relative_to(ROOT))
    except ValueError:
        data["audit_file"] = str(AUDIT_FILE)
    try:
        entries = [json.loads(line) for line in AUDIT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, json.JSONDecodeError):
        entries = []
    data["history"] = list(reversed(entries[-80:]))
    return data


def decide(action_id, decision, manager):
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected")
    if not manager:
        raise ValueError("Manager identity is required")
    state = load_state()
    if not action_id.startswith(("ACT-SHORTAGE-", "ACT-SHIP-", "ACT-SOURCE-")):
        raise ValueError("Unknown proposed action")
    data = analyze()
    valid = (
        {"ACT-SHORTAGE-" + x["id"] for x in data["shortages"]}
        | {"ACT-SHIP-" + x["id"] for x in data["risks"]}
        | {"ACT-SOURCE-" + x["id"] for x in data["supplier_alerts"]}
    )
    if action_id not in valid:
        raise ValueError("Proposed action is no longer present in current analysis")
    policy = policy_check("manager_approval", manager_decision=decision)
    if not policy["allowed"]:
        raise PermissionError(policy["reason"])
    state[action_id] = {"decision": decision, "manager": manager[:100], "updated_at": datetime.now(timezone.utc).isoformat(), "execution": "not_executed"}
    save_state(state)
    audit("approval_decision", action_id, {"decision": decision, "manager": manager[:100], "policy": policy, "external_action": "not executed"})
    return state[action_id]


def simulate(action_id, manager):
    state = load_state()
    record = state.get(action_id)
    if not record or record.get("decision") != "approved":
        raise PermissionError("A manager must approve this action before demo simulation")
    if not manager:
        raise ValueError("Manager identity is required")
    approval_policy = policy_check("manager_approval", manager_decision=record.get("decision"))
    if not approval_policy["allowed"]:
        raise PermissionError(approval_policy["reason"])
    proposal = "supplier_quote" if action_id.startswith(("ACT-SHORTAGE-", "ACT-SOURCE-")) else "expedite"
    policy = policy_check(proposal, {"approved_limits": {}})
    if policy["allowed"]:
        raise RuntimeError("Unexpected policy configuration; refusing demo simulation")
    # Manager approval explicitly permits this local-only demonstration state change.
    state[action_id] = {**record, "execution": "demo_simulated_only", "simulated_by": manager[:100], "simulated_at": datetime.now(timezone.utc).isoformat()}
    save_state(state)
    audit("demo_action_simulated", action_id, {"manager": manager[:100], "result": "Local demo state only; no supplier/carrier contacted and no order or booking changed.", "policy": policy})
    return state[action_id]
