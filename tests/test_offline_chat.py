"""Check the optional two-goal replay using public requests only."""

import json
import sys
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from hua.action import decode, validate
from hua.agent import Request, profile
from hua.g1.__main__ import factory, main


@unittest.skipUnless(find_spec("mujoco") and find_spec("onnxruntime"), "install the g1 extra")
class OfflineChatTests(unittest.TestCase):
    def setUp(self):
        self.provider = factory("hua.g1.offline_chat:KitchenReplay")

    def decide(self, task, version, error=None, **fields):
        observation = {"state_version": version, "mode": "operate", **fields}
        packet = {"task": task, "body": profile("g1"), "observation": observation, "error": error}
        request = Request("", json.dumps(packet), (b"h", b"w", b"s"))
        reply = decode(self.provider.respond(request))
        validate(reply["action"], packet["body"], observation)
        return reply["action"]

    def test_replay_cli_never_constructs_a_model_adapter(self):
        with (
            patch.object(sys, "argv", ["hua.g1", "chat", "--replay"]),
            patch("hua.g1.__main__.factory", side_effect=AssertionError("unexpected model")),
            patch("hua.g1.dialogue.ChatViewer"),
            patch("hua.g1.dialogue.converse", return_value={}) as converse,
            patch("builtins.print"),
        ):
            main()
        self.assertIsInstance(converse.call_args.args[1], type(self.provider))

    def test_follow_up_reuses_observation_and_reset_restarts_replay(self):
        first = self.decide("拿起红罐。", 1)
        self.assertEqual(first["type"], "forward")
        self.assertEqual(self.decide("Pick up the red can.", 12)["type"], "finish")
        turn = self.decide("Now put it on the upper shelf.", 12)
        self.assertEqual(turn["type"], "turn")
        self.assertEqual(self.decide("把它放到上层", 12), turn)
        self.assertEqual(self.decide("放到上层", 25)["type"], "finish")
        self.assertEqual(self.decide("Pick up the red can!", 1), first)

    def test_unknown_out_of_order_or_rejected_commands_stop(self):
        self.assertEqual(self.decide("Look around.", 1)["type"], "abort")
        self.assertEqual(self.decide("放到上层", 1)["type"], "abort")
        self.assertEqual(self.decide("拿起红罐", 14)["type"], "abort")
        self.assertEqual(self.decide("放到上层", 23, error="grip_hold")["type"], "abort")

    def test_release_uses_the_same_public_hold_as_the_demo(self):
        tcp = {"xyz_m": [0.49885, 0.15783, 0.40622], "quat_wxyz": [1, 0, 0, 0]}
        action = self.decide("放到上层", 23, grip={"left": 1}, tcp=tcp)
        self.assertEqual(action["actions"], [{**tcp, "grip": 0, "duration_s": 1.8}])

    @unittest.skipUnless(find_spec("scipy"), "install the anchor extra")
    def test_anchor_uses_its_own_recording_and_terminal_schema(self):
        from hua.g1.anchor.episode import reference
        from hua.g1.anchor.protocol import Decisions

        agent = Decisions()
        rgb = (b"h", b"w", b"s")
        for version, proposal in enumerate(reference()["replies"], 1):
            observation = {"state_version": version}
            if version == 6:
                agent.version = version
                for task, status in (("Look around", "abort"), ("拿起红罐", "finish")):
                    raw = self.provider.respond(agent.request(task, 20, observation, rgb))
                    self.assertEqual(agent.submit(raw, None), (status, None, None))
            task = "拿起红罐" if version < 6 else "把它放到上层"
            reply = self.provider.respond(agent.request(task, 20, observation, rgb))
            self.assertEqual(json.loads(reply), proposal)
