"""KAIKOU 6.0.1 pure transitions. Caller supplies linguistic judgments and commits with CAS."""

import re
from copy import deepcopy
from datetime import date, timedelta
from typing import NamedTuple


class Budget(NamedTuple):
    rounds: int
    words: int
    sentences: int
    chunks: int
    grammar: int
    cards: int
    minutes: int


LIMITS = dict(
    light=Budget(2, 90, 4, 3, 1, 6, 20),
    standard=Budget(4, 150, 6, 5, 2, 10, 40),
    deep=Budget(6, 220, 8, 8, 3, 12, 60),
)
WEIGHTS = dict(
    recurrence=0.30, transfer=0.25, impact=0.20, relevance=0.15, readiness=0.10
)
GATES = dict(
    REPAIR_READY="COMPLETE",
    FOLLOWUP_EXPLAIN="FOLLOWUP_REVIEW",
    FOLLOWUP_REVIEW="FOLLOWUP_READY",
    INPUT="EXPLAIN",
    EXPLAIN="REVIEW",
    REVIEW="READY",
    REPAIR_EXPLAIN="REPAIR_REVIEW",
    REPAIR_REVIEW="REPAIR_READY",
    DIAGNOSE="SELECT_TARGETS",
    SELECT_TARGETS="SYNTHESIZE",
)


def measure(text):
    # Count contractions as one. Use plain, fully punctuated sentences for publication.
    if not text.strip() or not re.search(r'[.!?]["”]?$', text.strip()):
        raise ValueError("incomplete passage")
    boundaries = re.sub(r"(?<=\d)\.(?=\d)|\b(?:Dr|Mr|Mrs|Ms|Prof)\.(?=\s+\w)", "", text)
    boundaries = re.sub(r"\b(?:[A-Z]\.){2,}(?=\s+[a-z])", "", boundaries)
    return len(re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text)), len(
        re.findall(r"[.!?]+", boundaries)
    )


def validate(mode, passage, targets, cards=(), old=(), rounds=0, required=1):
    b = LIMITS[mode]
    words, sentences = measure(passage)
    if (
        required != 1
        or not 0 <= rounds <= b.rounds
        or not words
        or words > b.words
        or sentences > b.sentences
        or len(cards) > b.cards
        or set(cards) - set(old) - targets.keys()
        or set(targets.values()) - {"grammar", "chunk"}
        or any(
            list(targets.values()).count(k) > n
            for k, n in [("grammar", b.grammar), ("chunk", b.chunks)]
        )
    ):
        raise ValueError("compress and recheck before presenting")
    return words, sentences, len(targets), list(targets.values()).count("grammar")


def rank(rows, mode, used, weights=WEIGHTS):
    """Semantic aliases must share an id. Keep all raw observations, score strongest evidence."""
    pool = {}
    chosen = dict(used)
    for row in rows:
        item = pool.setdefault(
            row["id"], dict(observations=[], refs=[], score=0, reason="archive")
        )
        item["observations"].append(row)
        item["refs"] = list(dict.fromkeys(item["refs"] + row["refs"]))
        if row["type"] in ("synonym", "uncertain", "self_corrected"):
            continue
        known = {k: w for k, w in weights.items() if row.get(k) is not None}
        if not known or any(not 0 <= row[k] <= 1 for k in known):
            raise ValueError("missing or invalid scores")
        score = sum(row[k] * w for k, w in known.items()) / sum(known.values())
        if score >= item["score"]:
            item.update(
                score=score,
                reason=row["reason"],
                kind=row["kind"],
                covered=row["covered"],
            )
    for key, item in sorted(pool.items(), key=lambda pair: -pair[1]["score"]):
        item["count"] = len(
            {
                ref
                for r in item["observations"]
                if r["type"] not in ("uncertain", "synonym", "self_corrected")
                for ref in r["refs"]
            }
        )
        item["priority"] = "P2"
        if item["score"] < 0.35:
            continue
        item["priority"] = "P1"
        kind = item["kind"]
        cap = LIMITS[mode].grammar if kind == "grammar" else LIMITS[mode].chunks
        if (
            item["covered"]
            and item["score"] >= 0.6
            and (key in chosen or list(chosen.values()).count(kind) < cap)
        ):
            chosen.setdefault(key, kind)
            item["priority"] = "P0"
    return chosen, pool


def schedule(queue, pool):
    result = deepcopy(queue)
    for key, row in pool.items():
        if row["priority"] == "P1":
            item = result.setdefault(key, {})
            item["refs"] = list(dict.fromkeys(item.get("refs", []) + row["refs"]))
    return result


def evidence(old, event, hint="unknown", day=None, context=None):
    item = deepcopy(old)
    if event == "synonym":
        return dict(item, communication=True, observed=False)
    if event in ("uncertain", "unobserved"):
        return item
    if event == "correct":
        item.update(observed=True, communication=True)
    today = date.fromisoformat(day)
    if event == "failure":
        return dict(
            item, lapsed=True, last_failure=day, interval_step=0, due=str(today + timedelta(days=1)), last_review=day
        )
    level = {
        "exposure": 1,
        "click": 1,
        "read": 1,
        "continue": 1,
        "self": 1,
        "comprehension": 2,
        "guided": 3,
    }.get(event, 0)
    if event == "correct" and hint == "verified_none":
        if day > item.get("last_failure", ""):
            item["lapsed"] = False
        history = item.setdefault("independent", [])
        cross = [
            date.fromisoformat(d) for d, c in history if c and context and c != context
        ]
        level = 6 if any((today - d).days >= 7 for d in cross) else 5 if cross else 4
        if [day, context] not in history:
            history.append([day, context])
        if item.get("due") and day >= item["due"] and item.get("last_review") != day:
            step = min(4, item.get("interval_step", 0) + 1)
            item.update(
                interval_step=step,
                last_review=day,
                due=str(today + timedelta(days=(1, 3, 7, 14, 30)[step])),
            )
    elif event == "correct" and hint in ("guided", "keyword", "full"):
        level = 3
    if event == "correct":
        item.setdefault("due", str(today + timedelta(days=1)))
    if level:
        item["level"] = "S" + str(max(int(item.get("level", "S0")[1:]), level))
        item.setdefault("due", str(today + timedelta(days=1)))
    return dict(item, hint=hint)


def decide(count, mode, facts):
    if facts.get("stop") or count >= LIMITS[mode].rounds:
        return "stop" if facts.get("stop") else "limit"
    for reason in ("exhausted", "stuck", "repair", "low_twice"):
        if facts.get(reason):
            return reason
    if mode == "standard" and count >= 3 and not facts.get("valuable"):
        return "covered"
    if facts.get("unclear"):
        return "clarify"
    if facts.get("help"):
        return "support"
    if not facts.get("valuable") and (
        facts.get("covered") or count >= 3 and mode == "standard"
    ):
        return "covered"
    return "narrow" if facts.get("load") else "continue"


def transition(state, event):
    """Persist returned state before showing a prompt or processing an answer."""
    s = deepcopy(state)
    if s["stage"] in ("OUTPUT", "DIALOGUE_WAITING", "RETEST"):
        if "pending" not in s and s.get("pending_question"):
            s["pending"] = s.get("lesson_id", "legacy") + "-pending"
            s.setdefault("attempts", {}).setdefault(
                s["pending"], dict(prompt=s["pending_question"])
            )
        current = s.get("attempts", {}).get(s.get("pending"))
        if not current:
            raise ValueError("reread pending question")
        if current.get("raw"):
            s["stage"] = (
                "RETEST_PENDING" if s["stage"] == "RETEST" else "DIALOGUE_EVALUATE"
            )
    phase = s["stage"]
    op = event["op"]
    log = s.setdefault("events", {})
    key = event["id"]
    if key in log:
        if log[key] != event:
            raise ValueError("conflicting replay")
        return s
    if event["revision"] != s["revision"]:
        raise ValueError("reread")
    if (
        op in ("pause", "mock")
        or op == "continue"
        and phase
        in (
            "OUTPUT",
            "DIALOGUE_WAITING",
            "RETEST",
            "DIALOGUE_EVALUATE",
            "RETEST_PENDING",
        )
    ):
        return s
    mode = s.get("mode", "standard")
    attempts = s.setdefault("attempts", {})
    if op in ("probe", "repair") and phase == {"probe":"INPUT", "repair":"DIAGNOSE"}[op]:
        if op in s or not event["prompt"].strip() or event["prompt"].count("?") > 1:
            raise ValueError("one supplemental question")
        attempts[key] = dict(prompt=event["prompt"], kind=op, help="guided" if op == "repair" else None)
        s[op] = key
        s.update(stage="EXTRA_WAIT", pending=key, return_stage=phase)
    elif phase in ("EXTRA_WAIT", "EXTRA_FEEDBACK") and op == "continue":
        return s
    elif phase == "EXTRA_WAIT" and op == "answer":
        if event["question"] != s["pending"] or not event["raw"].strip():
            raise ValueError("answer")
        attempts[s["pending"]]["raw"] = event["raw"]
        s["stage"] = "EXTRA_FEEDBACK"
    elif (phase == "EXTRA_WAIT" and op == "skip") or (phase == "EXTRA_FEEDBACK" and op == "resolve"):
        outcome = "unobserved" if op == "skip" else event["outcome"]
        if outcome not in ("correct", "failure", "synonym", "unobserved", "uncertain"):
            raise ValueError("invalid outcome")
        source = s.pop("pending")
        attempts[source]["outcome"] = outcome
        if op == "resolve" and attempts[source]["kind"] == "probe" and event.get("full_output"):
            s.update(stage="FOLLOWUP_UPGRADE", study_source=source)
        else:
            s["stage"] = s.pop("return_stage")
    elif phase == "FOLLOWUP_UPGRADE" and op == "publish":
        measure(event["passage"])
        attempts[s["study_source"]]["upgrade"] = event["passage"]
        s["stage"] = "FOLLOWUP_EXPLAIN"
    elif phase == "FOLLOWUP_READY" and op == "continue":
        s["stage"] = s.pop("return_stage")
        s.pop("study_source")
    elif op == "stop" and phase in ("DIALOGUE_WAITING", "FOLLOWUP", "OUTPUT", "READY"):
        s.update(
            stage="DIAGNOSE" if s.get("rounds") else "COMPLETE",
            stop_reason="stop",
            unverified=True,
        )
    elif op == "switch":
        s.update(stage="COMPLETE", unverified=True)
    elif op == "continue" and phase in GATES:
        s["stage"] = GATES[phase]
    elif op == "ask" and phase in ("READY", "REPAIR_READY", "FOLLOWUP"):
        test = phase == "REPAIR_READY"
        if (
            key in attempts
            or event["prompt"].count("?") > 1
            or (
                test
                and (
                    event.get("help")
                    or any(
                        event["prompt"].strip().casefold()
                        == a["prompt"].strip().casefold()
                        for a in attempts.values()
                    )
                )
            )
            or not event["prompt"].strip()
            or (not test and s.get("rounds", 0) >= LIMITS[mode].rounds)
        ):
            raise ValueError("question")
        attempts[key] = dict(
            prompt=event["prompt"],
            help=event.get(
                "help",
                (
                    s.get("action")
                    if phase == "FOLLOWUP" and s.get("action") in ("clarify", "support")
                    else None
                ),
            ),
            test=test,
        )
        s.update(pending=key, stage="RETEST" if test else "DIALOGUE_WAITING")
    elif op == "answer" and phase in ("OUTPUT", "DIALOGUE_WAITING", "RETEST"):
        if event["question"] != s["pending"] or not event["raw"].strip():
            raise ValueError("answer")
        attempts[s["pending"]]["raw"] = event["raw"]
        if phase == "RETEST":
            s.update(stage="RETEST_PENDING")
        else:
            s.update(stage="DIALOGUE_EVALUATE", rounds=s.get("rounds", 0) + 1)
    elif op == "evaluate" and phase == "DIALOGUE_EVALUATE":
        facts = event["facts"]
        s["low"] = s.get("low", 0) + 1 if facts.get("low") else 0
        action = decide(s["rounds"], mode, dict(facts, low_twice=s["low"] >= 2))
        if action in ("clarify", "support", "narrow", "continue"):
            s.update(stage="FOLLOWUP", action=action)
        else:
            s.update(stage="DIAGNOSE", stop_reason=action)
    elif op == "publish" and phase == "SYNTHESIZE":
        goals = dict(s.get("targets", {}))
        for target, kind in event["targets"].items():
            goals.setdefault(target, kind)
        cards = s.get("cards", []) + event.get("cards", [])
        validate(
            mode,
            event["passage"],
            goals,
            cards,
            event.get("old", []),
            s["rounds"],
        )
        s.update(
            targets=goals,
            cards=cards,
            passage=event["passage"],
            required=key,
            stage="REPAIR_EXPLAIN",
            repair_sentence_index=0,
        )
    elif op == "finish" and phase == "RETEST_PENDING":
        outcomes = event.get("outcomes", {})
        deferred = event.get("unverified", [])
        if (not isinstance(outcomes, dict) or not isinstance(deferred, list)
                or not (outcomes or deferred)
                or set(s.get("targets", {})) - set(outcomes) - set(deferred)
                or set(outcomes.values()) - {"correct", "failure", "synonym", "unobserved", "uncertain"}):
            raise ValueError("record outcomes or unresolved targets")
        s.update(deferred=deferred, outcomes=outcomes)
        if event.get("explicit_skip"):
            s["stage"] = "COMPLETE"
        else:
            s.update(stage="FOLLOWUP_UPGRADE", study_source=s["pending"], return_stage="COMPLETE")
    else:
        raise ValueError("illegal transition")
    log[key] = deepcopy(event)
    s["revision"] += 1
    return s


def migrate(legacy, passage):
    """Overlay only an explicitly identified backlog. Never reinterpret old rounds as new ones."""
    if (
        legacy.get("feedback_pending")
        or legacy.get("pending_question")
        or "lesson51" in legacy
        or legacy["stage"]
        not in (
            "REPAIR",
            "REPAIR_EXPLAIN",
            "语料升级",
        )
    ):
        return legacy
    validate("standard", passage, {})
    if not legacy["drafts"] or not legacy["attempts"]:
        raise ValueError("missing evidence")
    return dict(
        legacy,
        lesson51=dict(
            stage="REPAIR_EXPLAIN",
            repair_sentence_index=0,
            revision=0,
            required=legacy["id"] + "-selected51",
            passage=passage,
            optional=list(legacy["drafts"]),
            sources=list(legacy["attempts"]),
            review_shown=False,
        ),
    )
