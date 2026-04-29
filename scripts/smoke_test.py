from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from return_window_desk.analyzer import analyze_purchases, load_sample, parse_receipt_text, save_outputs


def main() -> None:
    purchases, metadata = load_sample(ROOT / "samples" / "sample_purchases.csv")
    if metadata["purchase_count"] < 20:
        raise SystemExit("sample fixture is too small")
    text_purchases, text_meta = parse_receipt_text((ROOT / "examples" / "receipt_paste.txt").read_text(encoding="utf-8"))
    if text_meta["purchase_count"] != 3:
        raise SystemExit("receipt text parser did not extract expected purchases")
    report = analyze_purchases(purchases + text_purchases, today="2026-04-29")
    if report["summary"]["purchase_count"] < 23:
        raise SystemExit("analysis did not include all purchases")
    paths = save_outputs(report, ROOT / "outputs")
    for path in paths.values():
        if not Path(path).exists():
            raise SystemExit(f"missing output: {path}")
    print("Smoke test passed: sample CSV, receipt text parsing, deadline analysis, and exports work.")


if __name__ == "__main__":
    main()

