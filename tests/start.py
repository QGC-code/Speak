"""Offline first-reply checks. Run python -B tests/start.py from the repository.

These check the repository rules and markup, not deployment or live client behavior.
"""

import io
import json
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kaikou.scripts import cards, lesson


class FirstReply(unittest.TestCase):
    def setUp(self):
        skill = (ROOT / "kaikou" / "SKILL.md").read_text(encoding="utf-8-sig")
        _, self.metadata, body = skill.split("---", 2)
        before, after = body.index("\n## 2."), body.index("\n## 7.")
        self.studio = body[before:after]

    def test_trigger_in_description_and_studio_excerpt(self):
        description = re.search(r"(?m)^description:\s*(.+)$", self.metadata)
        self.assertIsNotNone(description)
        for target in (description.group(1), self.studio):
            self.assertIn("开始学英语", target)
            self.assertIn("html preview", target)

    def test_resume_is_automatic_cards_are_optional(self):
        launcher = (ROOT / "kaikou/agents/openai.yaml").read_text(encoding="utf-8-sig")
        self.assertIn("resume_practice", self.studio)
        for target in (self.metadata, self.studio, launcher):
            self.assertIn("按需", target)
            self.assertNotRegex(target, r"(?:首轮|第一条教学回复).{0,26}(?:默认|自动|必须).{0,28}(?:出卡|交互卡|html preview)")
        self.assertNotIn("有可练内容时，默认", self.studio)

    def test_when_to_offer_and_when_to_skip(self):
        self.assertIn("无需额外口令", self.studio)
        self.assertIn("先回忆再核对", self.studio)
        self.assertIn("易混表达", self.studio)
        self.assertRegex(self.studio, r"自然对话[^\n]*完整朗读[^\n]*不出卡")
        self.assertRegex(self.studio, r"迁移待答[^\n]*默认用文字")

    def test_no_minimum_deck_size_per_lesson(self):
        for mode, cap in lesson.LIMITS.items():
            with self.subTest(mode=mode):
                lesson.validate(mode, "Call me later.", {"call": "chunk"}, cards=[])
                row = next(line for line in self.studio.splitlines() if line.startswith(mode + " |"))
                self.assertEqual(row.split("|")[4].strip(), "0–" + str(cap.cards))

    def test_pending_question_never_preloads_help(self):
        rule = next((p for p in self.studio.split("\n- ") if "render_prompt" in p), "")
        self.assertRegex(rule, r"(?:待答|未答|脱稿)[^\n]{0,200}(?:题面|题卡|原题)")
        for word in ("答案", "翻译", "提示", "目标词", "隐藏", "脚本"):
            self.assertRegex(rule, rf"(?:不|禁|无)[^。\n]{{0,90}}{word}")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.text, self.question = [], [], []
        self.in_details = self.in_summary = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "details":
            self.in_details = True
        if tag == "summary":
            self.in_summary = True

    def handle_endtag(self, tag):
        if tag == "details":
            self.in_details = False
        if tag == "summary":
            self.in_summary = False

    def handle_data(self, data):
        self.text.append(data)
        if self.in_details and not self.in_summary:
            self.question.append(data)


class PromptCard(unittest.TestCase):
    def render(self, prompt):
        self.assertTrue(callable(getattr(cards, "render_prompt", None)), "missing render_prompt(prompt)")
        return cards.render_prompt(prompt)

    def test_rejects_empty_prompt_or_archive_objects(self):
        for value in ("", " \n\t", None, False, 12, ["A question?"], {"prompt": "A question?", "back": "PRIVATE"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.render(value)

    def test_cli_accepts_only_the_original_question(self):
        request = {"stage": "prompt", "prompt": "What would you change about the room?"}
        with patch("sys.stdin", io.StringIO(json.dumps(request))), patch("sys.stdout", io.StringIO()) as out:
            cards.main()
            self.assertEqual(out.getvalue().strip(), self.render(request["prompt"]))
        request["archive"] = {"answer": "PRIVATE"}
        with patch("sys.stdin", io.StringIO(json.dumps(request))), patch("sys.stdout", io.StringIO()) as out:
            with self.assertRaises(ValueError):
                cards.main()
            self.assertEqual(out.getvalue(), "")

    def inspect(self, prompt):
        result = self.render(prompt).strip()
        self.assertTrue(result.startswith("```html preview\n"))
        self.assertTrue(result.endswith("\n```"))
        self.assertEqual(result.count("```"), 2)
        html = result.split("\n", 1)[1].rsplit("\n", 1)[0]
        page = Page()
        page.feed(html)
        page.close()
        for tag, attrs in page.tags:
            self.assertNotIn(tag, {"script", "form", "input", "iframe", "object", "embed", "img", "link", "a"})
            self.assertFalse(any(key.startswith("on") for key in attrs))
            self.assertFalse({"src", "srcset", "href", "action", "formaction", "http-equiv"} & attrs.keys())
        self.assertNotRegex(html, r"(?i)\b(?:fetch|XMLHttpRequest|WebSocket|sendBeacon|postMessage|"
                                  r"localStorage|sessionStorage|indexedDB|callTool|save_learning_stage|"
                                  r"submit_answer|innerHTML|insertAdjacentHTML)\b|@import|url\s*\(")
        self.assertNotRegex(html, r'(?i)答案|翻译|译文|参考表达|目标词|提示词|示范句|'
                                  r'\b(?:answer|translation|hint|target|back|note)\b')
        self.assertEqual("".join(page.text).count(prompt), 1)
        self.assertEqual("".join(page.question).strip(), prompt)
        return page

    def test_one_question_with_show_hide_control(self):
        page = self.inspect("What did you do when the train was delayed?")
        tags = [tag for tag, _ in page.tags]
        self.assertEqual(tags.count("details"), 1)
        self.assertEqual(tags.count("summary"), 1)
        self.assertIn("open", page.tags[tags.index("details")][1])

    def test_lesson_text_cannot_create_markup_or_escape_preview(self):
        prompt = 'Why use </script><img src=x> & "```" here?'
        self.inspect(prompt)


if __name__ == "__main__":
    unittest.main()
