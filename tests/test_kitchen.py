"""The packaged G1 kitchen has separate recorded-decision and new-model paths."""

import json
import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

TASK = (
    "Take the beverage can from the dining table and put it on the upper shelf of the pantry rack."
)


@unittest.skipUnless(find_spec("mujoco") and find_spec("onnxruntime"), "install the g1 extra")
class RecordedHoldTests(unittest.TestCase):
    def test_only_recorded_holds_follow_public_tcp(self):
        from hua.g1.motion import Rejected, parse, pose, rotation
        from hua.g1.runtime import SCENARIOS, _demo_reply, _reference

        ref = _reference(SCENARIOS["kitchen"])
        raw = ref["replies"][22]
        original = json.loads(raw)
        waypoint = original["action"]["actions"][0]
        tcp = {key: waypoint[key] for key in ("xyz_m", "quat_wxyz")}
        obs = {"state_version": 23, "grip": {"left": 1}, "tcp": tcp}
        self.assertEqual(_demo_reply(ref, 23, obs), raw)

        # The same public observation that caused a rejected release on a threaded BLAS run.
        tcp.update(
            xyz_m=[0.498853801, 0.157834715, 0.406218786],
            quat_wxyz=[0.999246376, 0.019701957, -0.022209654, -0.025004899],
        )
        start = pose(rotation(tcp["quat_wxyz"]), tcp["xyz_m"])
        with self.assertRaisesRegex(Rejected, "grip_hold"):
            parse(original["action"], 23, start, 1)
        resolved = json.loads(_demo_reply(ref, 23, obs))
        waypoint.update(tcp)
        self.assertEqual(resolved, original)
        self.assertEqual(parse(resolved["action"], 23, start, 1)[0].grip, 0)
        self.assertEqual(_demo_reply(ref, 24, obs), ref["replies"][23])
        self.assertEqual(_demo_reply(ref, 23, {**obs, "state_version": 22}), raw)


@unittest.skipUnless(os.getenv("HUA_TEST_G1") == "1", "set HUA_TEST_G1=1 for MuJoCo integration")
class KitchenTests(unittest.TestCase):
    def test_kitchen_is_the_offline_default(self):
        from hua.g1.runtime import demo, verify_episode

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "kitchen"
            with patch("hua.chat.Chat.respond", side_effect=AssertionError("unexpected provider")):
                result = demo(folder)
            self.assertEqual((result["requests"], result["rejected"]), (25, 0))
            comparison = json.loads((folder / "comparison.json").read_bytes())
            self.assertEqual(result["matches_recording"], all(comparison.values()))
            scene = json.loads((folder / "scene.json").read_bytes())
            self.assertEqual(
                (scene["scene"], scene["seed"], scene["task"]), ("kitchen", 1401, TASK)
            )
            score = verify_episode(folder)
            self.assertEqual(score["steps"], 82500)
            self.assertGreater(score["held_ms"], 39000)
            if os.getenv("HUA_TEST_EXACT") == "1":
                self.assertTrue(result["matches_recording"], comparison)
                self.assertEqual(result["adjusted_holds"], [])
                self.assertEqual(score["held_ms"], 39477)
            self.assertTrue(score["placement_complete"] and score["passed"])
            self.assertTrue(all(score["checks"].values()) and all(score["quality"].values()))
            self.assertGreater(score["travel_m"], 2)
            self.assertGreater(score["withdrawal_min_m"], 0.07)
            path = folder / "public" / "trace.json"
            trace = json.loads(path.read_bytes())
            trace["turns"][22]["reply"] += " "
            path.write_text(json.dumps(trace))
            with self.assertRaisesRegex(ValueError, "round 23: reply differs"):
                verify_episode(folder)
            with self.assertRaises(FileExistsError):
                demo(folder)

    def test_provider_drives_fresh_scene_without_recorded_decisions(self):
        from hua.g1.runtime import simulate, verify_episode

        seen = []

        class Probe:
            def respond(self, request):
                payload = json.loads(request.payload)
                seen.append((payload, request.rgb))
                version = payload["observation"]["state_version"]
                action = {"type": "finish", "state_version": version}
                if len(seen) == 1:
                    action.update(type="turn", frame="base_at_obs", yaw_rad=0.07)
                return json.dumps(
                    {
                        "action": action,
                        "evidence": "Visual probe.",
                        "progress": "Checking the scene.",
                        "landmarks": [],
                    }
                )

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("hua.g1.runtime._reference", side_effect=AssertionError("recording read")),
        ):
            folder = Path(tmp) / "live"
            summary = simulate(Probe(), folder, limit=2)
            self.assertEqual(summary["outcome"], "finish")
            self.assertFalse(summary["placement_complete"])
            self.assertEqual(len(seen), 2)
            self.assertNotEqual(seen[0][1], seen[1][1])
            self.assertFalse(seen[0][0]["memory"]["history"])
            self.assertEqual(seen[1][0]["memory"]["history"][0]["submitted"]["type"], "turn")
            for i, (payload, images) in enumerate(seen):
                self.assertEqual(payload["task"], TASK)
                self.assertEqual(payload["remaining"], 2 - i)
                self.assertEqual(len(images), 3)
                for private in ("prop_0", "rack_2", "qpos", "contact_force", "seed", "S1-A-T5"):
                    self.assertNotIn(private, json.dumps(payload))
            self.assertFalse((folder / "comparison.json").exists())
            self.assertFalse(verify_episode(folder)["passed"])

    def test_unregistered_kitchen_seed_fails_before_request(self):
        from hua.g1.runtime import simulate

        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "fixed seed"):
            simulate(None, Path(tmp) / "unused", seed=1402, limit=1)
