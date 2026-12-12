"""Run from the repository root with python3 -B tests/accept.py."""

import sys, json, re
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, "kaikou/scripts")
import lesson as l
from journal_merge import merge

spec = json.loads(Path("tests/04_ACCEPTANCE_TESTS.json").read_text())
results = {}


def check(id, condition, actual):
    if not condition:
        raise AssertionError((id, actual))
    results[id] = actual


def rejects(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def step(s, op, **kw):
    return l.transition(
        s, dict(id=str(s["revision"]), revision=s["revision"], op=op, **kw)
    )


start = dict(stage="READY", revision=0)


def chat(n, **facts):
    s = start
    for i in range(n):
        s = step(s, "ask", prompt=f"What changed on day {i+1}?")
        s = step(s, "answer", raw="I worked.", question=s["pending"])
        s = step(s, "evaluate", facts=facts if i == n - 1 else dict(valuable=True))
    return s


for id, n, reason, facts in [
    ("D01", 3, "covered", dict(covered=True)),
    ("D02", 2, "covered", dict(covered=True)),
    ("D03", 4, "limit", dict(valuable=True)),
    ("D04", 1, "stop", dict(stop=True)),
    ("D07", 2, "repair", dict(repair=True)),
]:
    s = chat(n, **facts)
    check(
        id,
        s["stage"] == "DIAGNOSE"
        and s["stop_reason"] == reason
        and len(s["attempts"]) == n
        and all(a["raw"] == "I worked." for a in s["attempts"].values()),
        [n, reason, s["stage"]],
    )
for flag, action in [("unclear", "clarify"), ("help", "support")]:
    s = step(chat(1, **{flag: True}), "ask", prompt="Which part do you mean?")
    check("D08", s["attempts"][s["pending"]]["help"] == action, "clarify / support")
q = step(start, "ask", prompt="What changed?")
a = step(q, "answer", question="0", raw="I I 不清楚")
for id, s in [("S01", q), ("S02", a)]:
    restored = step(json.loads(json.dumps(s)), "continue")
    check(id, restored == s, [s["stage"], s["attempts"]])
check(
    "S03",
    l.transition(a, a["events"]["1"]) == a
    and rejects(lambda: l.transition(a, dict(a["events"]["1"], raw="changed"))),
    len(a["attempts"]),
)
check(
    "S04",
    rejects(lambda: l.transition(a, dict(op="evaluate", id="new", revision=0)))
    and a["revision"] == 2,
    "stale revision rejected",
)
check(
    "S07",
    step(q, "pause") == q and step(q, "switch")["unverified"],
    "pause / unverified",
)
check(
    "R01",
    step(q, "mock") == q
    and len(list(Path("kaikou/references/ielts-examiner").glob("question-bank*"))) == 3,
    "frozen cursor, 3 banks",
)
case = Path("tests/03_CASE_STUDY.md").read_text()
parts = case.split("## Round ")[1:]
legacy = dict(
    stage="REPAIR_EXPLAIN",
    id="demo",
    attempts={
        i: p.split("**真实原答**")[1].split("**纠错")[0] for i, p in enumerate(parts)
    },
    drafts={
        i: p.split("**旧版独立升级稿")[1].split("**")[1].split("##")[0]
        for i, p in enumerate(parts)
    },
    q=4,
    extra=[1],
    due="2026-01-01",
    levels=["S" + str(i) for i in range(7)],
)
before = deepcopy(legacy)
passage = " ".join(
    case.split("Between Money and Happiness")[1].split("必学5句")[0].split()
)
new = l.migrate(legacy, passage)
m = new["lesson51"]
check(
    "B01",
    len(m["sources"]) == len(m["optional"]) == 5 and m["required"] == "demo-selected51",
    [5, 5, 1],
)
check(
    "S05",
    m["stage"] == "REPAIR_EXPLAIN"
    and not m["review_shown"]
    and m["repair_sentence_index"] == 0,
    m["stage"],
)
check("S06", l.migrate(new, "other") == new, "idempotent")
check(
    "R02",
    all(new[k] == v for k, v in before.items()) and legacy == before,
    "deep equality",
)
s = step(m, "continue")
r = step(s, "continue")
t = step(r, "ask", prompt="How would you decide?")
check(
    "L04",
    s["stage"] == "REPAIR_REVIEW"
    and r["stage"] == "REPAIR_READY"
    and t["stage"] == "RETEST"
    and rejects(lambda: step(s, "ask", prompt="Early?")),
    "review → ready → retest",
)
end = step(
    step(t, "answer", question=t["pending"], raw="Same error"),
    "finish",
    unverified=["x"],
)
check(
    "B05",
    end["deferred"] == ["x"]
    and end["stage"] == "FOLLOWUP_UPGRADE"
    and rejects(lambda: step(end, "ask", prompt="Again?")),
    end["deferred"],
)
rows = [
    dict(
        id=str(i),
        refs=[i],
        kind="chunk",
        type="gap",
        impact=1 - i * 0.02,
        recurrence=None,
        reason="communication",
        covered=True,
    )
    for i in range(9)
]
rows.append(dict(rows[0], refs=[99]))
chosen, pool = l.rank(rows, "standard", {"fixed": "chunk"})
check(
    "B02",
    list(chosen) == ["fixed", "0", "1", "2", "3"] and pool["4"]["priority"] == "P1",
    chosen,
)
check("B03", pool["0"]["refs"] == [0, 99], pool["0"]["refs"])
queue = l.schedule({"4": dict(refs=[100], due="2026-10-01")}, pool)
check(
    "E05",
    l.schedule(queue, pool) == queue
    and queue["4"] == dict(refs=[100, 4], due="2026-10-01"),
    queue["4"],
)
check(
    "B04",
    all(
        rejects(lambda: l.validate("standard", x, {}))
        for x in ["word " * 151 + ".", "OK. " * 7]
    )
    and l.validate("standard", passage, {})[1] == 5,
    l.measure(passage),
)
modes = {}
for mode, b in l.LIMITS.items():
    goals = {
        str(i): "chunk" if i < b.chunks else "grammar"
        for i in range(b.chunks + b.grammar)
    }
    cards = list(goals) + ["old"] * (b.cards - len(goals))
    modes[mode] = l.validate(mode, "Work matters.", goals, cards, ["old"], b.rounds)
    for kw in [
        dict(cards=["new"]),
        dict(cards=["0"] * (b.cards + 1)),
        dict(rounds=b.rounds + 1),
        dict(required=2),
    ]:
        assert rejects(lambda: l.validate(mode, "Work matters.", goals, **kw))
    for kind in ["chunk", "grammar"]:
        assert rejects(lambda: l.validate(mode, "Work matters.", dict(goals, new=kind)))
check("B06", len(modes) == 3, modes)
old = dict(level="S2", due="2026-01-01")
e = l.evidence(old, "synonym")
check("E01", e["communication"] and not e["observed"] and e["level"] == "S2", e)
e = l.evidence(old, "correct", day="2026-12-01")
check("E02", e["hint"] == "unknown" and e["level"] == "S2", e)
check(
    "E03",
    all(
        l.evidence(old, k, day="2026-12-01")["level"] == "S2"
        for k in ("self", "click", "read", "continue")
    ),
    "S2 unchanged",
)
check(
    "E04",
    l.evidence(old, "uncertain") == old and a["attempts"]["0"]["raw"] == "I I 不清楚",
    "verbatim, no inferred error",
)
ev = l.evidence(old, "correct", "verified_none", "2026-12-01", "home")
assert ev["level"] == "S4" and ev["due"] == "2026-12-04"
assert l.evidence(ev, "correct", "verified_none", "2026-12-08", "work")["level"] == "S6"
evs = [dict(event_id="a", body_markdown="raw")]
assert merge(merge("", evs), evs) == merge("", evs)
check(
    "P03",
    not any(
        re.search(rb"libfile_|sk-[A-Za-z0-9]{20}|ghp_[a-zA-Z0-9]+", p.read_bytes())
        for p in Path("kaikou").rglob("*")
        if p.is_file()
    ),
    "skill credential pattern scan",
)
for t in spec["tests"]:
    id = t["id"]
    if id in results:
        print(id, t["given"], "→", t["expected"], "PASS", results[id])
    else:
        print(
            id,
            "separate review",
            "model.md" if t["category"] == "model_behavior" else "CHANGELOG.md",
        )
print(len(results), "automated checks passed")
legacy_q = step(
    dict(stage="OUTPUT", revision=0, pending_question="What changed?"), "continue"
)
assert (
    step(legacy_q, "answer", question=legacy_q["pending"], raw="First")["rounds"] == 1
)
assert rejects(
    lambda: step(dict(a, stage="OUTPUT"), "answer", question="0", raw="overwrite")
)
waiting = dict(legacy, feedback_pending=True)
assert l.migrate(waiting, passage) == waiting
assert rejects(lambda: l.validate("light", "...", {}))
assert l.evidence(
    l.evidence({}, "synonym"), "correct", "verified_none", "2026-12-11", "work"
)["observed"]
full = dict(
    stage="SYNTHESIZE",
    mode="light",
    rounds=1,
    revision=0,
    targets=dict(a="chunk", b="chunk", c="chunk"),
)
assert rejects(lambda: step(full, "publish", passage="One.", targets=dict(d="chunk")))
s = chat(1, help=True)
s = step(s, "ask", prompt="What happened?")
s = step(s, "answer", question=s["pending"], raw="It broke.")
s = step(s, "evaluate", facts={"covered": True})
for _ in range(2):
    s = step(s, "continue")
s = step(s, "publish", passage=passage, targets={})
for _ in range(2):
    s = step(s, "continue")
assert rejects(lambda: step(s, "ask", prompt="What happened?"))
ret = step(s, "ask", prompt="What would you do at school?")
assert ret["attempts"][ret["pending"]]["help"] is None
assert step(q, "stop")["stage"] == "COMPLETE"
assert l.decide(2, "standard", {"low_twice": True}) == "low_twice"
print("Independent counterexamples passed")
