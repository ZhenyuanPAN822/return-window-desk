from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable


DATE_COLUMNS = ("purchase_date", "date", "order_date", "ordered_at", "created_at")
MERCHANT_COLUMNS = ("merchant", "store", "retailer", "vendor", "seller")
ITEM_COLUMNS = ("item", "product", "product_name", "description", "title")
ORDER_COLUMNS = ("order_id", "order", "order_number", "invoice", "receipt", "ref")
AMOUNT_COLUMNS = ("amount", "total", "price", "item_total", "order_total")
CATEGORY_COLUMNS = ("category", "type", "department")
STATUS_COLUMNS = ("status", "condition", "return_status")


DEFAULT_POLICIES = {
    "amazon": {"return_days": 30, "warranty_days": 365, "method": "online return center", "notes": "Marketplace items may vary."},
    "target": {"return_days": 90, "warranty_days": 365, "method": "store or online return", "notes": "Electronics can have shorter windows."},
    "walmart": {"return_days": 90, "warranty_days": 365, "method": "store or online return", "notes": "Marketplace items may vary."},
    "best buy": {"return_days": 15, "warranty_days": 365, "method": "store or online return", "notes": "Membership status can change window."},
    "apple": {"return_days": 14, "warranty_days": 365, "method": "Apple Store or online", "notes": "Carrier financed devices can differ."},
    "ikea": {"return_days": 365, "warranty_days": 365, "method": "store return", "notes": "Opened items and mattresses may vary."},
    "costco": {"return_days": 90, "warranty_days": 365, "method": "warehouse or online", "notes": "Electronics often have 90-day return window."},
    "generic": {"return_days": 30, "warranty_days": 365, "method": "check merchant policy", "notes": "Default estimate; verify before action."},
}

TEXT_FIELD_PATTERNS = {
    "order_id": r"(?:order|receipt|invoice)\s*(?:#|number|no\.?)?\s*[:\-]?\s*([A-Z0-9\-]{4,})",
    "merchant": r"(?:merchant|store|retailer|seller)\s*[:\-]\s*([^\n]+)",
    "item": r"(?:item|product|description)\s*[:\-]\s*([^\n]+)",
    "purchase_date": r"(?:purchase date|order date|date)\s*[:\-]\s*([A-Za-z0-9,/\- ]{6,20})",
    "amount": r"(?:total|amount|price)\s*[:\-]\s*\$?\s*([0-9,]+(?:\.\d{2})?)",
}


@dataclass
class Purchase:
    order_id: str
    merchant: str
    item: str
    purchase_date: str
    amount: float
    category: str = "general"
    status: str = "keep_or_review"
    notes: str = ""
    source: str = "csv"
    receipt_available: bool = True
    unopened: bool = True
    policy_key: str = "generic"
    confidence: float = 0.8
    needs_review: bool = False


@dataclass
class Policy:
    merchant_key: str
    return_days: int
    warranty_days: int
    method: str
    notes: str = ""


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def find_column(headers: Iterable[str], candidates: Iterable[str]) -> str | None:
    normalized = {normalize_header(header): header for header in headers}
    for candidate in candidates:
        key = normalize_header(candidate)
        if key in normalized:
            return normalized[key]
    return None


def parse_date(value: str) -> date:
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%b %d %Y", "%B %d %Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    match = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    raise ValueError(f"Could not parse date: {value!r}")


def parse_amount(value: str | float | int) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^0-9.\-]", "", str(value or ""))
    if cleaned in ("", "-", "."):
        return 0.0
    return abs(float(cleaned))


def parse_bool(value: object, default: bool = True) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "open", "available"}


def merchant_key(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
    for key in DEFAULT_POLICIES:
        if key != "generic" and key in text:
            return key
    return text.split()[0] if text else "generic"


def load_policies(policy_json: str | None = None) -> dict[str, Policy]:
    raw = dict(DEFAULT_POLICIES)
    if policy_json:
        custom = json.loads(policy_json)
        for key, value in custom.items():
            raw[merchant_key(key)] = value
    return {
        key: Policy(
            merchant_key=key,
            return_days=int(value.get("return_days", 30)),
            warranty_days=int(value.get("warranty_days", 365)),
            method=value.get("method", "check merchant policy"),
            notes=value.get("notes", ""),
        )
        for key, value in raw.items()
    }


def parse_csv_purchases(csv_text: str) -> tuple[list[Purchase], dict]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row.")
    headers = reader.fieldnames
    date_col = find_column(headers, DATE_COLUMNS)
    merchant_col = find_column(headers, MERCHANT_COLUMNS)
    item_col = find_column(headers, ITEM_COLUMNS)
    order_col = find_column(headers, ORDER_COLUMNS)
    amount_col = find_column(headers, AMOUNT_COLUMNS)
    category_col = find_column(headers, CATEGORY_COLUMNS)
    status_col = find_column(headers, STATUS_COLUMNS)

    missing = []
    if not date_col:
        missing.append("purchase date column such as purchase_date, order_date, date")
    if not merchant_col:
        missing.append("merchant column such as merchant, store, retailer")
    if not item_col:
        missing.append("item column such as item, product, description")
    if missing:
        raise ValueError("Missing required CSV fields: " + "; ".join(missing))

    purchases: list[Purchase] = []
    row_errors: list[str] = []
    for index, row in enumerate(reader, start=2):
        try:
            merchant = str(row.get(merchant_col, "")).strip()
            item = str(row.get(item_col, "")).strip()
            purchases.append(
                Purchase(
                    order_id=str(row.get(order_col, "") or f"row-{index}").strip(),
                    merchant=merchant,
                    item=item,
                    purchase_date=parse_date(str(row.get(date_col, ""))).isoformat(),
                    amount=parse_amount(row.get(amount_col, "")) if amount_col else 0.0,
                    category=str(row.get(category_col, "") or "general").strip(),
                    status=str(row.get(status_col, "") or "keep_or_review").strip().lower(),
                    source="csv",
                    receipt_available=parse_bool(row.get("receipt_available"), True),
                    unopened=parse_bool(row.get("unopened"), True),
                    policy_key=merchant_key(merchant),
                    confidence=0.85 if order_col and amount_col else 0.72,
                    needs_review=not bool(order_col and amount_col),
                )
            )
        except Exception as exc:
            row_errors.append(f"row {index}: {exc}")

    return purchases, {
        "detected_columns": {
            "date": date_col,
            "merchant": merchant_col,
            "item": item_col,
            "order_id": order_col,
            "amount": amount_col,
            "category": category_col,
            "status": status_col,
        },
        "purchase_count": len(purchases),
        "row_errors": row_errors[:10],
    }


def parse_receipt_text(text: str) -> tuple[list[Purchase], dict]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", text.strip()) if block.strip()]
    purchases: list[Purchase] = []
    rejected: list[str] = []
    for index, block in enumerate(blocks, start=1):
        fields: dict[str, str] = {}
        for name, pattern in TEXT_FIELD_PATTERNS.items():
            match = re.search(pattern, block, re.IGNORECASE)
            if match:
                fields[name] = match.group(1).strip()
        if not {"merchant", "item", "purchase_date"}.issubset(fields):
            rejected.append(block[:120])
            continue
        try:
            merchant = fields["merchant"]
            purchases.append(
                Purchase(
                    order_id=fields.get("order_id", f"text-{index}"),
                    merchant=merchant,
                    item=fields["item"],
                    purchase_date=parse_date(fields["purchase_date"]).isoformat(),
                    amount=parse_amount(fields.get("amount", 0)),
                    category="general",
                    source="receipt-text",
                    policy_key=merchant_key(merchant),
                    confidence=0.74 if "amount" in fields and "order_id" in fields else 0.58,
                    needs_review=not ("amount" in fields and "order_id" in fields),
                    notes="Parsed from pasted receipt/order text.",
                )
            )
        except Exception as exc:
            rejected.append(f"{block[:80]} ({exc})")
    return purchases, {"purchase_count": len(purchases), "rejected_blocks": rejected[:10]}


def normalize_manual(payload: dict) -> Purchase:
    merchant = payload.get("merchant", "")
    return Purchase(
        order_id=payload.get("order_id") or "manual-entry",
        merchant=merchant,
        item=payload.get("item", ""),
        purchase_date=parse_date(payload.get("purchase_date", "")).isoformat(),
        amount=parse_amount(payload.get("amount", 0)),
        category=payload.get("category") or "general",
        status=payload.get("status") or "keep_or_review",
        notes=payload.get("notes") or "",
        source="manual",
        receipt_available=bool(payload.get("receipt_available", True)),
        unopened=bool(payload.get("unopened", True)),
        policy_key=merchant_key(merchant),
        confidence=0.68,
        needs_review=True,
    )


def analyze_purchases(purchases: list[Purchase], policy_json: str | None = None, today: str | None = None) -> dict:
    current = parse_date(today) if today else date.today()
    policies = load_policies(policy_json)
    items = []
    for purchase in purchases:
        policy = policies.get(purchase.policy_key, policies["generic"])
        bought = parse_date(purchase.purchase_date)
        return_deadline = bought + timedelta(days=policy.return_days)
        warranty_deadline = bought + timedelta(days=policy.warranty_days)
        days_to_return = (return_deadline - current).days
        days_to_warranty = (warranty_deadline - current).days
        status = (purchase.status or "").lower()
        flags = []
        if days_to_return < 0:
            flags.append("return_window_closed")
        elif days_to_return <= 7:
            flags.append("return_deadline_soon")
        if days_to_warranty < 0:
            flags.append("warranty_expired")
        elif days_to_warranty <= 30:
            flags.append("warranty_deadline_soon")
        if not purchase.receipt_available:
            flags.append("missing_receipt")
        if purchase.needs_review:
            flags.append("needs_human_review")
        if status in ("return", "refund", "broken", "defective", "wrong_item"):
            flags.append("action_requested")
        if not purchase.unopened:
            flags.append("opened_item_policy_risk")

        priority = priority_score(purchase, days_to_return, days_to_warranty, flags)
        items.append(
            {
                **asdict(purchase),
                "return_deadline": return_deadline.isoformat(),
                "warranty_deadline": warranty_deadline.isoformat(),
                "days_to_return_deadline": days_to_return,
                "days_to_warranty_deadline": days_to_warranty,
                "policy": asdict(policy),
                "priority_score": priority,
                "recommended_action": recommended_action(days_to_return, days_to_warranty, flags),
                "evidence_checklist": evidence_checklist(purchase, flags),
                "risk_flags": flags,
            }
        )

    action_queue = sorted(items, key=lambda row: row["priority_score"], reverse=True)
    summary = {
        "purchase_count": len(items),
        "open_return_windows": sum(1 for row in items if row["days_to_return_deadline"] >= 0),
        "return_deadline_soon": sum(1 for row in items if "return_deadline_soon" in row["risk_flags"]),
        "warranty_deadline_soon": sum(1 for row in items if "warranty_deadline_soon" in row["risk_flags"]),
        "missing_receipts": sum(1 for row in items if "missing_receipt" in row["risk_flags"]),
        "estimated_value_at_risk": round(sum(row["amount"] for row in items if row["priority_score"] >= 50), 2),
    }
    return {
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "summary": summary,
        "action_queue": action_queue,
        "policy_table": {key: asdict(value) for key, value in policies.items()},
        "method_notes": [
            "Deadlines are calculated from imported purchase dates and local policy rules.",
            "Merchant policies vary; verify policy before taking action.",
            "This product prepares operational checklists and is not legal advice.",
        ],
    }


def priority_score(purchase: Purchase, days_to_return: int, days_to_warranty: int, flags: list[str]) -> int:
    score = 0
    if "action_requested" in flags:
        score += 30
    if 0 <= days_to_return <= 7:
        score += 30
    elif 8 <= days_to_return <= 14:
        score += 18
    if 0 <= days_to_warranty <= 30:
        score += 15
    if purchase.amount >= 250:
        score += 18
    elif purchase.amount >= 100:
        score += 10
    if "missing_receipt" in flags:
        score += 12
    if "opened_item_policy_risk" in flags:
        score += 8
    if "return_window_closed" in flags and "warranty_expired" in flags:
        score = max(0, score - 25)
    return min(100, score)


def recommended_action(days_to_return: int, days_to_warranty: int, flags: list[str]) -> str:
    if "action_requested" in flags and days_to_return >= 0:
        return "start_return_now"
    if 0 <= days_to_return <= 7:
        return "decide_before_return_window_closes"
    if "missing_receipt" in flags:
        return "find_or_export_receipt"
    if 0 <= days_to_warranty <= 30:
        return "prepare_warranty_claim_evidence"
    if "return_window_closed" in flags and days_to_warranty >= 0:
        return "warranty_only_path"
    return "monitor"


def evidence_checklist(purchase: Purchase, flags: list[str]) -> list[str]:
    checklist = ["receipt or order confirmation", "item photos", "merchant return or warranty policy", "payment proof"]
    if "action_requested" in flags:
        checklist.append("reason for return or defect description")
    if not purchase.unopened:
        checklist.append("condition photos because opened items may have policy restrictions")
    if "missing_receipt" in flags:
        checklist.append("search email, account order history, or card statement for proof")
    return checklist


def markdown_report(report: dict) -> str:
    lines = ["# Return Window Desk Report", "", f"Generated: {report['generated_at']}", "", "## Summary", ""]
    for key, value in report["summary"].items():
        lines.append(f"- {key.replace('_', ' ').title()}: {value}")
    lines.extend(["", "## Priority Queue", ""])
    for row in report["action_queue"]:
        lines.append(
            f"- **{row['merchant']} - {row['item']}**: {row['recommended_action']} "
            f"(score {row['priority_score']}, return deadline {row['return_deadline']}, warranty deadline {row['warranty_deadline']})"
        )
        lines.append(f"  - Flags: {', '.join(row['risk_flags']) or 'none'}")
        lines.append(f"  - Evidence: {', '.join(row['evidence_checklist'])}")
    lines.extend(["", "## Method Notes", ""])
    for note in report["method_notes"]:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def save_outputs(report: dict, output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "return-window-report.json"
    md_path = output_dir / "return-window-report.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_path.write_text(markdown_report(report), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(md_path)}


def load_sample(path: Path) -> tuple[list[Purchase], dict]:
    return parse_csv_purchases(path.read_text(encoding="utf-8"))
