"""Build existing Speaking Studio tool arguments. No credentials or local learner store."""
from hashlib import sha256
import json

from .adaptive import STAGES


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False)


def next_action(record):
    fields = record.get("fields", record)
    if fields.get("answer") and fields.get("stage") == "待反馈":
        return "AWAITING_FEEDBACK"
    return STAGES[fields["stage"]]


def prepare_answer(question, raw, request_id, assistance="unknown"):
    """One original per question record. A deliberate retry starts a new question sibling."""
    if not isinstance(raw,str) or not raw.strip() or len(raw)>12000:
        raise ValueError("empty or overlong answer; keep draft and split long answers before saving")
    if not request_id or assistance not in ("guided","unknown","self_reported_unassisted"):
        raise ValueError("invalid request metadata")
    if question.get("answer") or question["stage"] not in ("迁移待答","脱稿作答"):
        raise ValueError("recover existing attempt before writing")
    identity = {"question":question["id"],"prompt":question["prompt"],"raw":raw,
                "requestId":request_id,"assistance":assistance}
    digest = sha256(canonical(identity).encode()).hexdigest()
    marker = canonical({"policy":"kaikou-4.0.0","requestId":request_id,"digest":digest,"help":assistance})
    note = "\n".join(filter(None,[question.get("notes"), marker]))
    return {"id":question["id"],"expectedRevision":question["revision"],"resume":True,
            "fields":{"answer":raw,"stage":"待反馈","notes":note}}


def reconcile(command, records):
    """After failed/unknown receipt, compare with archive read-back; never blind overwrite."""
    found = next((r for r in records if r["id"]==command["id"]),None)
    if not found:
        return "read_again"
    wanted = command["fields"]
    marker = wanted["notes"].splitlines()[-1]
    if marker in (found.get("notes") or "").splitlines() and found.get("answer")==wanted["answer"]:
        return "confirmed"
    if found["revision"]==command["expectedRevision"] and not found.get("answer"):
        return "retry_exact"
    return "conflict"

