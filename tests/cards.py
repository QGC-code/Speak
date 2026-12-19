"""Offline checks for the chat card renderer. Run `python -B tests/cards.py` from the repo root."""

import copy
import json
import os
import re
import sys
import unittest
from html.parser import HTMLParser


def reject_io(event, args):
    """Fail on attempted writes, outgoing connections or subprocesses, including on import."""
    if event == "open":
        if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise AssertionError("Renderer attempted a file write")
    if event in {
        "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.truncate", "os.system",
        "socket.connect", "socket.sendto", "socket.getaddrinfo", "subprocess.Popen",
    }:
        raise AssertionError(f"Unexpected renderer side effect: {event}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.addaudithook(reject_io)

sys.path.insert(0, "kaikou/scripts")
from cards import render


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self.active = False

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.blocks.append((dict(attrs), []))
            self.active = True

    def handle_data(self, data):
        if self.active:
            self.blocks[-1][1].append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False


class CardTests(unittest.TestCase):
    pair = {"front": "把门关上。", "back": "Close the door."}

    def unpack(self, markdown):
        lines = markdown.strip().splitlines()
        self.assertEqual(lines[0], "```html preview")
        self.assertEqual(lines[-1], "```")
        self.assertFalse(any(re.fullmatch(r" {0,3}`{3,}\s*", s) for s in lines[1:-1]))
        parser = Scripts()
        parser.feed("\n".join(lines[1:-1]))
        parser.close()
        self.assertFalse(parser.active, "Unclosed script element")
        data = []
        code = []
        for attrs, parts in parser.blocks:
            self.assertNotIn("src", attrs, "Preview must work offline")
            if attrs.get("id") == "deck" or attrs.get("type") == "application/json":
                self.assertEqual(attrs.get("id"), "deck")
                self.assertEqual(attrs.get("type"), "application/json")
                data.append(json.loads("".join(parts)))
            else:
                code.extend(parts)
        self.assertEqual(len(data), 1)
        self.assertIsInstance(data[0], list)
        js = "\n".join(code)
        self.assertTrue(js.strip(), "Missing interactive script")
        # Static guard only. Actual flipping and navigation require a browser.
        self.assertNotRegex(js, r"\b(localStorage|sessionStorage|indexedDB|XMLHttpRequest|WebSocket|"
                                r"sendBeacon|callTool|save_learning_stage|submit_answer)\b|\bfetch\s*\(")
        return data[0]

    def test_only_public_fields_and_no_input_mutation(self):
        rows = [
            {"front": "  把门关上。 ", "back": " Close the door.\t", "note": "  ",
             "id": "PRIVATE_ROW_386", "owner": {"email": "demo@example.invalid"}},
            {"front": " 开窗。 ", "back": "Open the window. ", "note": "  window = 窗户  ",
             "archive": "PRIVATE_ARCHIVE_402"},
        ]
        original = copy.deepcopy(rows)
        result = render(rows)
        self.assertEqual(rows, original)
        for marker in ("PRIVATE_ROW_386", "demo@example.invalid", "PRIVATE_ARCHIVE_402"):
            self.assertNotIn(marker, result)
        self.assertEqual(self.unpack(result), [
            self.pair, {"front": "开窗。", "back": "Open the window.", "note": "window = 窗户"},
        ])

    def test_untrusted_strings_stay_inside_json(self):
        row = {
            "front": '</ScRiPt><img src=x onerror="alert(1)">',
            "back": "Line one\n```\n```html preview\nLine two ` & < >",
            "note": "引号 \" ' \\ 结束符 </script><script>alert(2)</script> 🪁",
        }
        result = render([row])
        self.assertNotIn("<img src=x", result.lower())
        self.assertNotIn("<script>alert(2)", result.lower())
        self.assertEqual(self.unpack(result), [row])

    def test_stage_allowlist(self):
        for stage in ("reading", "correction", "review"):
            with self.subTest(stage=stage):
                self.assertEqual(self.unpack(render([self.pair], stage=stage)), [self.pair])
        for stage in ("test", "transfer", "exam", "unknown", ""):
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                render([self.pair], stage=stage)

    def test_missing_or_duplicate_cards(self):
        for rows in ([], [{}], [{"front": "x"}], [{"back": "x"}],
                     [dict(self.pair, front="  ")], [dict(self.pair, back="\n")],
                     [self.pair, {"front": " 把门关上。", "back": "Close the door. ", "note": "other"}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                render(rows)

    def test_limit_and_order(self):
        rows = [{"front": f"第{i}页", "back": f"Page {i}"} for i in range(1, 14)]
        self.assertEqual(self.unpack(render(rows[:12])), rows[:12])
        self.assertEqual(self.unpack(render(rows[:2], limit=2)), rows[:2])
        with self.assertRaises(ValueError):
            render(rows)
        with self.assertRaises(ValueError):
            render(rows[:3], limit=2)


if __name__ == "__main__":
    unittest.main()
