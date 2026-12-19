"""Build a read-only review deck or a question-only card for inline HTML previews."""

from html import escape
import json
import sys

_LABELS = {"review": "复习", "correction": "纠错", "reading": "精读"}


def _preview(html):
    fence = chr(96) * 3
    return fence + "html preview\n" + html + "\n" + fence


def render_prompt(prompt):
    """Render only the exact stored question. Never accept a lesson object or a solution."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Expected one non-empty question.")
    text = escape(prompt).replace(chr(96), "&#96;")
    return _preview("""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>开口 · 脱稿练习</title>
<style>
:root{color-scheme:light dark}
body{margin:5px;font:16px/1.55 system-ui;color:CanvasText;background:Canvas}
main{max-width:570px;margin:auto;padding:16px;border:1px solid #8885;border-radius:20px}
summary{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:44px;
cursor:pointer;list-style:none;font-weight:600;color:light-dark(#12674f,#77dbb7)}
summary::-webkit-details-marker{display:none}
summary span{padding:9px 14px;border:1px solid #8886;border-radius:13px;font-size:15px}
details[open] .show,details:not([open]) .hide{display:none}
p{white-space:pre-wrap;overflow-wrap:anywhere;font-size:1.25rem;font-weight:550;
padding:22px 16px;border-radius:14px;background:#809e9919;margin:12px 0 0}
footer{font-size:14px;opacity:.82;margin-top:14px}
</style>
<main><details open><summary>开口 · 脱稿练习<span class="hide">收起题目</span><span class="show">再看题目</span></summary>
<p lang="en" dir="auto">""" + text + """</p></details>
<footer>用自己的话说一遍，再把回答发到聊天中。</footer></main></html>""")


def render(cards, *, stage="review", limit=12):
    """Return a preview block. The caller checks the lesson phase and remaining budget."""
    if not isinstance(stage, str) or stage not in _LABELS:
        raise ValueError("Use only for reading, correction or review.")
    if type(limit) is not int or not 1 <= limit <= 12:
        raise ValueError("Expected a remaining budget between 1 and 12.")
    if not isinstance(cards, list) or not 1 <= len(cards) <= limit:
        raise ValueError("Need one or more cards within the remaining budget.")
    rows, seen = [], set()
    for card in cards:
        if not isinstance(card, dict):
            raise ValueError("Each card must be an object.")
        row = {}
        for key in ("front", "back", "note"):
            value = card.get(key, "")
            if not isinstance(value, str) or (not value.strip() and key != "note"):
                raise ValueError("Provide nonempty front/back and optional text note.")
            if value.strip():
                row[key] = value.strip()
        pair = row["front"], row["back"]
        if pair in seen:
            raise ValueError("Remove repeated cards.")
        seen.add(pair)
        rows.append(row)
    # Keep untrusted course text inside the JSON element and the Markdown fence.
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace(chr(96), r"\u0060")
    html = _HTML.replace("@STAGE@", _LABELS[stage]).replace("@DATA@", payload)
    return _preview(html)


_HTML = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>开口 · @STAGE@</title>
<style>
body{color-scheme:light dark;font:16px/1.5 system-ui;margin:5px;color:CanvasText;background:Canvas}
main{max-width:570px;margin:auto;padding:16px;border-radius:20px;border:1px solid #8885}
header,footer{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
header b{color:light-dark(#12674f,#77dbb7)}
progress{display:block;width:100%;height:6px;margin:16px 0;accent-color:#159976}
button{min-height:44px;border-radius:13px;padding:10px;border:1px solid #8886;color:inherit;background:none;font:inherit;cursor:pointer}
#face{display:flex;width:100%;flex-direction:column;justify-content:space-between;align-items:center;gap:16px;padding:18px 14px;min-height:200px;background:#809e9919;border:0;margin-bottom:14px;overflow-wrap:anywhere}
#face.answer{background:#19a1781b}
#phrase{font-size:1.25rem;font-weight:550;text-wrap:balance}
#note{font-size:0.94rem}
#turn{background:#08644e;color:white;flex:1}
small{opacity:.82;font-size:.875rem}
[hidden]{display:none!important}
@media(max-width:350px){main{padding:11px}footer button{font-size:14px;padding:8px}}
</style>
<main><header><b>开口 · @STAGE@</b><span id="count"></span></header>
<progress id="bar" aria-label="卡片位置"></progress>
<button id="face" type="button" aria-live="polite"><small id="side"></small><span id="phrase"></span><span id="note" hidden></span><small id="tip"></small></button>
<footer><button id="prev" type="button">上一张</button><button id="turn" type="button">查看答案</button><button id="next" type="button">下一张</button></footer></main>
<script id="deck" type="application/json">@DATA@</script>
<script>
(()=>{
  const el=id=>document.getElementById(id), cards=JSON.parse(el("deck").textContent);
  let i=0,back=false;
  function paint(){
    const c=cards[i];
    el("count").textContent=(i+1)+" / "+cards.length;
    el("bar").max=cards.length;el("bar").value=i+1;
    el("side").textContent=back?"参考表达":"先开口，再核对";
    el("phrase").textContent=back?c.back:c.front;
    el("note").textContent=back&&c.note?c.note:"";
    el("note").hidden=!back||!c.note;
    el("tip").textContent=back?"点击翻回正面":"点击翻面";
    el("turn").textContent=back?"翻回正面":"查看答案";
    el("face").classList.toggle("answer",back);
    el("next").hidden=el("prev").hidden=cards.length===1;
  }
  function move(n){i=(i+n+cards.length)%cards.length;back=false;paint()}
  el("face").onclick=el("turn").onclick=()=>{back=!back;paint()};
  el("prev").onclick=()=>move(-1);
  el("next").onclick=()=>move(1);
  paint();
})();
</script></html>"""


def main():
    request = json.load(sys.stdin)
    if isinstance(request, dict) and request.get("stage") == "prompt":
        if set(request) != {"stage", "prompt"}:
            raise ValueError("Pass only stage and the stored question.")
        print(render_prompt(request["prompt"]))
        return
    if not isinstance(request, dict) or "stage" not in request or "limit" not in request:
        raise ValueError("Specify stage, limit and cards.")
    print(render(request.get("cards"), stage=request["stage"], limit=request["limit"]))


if __name__ == "__main__":
    main()
