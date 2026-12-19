"""Offline tests. Run python -B tests/programming.py from the repository root."""

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kaikou.scripts import programming as course


SAMPLES = {
    "py-01": {"days": 4, "total": 10},
    "sql-02": {
        "A": {"units": 9, "boxes": 2},
        "B": {"units": 4, "boxes": 0},
        "C": {"units": 0, "boxes": 0},
    },
    "auto-03": {"accepted": [2, 4], "rejected": [1, 3, 5, 6, 7]},
}

TRANSFERS = {
    "py-01": {"days": 3, "total": 7},
    "sql-02": {
        "E": {"units": 8, "boxes": 3},
        "F": {"units": 0, "boxes": 1},
        "G": {"units": 1, "boxes": 1},
    },
    "auto-03": {"accepted": [1, 3, 6], "rejected": [2, 4, 5]},
}


class ProgrammingTests(unittest.TestCase):
    def test_practice_and_transfer_are_distinct_and_repeatable(self):
        self.assertEqual(course.lesson_ids(), list(SAMPLES))
        for key, value in SAMPLES.items():
            with self.subTest(key=key):
                prompt = course.prompt(key)
                self.assertEqual(prompt, course.prompt(key))
                self.assertNotEqual(prompt, course.transfer_prompt(key))
                for text in (prompt, course.transfer_prompt(key)):
                    self.assertNotIn("JSON", text)
                    self.assertNotIn("html preview", text)
                    self.assertNotIn(json.dumps(value), text)
                original = copy.deepcopy(value)
                for check, correct, wrong in (
                    (course.check, value, TRANSFERS[key]),
                    (course.check_transfer, TRANSFERS[key], value),
                ):
                    verdict = check(key, correct)
                    self.assertIs(verdict["passed"], True)
                    self.assertIn("样例", verdict["feedback"])
                    self.assertIs(check(key, wrong)["passed"], False)
                self.assertEqual(value, original)

    def test_no_code_or_implicit_type_conversions(self):
        for key in SAMPLES:
            for invalid in (None, [], "raise SystemExit", {}, dict(SAMPLES[key], extra=1)):
                with self.subTest(key=key, invalid=invalid):
                    result = course.check(key, invalid)
                    self.assertIs(result["passed"], False)
                    self.assertTrue(result["feedback"])
        for invalid in (4.0, "4", True):
            self.assertFalse(course.check("py-01", {"days": invalid, "total": 10})["passed"])
        mixed = copy.deepcopy(SAMPLES["sql-02"])
        mixed["C"]["units"] = False
        self.assertFalse(course.check("sql-02", mixed)["passed"])

    def test_misconceptions_get_specific_feedback(self):
        for count in (3, 5):
            verdict = course.check("py-01", {"days": count, "total": 10})
            self.assertFalse(verdict["passed"])
            self.assertIn("0", verdict["feedback"])
        doubled = copy.deepcopy(SAMPLES["sql-02"])
        doubled["A"]["units"] *= 2
        self.assertIn("连接", course.check("sql-02", doubled)["feedback"])
        invalid = {"accepted": [2, 3], "rejected": [1, 4, 5, 6, 7]}
        self.assertIn("第 3 行", course.check("auto-03", invalid)["feedback"])

    def test_row_numbers_form_a_partition(self):
        for invalid in ([2, 2, 4], [4, 2], [True, 4], [2, 8], []):
            result = course.check("auto-03", dict(SAMPLES["auto-03"], accepted=invalid))
            self.assertFalse(result["passed"])

    def test_unknown_lesson_is_not_a_default(self):
        for call in (course.prompt, course.transfer_prompt):
            with self.assertRaises(ValueError):
                call("unknown")
        with self.assertRaises(ValueError):
            course.check("unknown", {})


if __name__ == "__main__":
    unittest.main()
