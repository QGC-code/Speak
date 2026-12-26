"""Opt-in conversational practice. Host supplies semantic judgments and saves with CAS."""
import json
import re
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

from .lesson import evidence

SCENES = json.loads((Path(__file__).resolve().parents[1] / "assets/scenes.json").read_text("utf-8"))
CAP = {"quick": 1, "break": 2, "story": 4, "weekly": 4}
SKILLS = {"explain", "clarify", "negotiate", "persuade", "disagree", "narrate", "rephrase", "humor"}
RESULTS = ("success", "partial", "blocked")
LOCKED = {"OUTPUT", "RETEST", "DIALOGUE_WAITING", "EXTRA_WAIT", "EXTRA_FEEDBACK", "DIALOGUE_EVALUATE",
          "RETEST_PENDING", "待反馈", "迁移待答", "脱稿作答", "FOLLOWUP_UPGRADE"}
ALIASES = {
    "quick": ("30秒", "三十秒", "随口一句", "来一句", "30秒英语", "英语30秒"),
    "break": ("3分钟", "三分钟", "摸鱼一下", "3分钟英语", "三分钟英语", "英语3分钟"),
    "story": ("沉浸挑战", "剧情", "继续剧情", "剧情挑战", "来一局", "继续上次的剧情"),
    "surprise": ("随机惊喜", "随机挑战", "给我一个惊喜"),
    "weekly": ("每周挑战", "本周挑战"),
    "report": ("本周回放", "每周回放", "周报", "成长回放", "能力地图"),
}
NAMES = dict(zip(("乐队","租房","客户","旅行","选择","推理","平行人生"),
                 ("band","rent","factory","travel","choice","mystery","abroad")))
CUSTOM = re.compile(r"^(?:今天)?(?:只想|想|就)?(开口(?:30秒|三十秒|3分钟|三分钟|随口一句|摸鱼一下))\s*[,，:： ]?\s*(?:主题是|练习?|聊聊|关于)\s*(.+?)\s*$")


def intent(text):
    if not isinstance(text, str):
        return None
    match = CUSTOM.fullmatch(text.strip())
    if match:
        text = match[1]
    t = re.sub(r"[\s，,·。.！!]", "", text).removesuffix("吧")
    explicit = t.startswith("开口")
    if explicit:
        t = t[2:]
    if explicit and t in NAMES:
        return "story"
    t = t.removeprefix("今天练")
    for key, names in ALIASES.items():
        if t in names and (explicit or "英语" in t or t in ("随口一句","摸鱼一下","继续剧情")):
            return key
    return None


def route(text, stage=None, *, exam=False, park=False, side=None):
    """Pass the verified active lane. Use only for English practice commands."""
    mode = intent(text)
    if exam:
        return "exam"
    if mode == "report":
        return mode
    if side in ("waiting", "pending_feedback"):
        return "resume_side"
    if mode and stage in LOCKED and park is not True:
        return "resume"
    return mode or ("welcome" if stage in (None, "COMPLETE", "结课") else "resume")


def state(doc):
    s = doc.get("immersion_v2", {}).get("experience7")
    if s is None:
        return {"schema": 1, "revision": 0, "runs": [], "stories": {}, "events": {}}
    if s.get("schema") != 1:
        raise ValueError("unsupported experience version")
    return s


def choose(s, day, mode):
    """Stable per week for the shared weekly task. Otherwise prefer unseen scenes."""
    names = list(SCENES)
    if mode == "weekly":
        return names[((date.fromisoformat(day).toordinal()-1) // 7) % len(names)]
    seen = [r["series"] for r in s["runs"]]
    options = [n for n in names if n not in seen[-3:]]
    return min(options, key=lambda n: (seen.count(n), (names.index(n) - date.fromisoformat(day).toordinal()) % len(names)))


def launch(doc, text, day, *, park=False, custom=None, episode=None):
    """Prepare, without committing, the next English action. Host resolves the source first."""
    if text.strip() in ("周报","本周回放","能力地图"):
        text = "开口"+text.strip()
    mode = intent(text)
    if not mode and text.strip().rstrip("。！!") not in ("开始今天的英语学习","开口","开始学英语","继续开口","继续","练口语"):
        return {"action":"unrelated"}
    cursor = doc.get("immersion_v2",{}).get("cursor",{})
    s = state(doc)
    side = s["runs"][-1]["status"] if s["runs"] else None
    action = route(text,cursor.get("stage"),exam=bool(cursor.get("exam_active")),park=park,side=side)
    if action=="report":
        return dict(action=action,report=report(doc,day))
    if action!=mode:
        return dict(action=action)
    series = next((v for k,v in NAMES.items() if k in text),None)
    match = CUSTOM.fullmatch(text.strip())
    if match:
        series = NAMES.get(match[2].strip("。！!"))
        if not series and not custom:
            return dict(action="custom",topic=match[2],mode=mode)
    if mode=="story" and "继续" in text:
        series = next((r["series"] for r in reversed(s["runs"]) if r["mode"]=="story" and r["status"]=="done"),None)
        if not series:
            return {"action":"choose_story"}
    if mode=="story" and not series:
        series = choose(s,day,mode)
    if mode=="story" and s["stories"].get(series,{}).get("episode",-1)+1 >= len(SCENES[series]["episodes"]):
        if not episode:
            return dict(action="new_episode",series=series,previous=deepcopy(s["stories"][series]))
    event = dict(op="start",day=day,id="s"+day.replace("-","")+"-"+str(s["revision"]),
                 revision=s["revision"],mode=mode,series=series,park=park)
    if custom is not None:
        event["custom"] = custom
    if episode is not None:
        event["episode"] = episode
    return dict(action="start",event=event)


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("text required")
    return value


def _turn(key, prompt):
    if len(re.findall(r"[?？]", _text(prompt))) != 1:
        raise ValueError("one question")
    return {"id": key, "prompt": prompt}


def _start(s, cursor, e):
    if cursor.get("exam_active") or (cursor.get("stage") in LOCKED or cursor.get("pending_question")
                                    or cursor.get("feedback_pending")) and e.get("park") is not True:
        raise ValueError("return to the current lesson")
    mode = e["mode"]
    if mode == "surprise":
        mode = "break"
    if mode not in CAP:
        raise ValueError("mode")
    if "custom" in e:
        scene = e["custom"]
        if mode not in ("quick","break") or set(scene)!={"title","role","goal","prompt"}:
            raise ValueError("custom scene fields")
        for val in scene.values():
            if len(_text(val))>400:
                raise ValueError("keep the scenario short")
        s["runs"].append(dict(id=e["id"],mode=mode,series="custom",episode=0,day=e["day"],goal=scene["goal"],
                              custom=dict(title=scene["title"],role=scene["role"],skill="clarify"),
                              status="waiting",turns=[_turn(e["id"],scene["prompt"])]))
        return
    sid = e.get("series") or choose(s, e["day"], mode)
    if sid not in SCENES:
        raise ValueError("series")
    scene = SCENES[sid]
    previous = s["stories"].get(sid) if mode == "story" else None
    n = previous["episode"] + 1 if previous else 0
    if n>=len(scene["episodes"]):
        new = e.get("episode",{})
        if set(new)!={"goal","prompt"}:
            raise ValueError("prepare a new episode")
        goal, prompt = _text(new["goal"]), _text(new["prompt"])
        if any(a["turns"][0]["prompt"].endswith(prompt) for a in s["runs"] if a["series"]==sid):
            raise ValueError("choose a fresh situation")
    else:
        goal, prompt = scene["episodes"][n]
    if previous:
        carry = scene["after"][RESULTS.index(previous["result"])]
        prompt = " ".join(filter(None, (carry, previous["memory"], prompt)))
    s["runs"].append(dict(id=e["id"], mode=mode, series=sid, episode=n, day=e["day"], goal=goal,
                          status="waiting", turns=[_turn(e["id"], prompt)]))


def view(doc):
    """Public prompt projection. Never include the evaluator, record history or hidden answers."""
    s = state(doc)
    if not s["runs"]:
        return {"status": "empty"}
    r = s["runs"][-1]
    t = r["turns"][-1]
    if r["status"] == "waiting":
        scene = r.get("custom") or SCENES[r["series"]]
        return dict(id=t["id"], scene=scene["title"], role=scene["role"], goal=r["goal"], prompt=t["prompt"])
    if r["status"] == "done":
        return dict(status="done", result=t["result"], reply=t["reply"], feedback=t.get("feedback",""),
                    hook=t.get("hook",""))
    return {"status": r["status"]}


def _judge(v, s, r, t, e):
    result = e["result"]
    if result not in (*RESULTS, "open"):
        raise ValueError("result")
    t.update(result=result, reply=_text(e["reply"]), feedback=e.get("feedback",""))
    if result == "open":
        if len(r["turns"]) >= CAP[r["mode"]]:
            raise ValueError("finish within the budget")
        r["turns"].append(_turn(e["id"], t["reply"].strip()+" "+_text(e["prompt"])))
        r["status"] = "waiting"
    else:
        if e.get("prompt"):
            raise ValueError("do not start a new question")
        r["status"] = "done"
        if r["mode"] == "story":
            memory = e.get("memory","")
            if not isinstance(memory,str) or len(memory)>160 or re.search(r"[\r\n?？]",memory):
                raise ValueError("short factual scene consequence only")
            s["stories"][r["series"]] = dict(episode=r["episode"], result=result, memory=memory, source=t["id"])
            t["hook"] = e.get("hook","")
    scene = r.get("custom") or SCENES[r["series"]]
    t["skill"] = e.get("skill",scene["skill"])
    if t["skill"] not in SKILLS:
        raise ValueError("skill")
    outcome = e.get("outcome","unobserved")
    if outcome not in ("correct","synonym","unobserved","uncertain","failure"):
        raise ValueError("observation")
    if outcome == "unobserved" and not e.get("focus"):
        return
    key, ctx = _text(e["focus"]), _text(e["context"])
    helped = any(a.get("hints") or (a.get("focus")==key and a.get("help") in ("guided","keyword","full"))
                 for a in r["turns"])
    help_type = "guided" if helped else e.get("help","unknown")
    if help_type not in ("full","keyword","guided","none_reported","unknown","verified_none"):
        raise ValueError("help type")
    if help_type == "verified_none" and e.get("verification") != "controlled":
        raise ValueError("independence requires verified conditions")
    if help_type == "verified_none":
        t["verification"] = "controlled"
    t.update(focus=key,context=ctx,help=help_type,outcome=outcome)
    if outcome not in ("correct","failure"):
        return
    items = v.setdefault("items",{})
    old = items.get(key,{})
    if old.get("last_review") and old["last_review"] > t["day"]:
        raise ValueError("newer observation exists")
    item = evidence(old,outcome,help_type,t["day"],ctx)
    # A recent hint or rehearsal invalidates a fresh seven-day claim, not an older achievement.
    blocked = max(filter(None,(old.get("k7_last_practice"),old.get("last_review"))),default=None)
    t["recent_practice"] = bool(blocked and (date.fromisoformat(t["day"])-date.fromisoformat(blocked)).days<7)
    if t["recent_practice"] and item.get("level")=="S6" and old.get("level")!="S6":
        item["level"] = "S5"
    item["k7_last_practice"] = t["day"]
    item.setdefault("canonical",key)
    item.setdefault("type",e.get("kind","chunk"))
    eid = "k7-"+t["id"]
    log = v.setdefault("events",[])
    if any(entry.get("event_id")==eid for entry in log) or eid in item.get("evidence_ids",[]):
        raise ValueError("duplicate evidence")
    log.append(dict(event_id=eid,lesson_id="k7-"+r["id"],time=t["day"],topic=scene["title"],
                    item_id=key,event_type="failure" if outcome=="failure" else "recall",
                    prompt=t["prompt"],learner_excerpt=t["raw"],hint=help_type,correctness=outcome,
                    context=ctx,evidence_note=t["feedback"]))
    item.setdefault("evidence_ids",[]).append(eid)
    items[key] = item


def apply(doc, event):
    """Return a new snapshot. Do not publish it until a conditional write succeeds."""
    data = deepcopy(doc)
    v = data.setdefault("immersion_v2",{})
    s = state(data)
    e = deepcopy(event)
    key = _text(e["id"])
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",key):
        raise ValueError("stable id")
    if key in s["events"]:
        if s["events"][key] != e:
            raise ValueError("conflicting replay")
        return data
    if e["revision"] != s["revision"] or type(e["revision"]) is not int:
        raise ValueError("stale snapshot")
    if date.fromisoformat(e["day"]).isoformat()!=e["day"] or e["day"] < s.get("last_day",""):
        raise ValueError("date order")
    r = s["runs"][-1] if s["runs"] else None
    op = e["op"]
    if v.get("cursor",{}).get("exam_active"):
        raise ValueError("exam active")
    if not r or r["status"] in ("done","cancelled"):
        if op != "start":
            raise ValueError("no open scene")
        _start(s,v.get("cursor",{}),e)
    else:
        t = r["turns"][-1]
        if op == "answer" and r["status"] == "waiting":
            raw = _text(e["raw"])
            if e["question"] != t["id"] or raw.strip() in ("暂停","继续","结束","再说一次","给个提示","今天到这里"):
                raise ValueError("expected learner answer")
            t.update(raw=raw,day=e["day"])
            r["status"] = "pending_feedback"
        elif op == "hint" and r["status"] == "waiting":
            t.setdefault("hints",[]).append(_text(e["text"]))
        elif op == "cancel" and r["status"] == "waiting":
            r["status"] = "cancelled"
        elif op == "judge" and r["status"] == "pending_feedback":
            _judge(v,s,r,t,e)
        else:
            raise ValueError("finish pending action first")
    s["events"][key] = e
    s.update(revision=s["revision"]+1,last_day=e["day"])
    v["experience7"] = s
    return data


def studio(doc, expected_revision, *, turn=-1):
    """Project a single attempt into the existing archive schema. The host owns the pointer."""
    if type(expected_revision) is not int or expected_revision<0:
        raise ValueError("read the current remote revision")
    r = state(doc)["runs"][-1]
    t = r["turns"][turn]
    stage = ("结课" if r["status"] == "cancelled" or "result" in t else
             "待反馈" if "raw" in t else "脱稿作答")
    notes = {k:v for k,v in t.items() if k not in ("raw","prompt","feedback")}
    notes.update(mode=r["mode"],series=r["series"],episode=r["episode"],root=r["id"])
    if r["status"] == "cancelled" and t is r["turns"][-1]:
        notes["cancelled"] = True
    if r["mode"]=="story" and r["status"]=="done" and t is r["turns"][-1]:
        notes["memory"] = state(doc)["stories"][r["series"]]["memory"]
    fields = dict(kind="attempt",parentId="k7-"+r["id"], topic=(r.get("custom") or SCENES[r["series"]])["title"],
                  stage=stage,date=t.get("day",r["day"]),prompt=t["prompt"],
                  notes="K7 "+json.dumps(notes,ensure_ascii=False,separators=(",",":")))
    if "raw" in t:
        fields["answer"] = t["raw"]
    if t.get("feedback"):
        fields["corrections"] = t["feedback"]
    return dict(id="k7-a-"+t["id"],expectedRevision=expected_revision,fields=fields)


def root(doc, expected_revision):
    """Keep the whole cursor in the root, answers only in their individual records."""
    r = state(doc)["runs"][-1]
    row = studio(doc,expected_revision)
    summary = {k:v for k,v in r.items() if k!="turns"}
    summary["ids"] = [t["id"] for t in r["turns"]]
    f = row["fields"]
    return dict(id=f["parentId"],expectedRevision=expected_revision,
                fields=dict(kind="lesson",date=r["day"],stage=f["stage"],topic=f["topic"],
                            notes="K7 "+json.dumps(summary,ensure_ascii=False,separators=(",",":")),
                            prompt=f["prompt"],context=r["goal"]))


def restore(fields, rows):
    """Reconstruct one episode from read_learning_archive. Reject missing or mixed answers."""
    def decode(f):
        if not f.get("notes","").startswith("K7 "):
            raise ValueError("not a K7 record")
        return json.loads(f["notes"][3:])
    run = decode(fields)
    ids = run.pop("ids")
    valid = run["series"] in SCENES or (run["series"]=="custom" and run.get("custom") and run["mode"] in ("quick","break"))
    if not ids or len(set(ids)) != len(ids) or len(ids)>CAP[run["mode"]] or not valid:
        raise ValueError("bad episode")
    turns = {}
    for row in rows:
        f = row.get("fields",row)
        a = decode(f)
        if (f.get("kind")!="attempt" or f.get("parentId")!="k7-"+run["id"]
                or row["id"]!="k7-a-"+a["id"] or a["id"] in turns
                or a.pop("root") != run["id"] or any(a.pop(k)!=run[k] for k in ("series","episode","mode"))):
            raise ValueError("mixed attempts")
        a.pop("memory",None)
        a.pop("cancelled",None)
        a["prompt"] = _text(f.get("prompt"))
        if "answer" in f:
            a["raw"] = _text(f["answer"])
        if "result" in a:
            if "raw" not in a:
                raise ValueError("missing original")
            a["feedback"] = f.get("corrections","")
        turns[a["id"]] = a
    if set(ids)!=set(turns) or fields["prompt"]!=turns[ids[-1]]["prompt"]:
        raise ValueError("incomplete archive")
    last = turns[ids[-1]]
    expected = ("done" if "result" in last else "pending_feedback" if "raw" in last else "waiting")
    if (run["status"]!=expected and not (run["status"]=="cancelled" and expected=="waiting")
            or any(turns[k].get("result")!="open" for k in ids[:-1])):
        raise ValueError("inconsistent cursor")
    run["turns"] = [turns[k] for k in ids]
    return run


def report(doc, as_of, *, since=None):
    """Activity-day return opportunities in this lane, never a user cohort. No implicit pass."""
    end = date.fromisoformat(as_of)
    start = date.fromisoformat(since) if since else end-timedelta(days=6)
    if start>end:
        raise ValueError("reversed range")
    days, prior, skills, highlights = set(), {}, {}, []
    answers = successes = finished = independent = trials = 0
    for r in state(doc)["runs"]:
        for t in r["turns"]:
            if "raw" not in t:
                continue
            day = date.fromisoformat(t["day"])
            if day>end:
                continue
            inside = day>=start
            if inside:
                days.add(day)
                answers += 1
            if "result" not in t:
                continue
            if inside and t["result"] in RESULTS:
                ok = int(t["result"]=="success")
                finished += 1
                successes += ok
                score = skills.setdefault(t["skill"],[0,0])
                score[0] += ok
                score[1] += 1
            if t.get("help")!="verified_none" or t.get("outcome") not in ("correct","failure"):
                continue
            previous = prior.setdefault(t["focus"],[])
            eligible = [a for a in previous if a["context"]!=t["context"]
                        and (day-date.fromisoformat(a["day"])).days>=7]
            if inside and eligible and not t.get("recent_practice"):
                trials += 1
                if t["outcome"]=="correct":
                    independent += 1
                    highlights.append(dict(focus=t["focus"],before=eligible[-1]["id"],after=t["id"]))
            previous.append(t)
    def returning(n):
        offset=timedelta(days=n)
        pool = [d for d in days if d+offset<=end]
        return [sum(d+offset in days for d in pool),len(pool)]
    return dict(scope="K7",answers=answers,active_days=len(days),completed=finished,communicated=successes,
                d1=returning(1),d7=returning(7),transfer=[independent,trials],
                skills=skills,highlights=highlights[-3:])
