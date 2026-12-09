"""Run the adapter against the installed Studio archive implementation on synthetic state."""
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kaikou.scripts.studio_adapter import prepare_answer, reconcile, next_action

q={"id":"q","stage":"迁移待答","revision":1,"kind":"attempt","parentId":"fixture","topic":"Test",
   "date":"2026-01-01","prompt":"How would you decide?"}
cmd=prepare_answer(q,"I would 试一试.\nThen check.","request-one")
module=Path(sys.argv[1]).resolve().as_uri()
script="""
import assert from 'node:assert/strict';
const {saveArchiveStage,archiveView,archiveResume}=await import(process.argv[1]);
const payload=JSON.parse(await new Response(process.stdin).text());
const state={attempts:[{id:'legacy'}],totals:{answered:42}};
const {id,revision,...fields}=payload.q;
saveArchiveStage(state,{id:'fixture',expectedRevision:0,fields:{kind:'lesson',stage:'输入',date:fields.date,topic:'Test'}},0);
saveArchiveStage(state,{id,expectedRevision:0,fields,resume:true},1);
saveArchiveStage(state,payload.cmd,2);
assert.equal(archiveResume(state).answer,payload.cmd.fields.answer);
assert.throws(()=>saveArchiveStage(state,payload.cmd,3));
assert.deepEqual(state.attempts,[{id:'legacy'}]);
assert.equal(state.totals.answered,42);
console.log(JSON.stringify(archiveResume(state)));
"""
result=subprocess.run(["node","--input-type=module","-e",script,module],input=json.dumps({"q":q,"cmd":cmd}).encode(),
                      capture_output=True,check=True)
saved=json.loads(result.stdout)
assert reconcile(cmd,[saved])=="confirmed"
assert next_action(saved)=="AWAITING_FEEDBACK"
print(json.dumps({"ok":True,"revision":saved["revision"],"pendingFeedback":True,"legacyUnchanged":True,
                  "lostAckReconciled":True,"digestMarker":saved["notes"]}))

