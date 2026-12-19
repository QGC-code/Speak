"""Run with python -B tests/learning.py. Tests in-memory transitions on synthetic cases."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kaikou.scripts import learning as ls


def event(s, key, raw, fields=None, **extra):
    return dict(subject=s["subject"], lesson=s["lesson"], revision=s["revision"],
                event_id=key, raw=raw, fields=fields, **extra)


class Studio(unittest.TestCase):
    def test_routing(self):
        for expected, commands in [
            ("english", ["开始学英语", "开口", "继续开口", "练口语吧！"]),
            ("programming", ["开始学编程！", " 继续编程", "练 SQL"]),
            ("quality", ["开始学质量工程", "继续练质量工程", "质量工程"]),
            ("menu", ["Learning Studio", "开始学习", "继续"]),
            (None, ["帮我升级开口", "帮我写程序", "翻译“开始学英语”", "分析这张质量工单"])
        ]:
            for cmd in commands:
                self.assertEqual(ls.route(cmd), expected, cmd)
        self.assertEqual(ls.route("继续", "quality"), "quality")
        self.assertEqual(ls.route("开始学英语", "quality"), "english")

    def test_english_is_not_a_new_course_store(self):
        with self.assertRaises(ValueError):
            ls.start("english")
        with self.assertRaises(ValueError):
            ls.start("quality", "sql-02")

    def test_resume_retry_isolation_and_replay(self):
        s = ls.start("programming")
        ev = event(s, "a", "三天，共十本", {"days": 3, "total": 10})
        t = ls.respond(s, ev)
        self.assertEqual(s["revision"], 0)
        self.assertEqual(t["phase"], "practice")
        self.assertEqual(ls.respond(t, ev), t)
        for bad in [dict(ev, raw="改答"), dict(ev, event_id="b"),
                    dict(ev, subject="quality", revision=1), dict(ev, revision=1, lesson="sql-02")]:
            with self.assertRaises(ValueError):
                ls.respond(t, bad)
        loaded = json.loads(json.dumps(t))
        self.assertEqual(ls.question(t), ls.question(loaded))
        self.assertEqual(t["history"][0]["raw"], ev["raw"])
        self.assertNotIn("html preview", ls.question(t))

    def test_programming_requires_reasoning_and_transfer(self):
        s = ls.start("programming")
        t = ls.respond(s, event(s, "first", "四天十本", {"days": 4, "total": 10}))
        self.assertEqual(t["phase"], "explain")
        self.assertNotEqual(ls.question(s), ls.question(t))
        u = ls.respond(t, event(t, "logic", "只排除缺报", accepted=True))
        self.assertEqual(u["phase"], "transfer")
        self.assertIn("失物", ls.question(u))
        v = ls.respond(u, event(u, "second", "三天七件", {"days": 3, "total": 7}))
        self.assertEqual(v["phase"], "transfer_explain")
        w = ls.respond(v, event(v, "edge", "全没上报时没有有效记录", accepted=True))
        self.assertEqual(w["phase"], "complete")
        self.assertEqual(ls.advance(w)["lesson"], "sql-02")
        self.assertEqual(ls.advance(w)["history"], w["history"])
        self.assertNotIn("mastered", w)
        with self.assertRaises(ValueError):
            ls.advance(u)

    def test_confirm_reasoning_before_showing_evidence(self):
        s = ls.start("quality")
        original = deepcopy(s)
        self.assertNotIn("深色", ls.question(s))
        ev = event(s, "calc", "1% 和 4%，先查 B", {"A": 1, "B": 4, "priority": "B"})
        t = ls.respond(s, ev)
        self.assertNotIn("深色", ls.question(t))
        u = ls.respond(t, event(t, "reason", "按同口径抽检比例", accepted=True))
        self.assertEqual(u["phase"], "evidence")
        self.assertIn("深色", ls.question(u))
        v = ls.respond(u, event(u, "weak", "必然是产线问题", accepted=False))
        self.assertEqual(v["phase"], "evidence")
        w = ls.respond(v, event(v, "revise", "同图案比较，再按批次抽样", accepted=True))
        self.assertEqual(w["phase"], "transfer")
        self.assertEqual(s, original)

    def test_cards_are_optional_and_not_part_of_attempts(self):
        for s in ("practice", "transfer", "evidence", "conversation", "exam", "unknown"):
            self.assertFalse(ls.offer_card(s, "recall"))
        self.assertTrue(ls.offer_card("review", "recall"))
        self.assertTrue(ls.offer_card("correction", "contrast"))
        self.assertFalse(ls.offer_card("feedback", "contrast"))
        self.assertFalse(ls.offer_card("review", "recall", text_only=True))
        self.assertFalse(ls.offer_card("review", "recall", remaining=0))
        self.assertFalse(ls.offer_card("feedback", None))

    def test_controls_do_not_count_as_submissions(self):
        s = ls.start("programming")
        t = ls.respond(s, event(s, "answer", "四天十本", {"days": 4, "total": 10}))
        for cmd in ("暂停", "继续", "换科", "翻卡", "开始学英语", "练 SQL", "质量工程",
                    "下一张", "上一张", "查看答案", "再讲一遍", "显示提示", "今天到这里"):
            self.assertEqual(ls.respond(s, event(s, "not-an-answer", cmd)), s)
            self.assertEqual(ls.respond(t, event(t, "not-an-answer", cmd, accepted=True)), t)

    def test_direct_lesson_request(self):
        self.assertEqual(ls.requested_lesson("练 SQL！"), "sql-02")
        self.assertEqual(ls.requested_lesson("学导入校验"), "auto-03")
        self.assertEqual(ls.requested_lesson("开始练质量工程"), None)
        self.assertEqual(ls.requested_lesson("学 Python"), "py-01")
        self.assertEqual(ls.requested_lesson("翻译这段SQL"), None)


if __name__ == "__main__":
    unittest.main()
