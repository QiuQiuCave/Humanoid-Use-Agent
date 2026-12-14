"""The packaged G1 kitchen has separate recorded-decision and new-model paths."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TASK = (
    "Take the beverage can from the dining table and put it on the upper shelf of the pantry rack."
)


@unittest.skipUnless(os.getenv("HUA_TEST_G1") == "1", "set HUA_TEST_G1=1 for MuJoCo integration")
class KitchenTests(unittest.TestCase):
    def test_kitchen_is_the_offline_default(self):
        from hua.g1.runtime import demo, verify_episode

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "kitchen"
            with patch("hua.chat.Chat.respond", side_effect=AssertionError("unexpected provider")):
                result = demo(folder)
            self.assertEqual((result["requests"], result["rejected"]), (25, 0))
            self.assertTrue(result["matches_recording"])
            scene = json.loads((folder / "scene.json").read_bytes())
            self.assertEqual(
                (scene["scene"], scene["seed"], scene["task"]), ("kitchen", 1401, TASK)
            )
            score = verify_episode(folder)
            self.assertEqual(score["steps"], 82500)
            self.assertEqual(score["held_ms"], 39477)
            self.assertTrue(score["placement_complete"] and score["passed"])
            self.assertTrue(all(score["checks"].values()) and all(score["quality"].values()))
            self.assertGreater(score["travel_m"], 2)
            self.assertGreater(score["withdrawal_min_m"], 0.07)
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
