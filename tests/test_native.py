import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kaikou.scripts.studio_adapter import prepare_answer,reconcile,next_action

class StudioTest(unittest.TestCase):
    def test_readback_after_lost_ack_and_feedback(self):
        q={"id":"question","stage":"迁移待答","revision":1,"prompt":"Why?","notes":"Earlier note"}
        cmd=prepare_answer(q,"  I 想试试.\nIt helps. ","req-01")
        self.assertEqual(reconcile(cmd,[q]),"retry_exact")
        saved={**q,**cmd["fields"],"revision":2}
        self.assertEqual(next_action(saved),"AWAITING_FEEDBACK")
        self.assertEqual(reconcile(cmd,[saved]),"confirmed")
        self.assertEqual(reconcile(cmd,[{**saved,"answer":"other"}]),"conflict")
        self.assertEqual(reconcile(cmd,[{**saved,"stage":"纠错","revision":3}]),"confirmed")
        self.assertTrue(saved["notes"].startswith("Earlier note\n"))
        with self.assertRaises(ValueError):
            prepare_answer(saved,"another attempt","req-02")

