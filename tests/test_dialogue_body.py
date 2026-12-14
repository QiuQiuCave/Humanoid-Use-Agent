"""Run a new instruction without resetting an object held in the gripper."""

import json
import os
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.getenv("HUA_TEST_G1") == "1", "set HUA_TEST_G1=1 for MuJoCo")
class KitchenConversation(unittest.TestCase):
    def test_transfer_in_two_goals(self):
        from hua.g1.dialogue_body import open_body
        from hua.g1.runtime import SCENARIOS, RecordedDecisions, _compare_streams, _reference

        ref = _reference(SCENARIOS["kitchen"])
        provider = RecordedDecisions(ref)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with open_body(None, folder) as body:
                body.warmup()
                task, history = "Pick up the can.", []
                for i in range(1, len(ref["replies"]) + 1):
                    req = body.request(task, 41 - i, history)
                    if i == 12:
                        fields = json.loads(req.payload)
                        self.assertEqual(fields["observation"]["grip"]["left"], 1)
                        stop = json.dumps(
                            {
                                "action": {"type": "finish", "state_version": 12},
                                "progress": "Holding.",
                                "evidence": "Can visible.",
                                "landmarks": [],
                            }
                        )
                        self.assertEqual(body.apply(stop, i), ("finish", None))
                        history.append({"task": task, "status": "finish"})
                        task = "Now put it on the upper shelf."
                        nxt = body.request(task, 40 - i, history)
                        resumed = json.loads(nxt.payload)
                        self.assertEqual(req.rgb, nxt.rgb)
                        self.assertEqual(fields["observation"], resumed["observation"])
                        self.assertEqual(fields["memory"]["history"], resumed["memory"]["history"])
                        self.assertEqual(resumed["memory"]["dialogue"], history)
                        self.assertEqual(resumed["task"], task)
                        req = nxt
                    raw = provider.respond(req)
                    result, error = body.apply(raw, i + int(i >= 12))
                    self.assertEqual((result, error), ("finish" if i == 25 else "accepted", None))
                # Only for comparison with the archival benchmark's 500 ms audit.
                body.sim.hold(25)
                self.assertEqual(len(body.sim.torques), 82500)
                self.assertEqual(json.loads(req.payload)["observation"]["grip"]["left"], 0)
            if os.getenv("HUA_TEST_EXACT") == "1":
                _, matches = _compare_streams(folder, ref)
                self.assertTrue(all(matches.values()), matches)
