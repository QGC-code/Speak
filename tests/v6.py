"""Synthetic fixtures only. Run python3 -B tests/v6.py from repo root."""
import sys
sys.path.insert(0, "kaikou/scripts")
import lesson as l

def step(s, op, **data):
    return l.transition(s, dict(op=op, revision=s["revision"], id=str(s["revision"]), **data))

def rejects(s, op, **data):
    try:
        step(s, op, **data)
    except ValueError:
        return
    raise AssertionError(op)

for phase, op in [("INPUT", "probe"), ("DIAGNOSE", "repair")]:
    q = step(dict(stage=phase, revision=0), op, prompt="What changed?")
    assert step(step(q, "pause"), "continue") == q
    assert step(q, "skip")["stage"] == phase
    r = step(q, "answer", question=q["pending"], raw="Nothing.")
    assert step(r, "continue") == r
    s = step(r, "resolve", outcome="synonym")
    assert s["stage"] == phase and not s.get("rounds")
    assert (s["attempts"]["0"]["help"] == "guided") == (op=="repair")
    rejects(s, op, prompt="Again?")
for h in ("full","keyword","guided","none_reported","unknown","verified_none"):
    e = l.evidence({}, "correct", h, "2026-01-01","a")
    assert e["due"]=="2026-01-02"
    assert e.get("level")=={"none_reported":None,"unknown":None,"verified_none":"S4"}.get(h,"S3")
e = l.evidence(e,"correct","verified_none","2026-01-08","b")
e = l.evidence(e,"failure",day="2026-01-10")
assert e["lapsed"] and e["level"]=="S6" and e["due"]=="2026-01-11"
assert l.evidence(e,"synonym")["due"]==e["due"]
assert l.evidence(e,"correct","verified_none","2026-01-10","c")["lapsed"]
assert not l.evidence(e,"correct","verified_none","2026-01-11","c")["lapsed"]
assert l.measure("Dr. Jones paid $3.50. He lives in the U.S. now.")[1]==2
assert l.decide(3,"standard",dict(unclear=True,valuable=False))=="covered"
r=dict(stage="RETEST_PENDING",revision=0,targets={"x":"grammar"},pending="q",attempts={"q":{"raw":"A response."}})
rejects(r,"finish")
rejects(r,"finish",unverified=["y"])
s = step(r,"finish",outcomes={"x":"synonym"})
assert s["stage"] == "FOLLOWUP_UPGRADE"
rejects(s,"continue")
s = step(s,"publish",passage="A revised response.")
assert s["attempts"]["q"]["raw"] == "A response."
for stage in ["FOLLOWUP_EXPLAIN","FOLLOWUP_REVIEW","FOLLOWUP_READY"]:
    assert step(s,"pause")["stage"] == stage
    s=step(s,"continue")
assert s["stage"] == "COMPLETE"
assert step(dict(stage="REPAIR_READY",revision=0),"continue")["stage"] == "COMPLETE"
print("6.0 supplemental practice, evidence, segmentation and completion passed")
