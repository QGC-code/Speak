"""Learning Studio. Pure helpers; the chat host owns private storage and open-ended feedback."""

import re
from copy import deepcopy

from . import programming, quality


_COURSES = {"programming": programming, "quality": quality}
_START = {
    "english": ("英语", "英语口语", "口语", "开口", "英文"),
    "programming": ("编程", "python", "sql", "写代码", "程序设计", "导入校验"),
    "quality": ("质量工程", "质量工程案例", "质量分析"),
}
_EXPLAIN = {
    "py-01": "用一句话或几行 Python 说说你的计数规则。如果一天也没上报，你会如何解释结果？",
    "sql-02": "你的查询怎样防止同一条明细在连接后被重复计算？可以写 SQL 或讲思路。",
    "auto-03": "如果第一条记录无效，下一条同单号记录怎么处理？请解释判断顺序。",
    "qa-01": "你按什么口径比较两条线？这个比较目前能说明什么？",
    "qa-02": "你选的组别固定了什么条件，又改变了什么条件？",
    "qa-03": "现在是否足以推广？说说你判断的依据和还缺什么。",
}


def _normal(text):
    return re.sub(r"\s+", "", text.casefold()).rstrip("。.!！").removesuffix("吧")


def route(text, active=None):
    """Conservative command matcher. None leaves normal questions or learner answers alone."""
    if not isinstance(text, str):
        return None
    from .experience import intent
    if intent(text):
        return "english"
    text = _normal(text)
    if text in {"继续", "继续学", "继续学习"}:
        return active if active in (*_COURSES, "english") else "menu"
    if text in {"learningstudio", "开始学习", "学习工作台", "换科"}:
        return "menu"
    for subject, names in _START.items():
        if any(text == prefix + noun for noun in names for prefix in
               ("", "开始", "开始学", "开始学习", "继续", "继续学", "继续学习", "学", "学习",
                "练", "练习", "继续练", "开始练", "切换到", "换到")):
            return subject
    return None


def requested_lesson(text):
    """An explicit lesson is a side exercise. Retain the earlier course checkpoint."""
    if route(text) == "programming":
        for name, key in (("python", "py-01"), ("sql", "sql-02"), ("导入校验", "auto-03")):
            if _normal(text).endswith(name):
                return key
    return None


def offer_card(stage, reason=None, *, text_only=False, remaining=1):
    """Call only after deciding whether revealing the material is appropriate."""
    return (not text_only and type(remaining) is int and remaining > 0
            and stage in ("review", "correction", "reading")
            and reason in ("recall", "contrast", "repeated_error", "requested"))


def start(subject, lesson=None):
    if subject not in _COURSES:
        raise ValueError("English stays in the original Speaking Studio store.")
    ids = _COURSES[subject].lesson_ids()
    if lesson is not None and lesson not in ids:
        raise ValueError("Unrecognized lesson for this subject.")
    return {"schema": 1, "subject": subject, "lesson": lesson or ids[0],
            "phase": "practice", "revision": 0, "history": []}


def _course(state):
    course = _COURSES.get(state.get("subject"))
    if (course is None or state.get("schema") != 1
            or state.get("lesson") not in course.lesson_ids()
            or type(state.get("revision")) is not int or state["revision"] < 0
            or not isinstance(state.get("history"), list)):
        raise ValueError("Verify the original record and schema before continuing.")
    return course


def question(state):
    course = _course(state)
    key, phase = state["lesson"], state["phase"]
    if phase == "practice":
        return course.prompt(key)
    if phase == "transfer":
        return course.transfer_prompt(key)
    if phase in ("explain", "transfer_explain"):
        return _EXPLAIN[key]
    if course is quality and phase in ("evidence", "transfer_evidence"):
        return course.evidence(key, transfer=phase == "transfer_evidence")
    if phase == "complete":
        return "本课练习已完成。可以回顾，也可以说“继续”。"
    if phase == "finished":
        return "这一组练习已结束。可以复习错题，或指定一个新情境。"
    raise ValueError("Unsupported phase.")


def respond(state, event):
    """Propose a new snapshot. Never interpret a flip, a pause or a switch as an answer.

    'fields' are directly extracted facts. Only a separate coach review of actual
    reasoning may supply 'accepted'. Neither means independent mastery.
    """
    course = _course(state)
    key, phase = state["lesson"], state["phase"]
    eid, raw = event.get("event_id"), event.get("raw")
    if not all(isinstance(x, str) and x.strip() for x in (eid, raw)):
        raise ValueError("Supply the actual response and stable event ID.")
    if route(raw) is not None or _normal(raw) in (
        "暂停", "停止", "休息", "先停一下", "今天到这里", "翻卡", "翻面", "换科目", "换课",
        "开口翻卡", "下一张", "上一张", "查看答案", "再讲一遍", "提示", "显示提示", "跳过",
        "重来", "下一题", "复习", "复习卡", "继续练习", "先不学了"
    ):
        return deepcopy(state)
    if (event.get("subject") != state["subject"] or event.get("lesson") != key
            or type(event.get("revision")) is not int):
        raise ValueError("Wrong course or revision.")
    for row in state["history"]:
        if row["event_id"] == eid:
            if all(row.get(k) == event.get(k) for k in
                   ("subject", "lesson", "revision", "raw", "fields", "accepted", "help", "feedback")):
                return deepcopy(state)
            raise ValueError("Conflicting event. Re-read the saved attempt.")
    if event["revision"] != state["revision"] or phase in ("complete", "finished"):
        raise ValueError("Stale or closed exercise.")
    asked = question(state)
    following = phase
    transfer = phase.startswith("transfer")
    if phase in ("practice", "transfer"):
        if "accepted" in event:
            raise ValueError("Do not bypass sample checks.")
        check = course.check_transfer if transfer else course.check
        result = check(key, event.get("fields"))
        if result["passed"]:
            following = "transfer_explain" if transfer else "explain"
    else:
        if type(event.get("accepted")) is not bool or event.get("fields") is not None:
            raise ValueError("Review the actual reasoning before advancing.")
        result = {"passed": event["accepted"], "feedback": event.get("feedback", "")}
        if result["passed"]:
            if course is quality and phase.endswith("explain"):
                following = "transfer_evidence" if transfer else "evidence"
            else:
                following = "complete" if transfer else "transfer"
    draft = deepcopy(state)
    item = {k: deepcopy(event[k]) for k in ("subject", "lesson", "revision", "event_id",
            "raw", "fields", "accepted", "help", "feedback") if k in event}
    item.update(phase=phase, question=asked, result=result)
    draft["history"].append(item)
    draft["phase"] = following
    draft["revision"] += 1
    return draft


def advance(state):
    ids = _course(state).lesson_ids()
    if state["phase"] != "complete":
        raise ValueError("Finish the pending exercise first.")
    index = ids.index(state["lesson"]) + 1
    draft = deepcopy(state)
    draft["revision"] += 1
    if index == len(ids):
        draft["phase"] = "finished"
    else:
        draft.update(lesson=ids[index], phase="practice")
    return draft
