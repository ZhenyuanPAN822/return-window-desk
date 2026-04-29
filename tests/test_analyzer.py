import unittest
from pathlib import Path

from return_window_desk.analyzer import (
    analyze_purchases,
    load_policies,
    normalize_manual,
    parse_csv_purchases,
    parse_receipt_text,
)


class ReturnWindowAnalyzerTests(unittest.TestCase):
    def test_flexible_csv_mapping(self):
        csv_text = "date,store,product,total\n2026-04-20,Best Buy,Monitor,329.99\n"
        purchases, metadata = parse_csv_purchases(csv_text)
        self.assertEqual(len(purchases), 1)
        self.assertEqual(metadata["detected_columns"]["merchant"], "store")
        self.assertEqual(purchases[0].policy_key, "best buy")

    def test_missing_required_csv_fields(self):
        with self.assertRaisesRegex(ValueError, "Missing required CSV fields"):
            parse_csv_purchases("date,total\n2026-04-20,10.00\n")

    def test_receipt_text_parser(self):
        text = Path(__file__).resolve().parents[1] / "examples" / "receipt_paste.txt"
        purchases, metadata = parse_receipt_text(text.read_text(encoding="utf-8"))
        self.assertEqual(len(purchases), 3)
        self.assertEqual(len(metadata["rejected_blocks"]), 1)

    def test_manual_entry_normalization(self):
        purchase = normalize_manual({"merchant": "Amazon", "item": "Desk", "purchase_date": "2026-04-01", "amount": "99"})
        self.assertEqual(purchase.policy_key, "amazon")
        self.assertTrue(purchase.needs_review)

    def test_policy_override(self):
        policies = load_policies('{"Best Buy": {"return_days": 30, "warranty_days": 730, "method": "custom"}}')
        self.assertEqual(policies["best buy"].return_days, 30)
        self.assertEqual(policies["best buy"].warranty_days, 730)

    def test_analysis_prioritizes_soon_deadline(self):
        csv_text = "purchase_date,merchant,item,order_id,amount,status\n2026-04-20,Best Buy,Monitor,1,329.99,return\n"
        purchases, _ = parse_csv_purchases(csv_text)
        report = analyze_purchases(purchases, today="2026-04-29")
        self.assertEqual(report["summary"]["purchase_count"], 1)
        self.assertEqual(report["action_queue"][0]["recommended_action"], "start_return_now")
        self.assertGreaterEqual(report["action_queue"][0]["priority_score"], 50)

    def test_sample_fixture_has_depth(self):
        sample = Path(__file__).resolve().parents[1] / "samples" / "sample_purchases.csv"
        purchases, _ = parse_csv_purchases(sample.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(purchases), 20)
        report = analyze_purchases(purchases, today="2026-04-29")
        self.assertGreater(report["summary"]["estimated_value_at_risk"], 0)
        self.assertTrue(any(row["evidence_checklist"] for row in report["action_queue"]))


if __name__ == "__main__":
    unittest.main()

