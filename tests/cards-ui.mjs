// Test the click handlers against an in-memory document, without a browser or live account.
// Run from the project root with Node 18+ and Python 3.10+.
import { strict as assert } from "node:assert";
import { execFileSync } from "node:child_process";
import { runInNewContext } from "node:vm";

function mount(rows) {
  const input = JSON.stringify({ cards: rows, stage: "review", limit: rows.length });
  const source = execFileSync(process.env.PYTHON || (process.platform === "win32" ? "python" : "python3"),
    ["-B", "kaikou/scripts/cards.py"], {
      input, encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" }
    });
  const nodes = Object.fromEntries(Array.from(source.matchAll(/\bid="(\w+)"/g), match =>
    [match[1], { classList: { toggle(name, selected) { this[name] = selected; } } }]));
  nodes.deck.textContent = source.match(/<script id="deck" type="application\/json">([\s\S]*?)<\/script>/)[1];
  const script = source.match(/<script>([\s\S]*?)<\/script>/)[1];
  runInNewContext(script, { document: { getElementById: id => nodes[id] } }, { timeout: 1000 });
  return nodes;
}

const records = [
  { front: "first", back: "one", note: "example" },
  { front: "second", back: "two" },
  { front: "third", back: "three" }
];
const ui = mount(records);
function check(i, back = false) {
  assert.equal(ui.phrase.textContent, back ? records[i].back : records[i].front);
  assert.equal(ui.face.classList.answer, back);
  assert.equal(ui.note.hidden, !back || !records[i].note);
  assert.equal(ui.note.textContent, back ? records[i].note || "" : "");
  assert.equal(ui.count.textContent, (i + 1) + " / 3");
  assert.equal(ui.bar.value, i + 1);
  assert.equal(ui.bar.max, 3);
  assert.equal(ui.prev.hidden || ui.next.hidden, false);
}
check(0);
ui.face.onclick(); check(0, true);
ui.turn.onclick(); check(0);
ui.turn.onclick(); check(0, true);
ui.next.onclick(); check(1);
ui.face.onclick(); check(1, true);
ui.next.onclick(); check(2);
ui.next.onclick(); check(0);
ui.prev.onclick(); check(2);
ui.face.onclick(); check(2, true);
ui.prev.onclick(); check(1);
ui.prev.onclick(); check(0);
const single = mount([records[1]]);
assert.ok(single.prev.hidden && single.next.hidden);
single.turn.onclick();
assert.equal(single.phrase.textContent, "two");
console.log("12 deck states and single-card navigation passed");
