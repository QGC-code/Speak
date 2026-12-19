"""Run from the repository root with python -B tests/quality.py."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kaikou.scripts import quality as q


class Cases(unittest.TestCase):
    def test_order_and_separation(self):
        ids = ["qa-01", "qa-02", "qa-03"]
        self.assertEqual(q.lesson_ids(), ids)
        q.lesson_ids().clear()
        self.assertEqual(q.lesson_ids(), ids)
        for key in ids:
            self.assertNotEqual(q.prompt(key), q.transfer_prompt(key))
            for transfer, reader in [(False, q.prompt), (True, q.transfer_prompt)]:
                front = reader(key)
                more = q.evidence(key, transfer=transfer)
                self.assertTrue(front and more and front != more)
                self.assertNotIn(more, front)
                self.assertNotIn("参考答案", front)
                self.assertNotIn("复查数据", front)
                self.assertIn("复查数据", more)
                self.assertEqual(front, reader(key))
        for reader in (q.prompt, q.evidence, q.transfer_prompt):
            with self.assertRaises(ValueError):
                reader("py-01")
        for check in (q.check, q.check_transfer):
            with self.assertRaises(ValueError):
                check("qa-99", {})

    def verify(self, checker, key, value, expected):
        original = copy.deepcopy(value)
        result = checker(key, value)
        self.assertIs(result["passed"], expected)
        self.assertIsInstance(result["feedback"], str)
        self.assertTrue(result["feedback"].strip())
        if expected:
            self.assertIn("未观察", result["feedback"])
        self.assertEqual(value, original)

    def test_rate_and_priority(self):
        original = {"A": 1, "B": 4.0, "priority": "b"}
        self.verify(q.check, "qa-01", original, True)
        for changes in ({"priority": "A"}, {"A": True}, {"B": 0.04}, {"A": "1%"}):
            self.verify(q.check, "qa-01", dict(original, **changes), False)
        self.verify(q.check_transfer, "qa-01", original, False)
        self.verify(q.check_transfer, "qa-01", {"A": 3, "B": 1, "priority": "A"}, True)

    def test_matched_pairs_are_unordered(self):
        for pair in ("CA", "bd"):
            self.verify(q.check, "qa-02", {"groups": list(pair)}, True)
            self.verify(q.check_transfer, "qa-02", {"groups": list(pair)}, False)
        for pair in ("AD", "cb"):
            self.verify(q.check_transfer, "qa-02", {"groups": list(pair)}, True)
            self.verify(q.check, "qa-02", {"groups": list(pair)}, False)
        for bad in ("AC", ["A", "A"], ["A", "B"], ["B", "D", "A"], ["B", {}]):
            self.verify(q.check, "qa-02", {"groups": bad}, False)

    def test_adjusted_change_can_be_negative(self):
        original = {"pilot_pp": 3, "control_pp": 1, "net_pp": 2}
        other = {"pilot_pp": 2, "control_pp": 3, "net_pp": -1}
        self.verify(q.check, "qa-03", original, True)
        self.verify(q.check_transfer, "qa-03", other, True)
        self.verify(q.check_transfer, "qa-03", dict(other, net_pp=1), False)
        self.verify(q.check, "qa-03", dict(original, control_pp=True), False)
        self.verify(q.check, "qa-03", dict(original, net_pp=2 * 10**500), False)

    def test_no_credit_for_missing_or_unstructured_answers(self):
        for key in q.lesson_ids():
            for checker in (q.check, q.check_transfer):
                for value in (None, "", True, [], {"why": "需进一步核查"}, {}):
                    self.verify(checker, key, value, False)


if __name__ == "__main__":
    unittest.main()
