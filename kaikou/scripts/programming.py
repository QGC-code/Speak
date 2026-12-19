"""Read-only synthetic programming exercises. Never evaluate learner code or SQL."""

import json
import sqlite3
from contextlib import closing


_DATA = {
    "py-01": (
        ("图书馆每天借出的书本数", [3, None, 0, 5, 2]),
        ("车站每天收到的失物件数", [None, 0, 6, None, 1]),
    ),
    "sql-02": (
        ("网店订单", ["A", "B", "C"], [("A", 2), ("A", 2), ("A", 5), ("B", 4)], ["A", "A"]),
        ("展览物资单", ["E", "F", "G"], [("E", 4), ("E", 4), ("G", 1)], ["E", "E", "E", "F", "G"]),
    ),
    "auto-03": (
        ("入库单", [["A", None], ["A", 0], ["B", True], ["B", 7], ["A", 4], ["C", "2"], [" ", 4]]),
        ("领用单", [[" P ", 1], ["P", 3], ["Q", 0], ["R", -1], ["S", False], ["R", 2]]),
    ),
}


def lesson_ids():
    return list(_DATA)


def _data(key, transfer):
    if not isinstance(key, str) or key not in _DATA:
        raise ValueError("Unknown programming lesson")
    return _DATA[key][int(transfer)]


def _question(key, transfer):
    title, *values = _data(key, transfer)
    if key == "py-01":
        task = (
            f"{title}，按日期排列：{values[0]!r}。\n"
            "None 表示当天没上报，0 表示当天上报的数量为零。只统计上报过的天数和这几天的总量。"
            "分别有几天、一共多少本或多少件？你可以先手算，再用自己的话说说思路。"
        )
    elif key == "sql-02":
        ids, lines, boxes = values
        task = (
            f"{title}有三张表，每个数组元素是一行。\n"
            f"orders(id) = {json.dumps(ids)}\n"
            f"lines(id, qty) = {json.dumps(lines)}\n"
            f"boxes(id) = {json.dumps(boxes)}\n"
            "id 是单号。每条明细的 qty 是件数，每条装箱记录代表一箱。"
            "请按单号汇总件数和箱数，保留所有主单，缺少明细或箱子时对应指标填 0。"
            "先说出每张单的结果，也可以附上你的 SQL。"
        )
    else:
        task = (
            f"{title}按导入顺序排列，每行是 [单号, 数量]，行号从 1 开始。\n"
            f"{json.dumps(values[0])}\n"
            "单号须为去掉首尾空格后非空的字符串，数量须为非负整数，不接受布尔值、文本或空值。"
            "每个清理后的单号只收第一条合法记录。分别列出接收和拒绝的行号，按原顺序排列。"
        )
    return task


def prompt(lesson_id):
    return _question(lesson_id, False)


def transfer_prompt(lesson_id):
    return _question(lesson_id, True)


def _sql_reference(ids, lines, boxes):
    # Only built-in fixtures and static SQL ever reach the in-memory connection.
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE orders(id TEXT PRIMARY KEY);
            CREATE TABLE lines(id TEXT, qty INTEGER);
            CREATE TABLE boxes(id TEXT);
        """)
        db.executemany("INSERT INTO orders VALUES (?)", [(i,) for i in ids])
        db.executemany("INSERT INTO lines VALUES (?, ?)", lines)
        db.executemany("INSERT INTO boxes VALUES (?)", [(i,) for i in boxes])
        return {i: {"units": u, "boxes": b} for i, u, b in db.execute("""
            SELECT o.id, COALESCE(l.units, 0), COALESCE(b.n, 0)
            FROM orders o
            LEFT JOIN (SELECT id, SUM(qty) units FROM lines GROUP BY id) l ON l.id = o.id
            LEFT JOIN (SELECT id, COUNT(*) n FROM boxes GROUP BY id) b ON b.id = o.id
        """)}


def _accepted(rows):
    seen, accepted = set(), []
    for n, (code, qty) in enumerate(rows, 1):
        code = code.strip() if isinstance(code, str) else ""
        if code and code not in seen and type(qty) is int and qty >= 0:
            seen.add(code)
            accepted.append(n)
    return accepted


def _pair(obj, first, second):
    return (isinstance(obj, dict) and obj.keys() == {first, second}
            and all(type(value) is int and value >= 0 for value in obj.values()))


def _issue(key, submission, transfer):
    _, *values = _data(key, transfer)
    if not isinstance(submission, dict):
        return "先提交题目要求的 JSON 对象。代码可以分开发。"
    if key == "py-01":
        if not _pair(submission, "days", "total"):
            return "只填 days 和 total 两个非负整数。"
        reports = [n for n in values[0] if n is not None]
        if submission["days"] != len(reports):
            return "逐天标记有没有上报。记录为 0 和记录为 None 有什么区别？"
        if submission["total"] != sum(reports):
            return "天数对了。按日期写下每次累加后的总数，看看哪一步漏算了。"
    elif key == "sql-02":
        expected = _sql_reference(*values)
        if submission.keys() != expected.keys():
            return "先对照主单检查单号。没有子记录的主单也要保留。"
        for code, pair in expected.items():
            if not _pair(submission[code], "units", "boxes"):
                return f"检查单号 {code} 的格式，units 和 boxes 都应为非负整数。"
            if submission[code] != pair:
                return f"检查单号 {code}。先分别在两张子表上数一遍，再看连接是否重复或遗漏了记录。"
    else:
        if submission.keys() != {"accepted", "rejected"}:
            return "只填 accepted 和 rejected 两个行号数组。"
        accepted, rejected = submission["accepted"], submission["rejected"]
        rows = values[0]
        for group in (accepted, rejected):
            if (not isinstance(group, list) or len(group) > len(rows)
                    or any(type(n) is not int for n in group) or group != sorted(group)):
                return "行号应是按原顺序排列的整数数组。"
        if sorted(accepted + rejected) != list(range(1, len(rows) + 1)):
            return "所有行号都要出现，且每个只能出现一次。"
        expected = _accepted(rows)
        if expected != accepted:
            first = min(set(expected) ^ set(accepted))
            return f"请复查第 {first} 行。先判断字段是否合法，再检查清理后的单号是否已被接收。"
    return None


def _check(key, submission, transfer):
    issue = _issue(key, submission, transfer)
    return {"passed": issue is None,
            "feedback": issue or "样例结果一致。请说说你的判断依据，代码与独立应用能力还需另行核对。"}


def check(lesson_id, submission):
    return _check(lesson_id, submission, False)


def check_transfer(lesson_id, submission):
    return _check(lesson_id, submission, True)
