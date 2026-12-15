"""HUA five-point public interface, with optional CPU integration checks."""

import io
import json
import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from hua.chat import Chat
from hua.g1.live import _display_action

RECORD = Path(__file__).resolve().parents[1] / "hua/g1/anchor/kitchen.json"


@unittest.skipUnless(find_spec("scipy") and find_spec("numpy"), "install the anchor extra")
class DecisionsTest(unittest.TestCase):
    def setUp(self):
        import numpy as np

        from hua.g1.anchor.five_point import decode_pose
        from hua.g1.anchor.protocol import Decisions

        self.agent = Decisions()
        self.replies = json.loads(RECORD.read_bytes())["replies"]
        self.ref = decode_pose(
            np.array(
                [
                    [0, 0, 0.757, 0, 0, 0],
                    [0.1, 0.215, 0.729, 16, 44, 0],
                    [0.1, -0.215, 0.729, -16, 44, 0],
                    [0, 0.118, 0.035, 0, 0, 0],
                    [0, -0.118, 0.035, 0, 0, 0],
                ]
            )
        )

    def test_preflight_rejections_hold_version_and_limit_memory(self):
        action = self.replies[0]["action"]
        original = self.ref.copy()
        for changes in (
            {"state_version": False},
            {"grip": True},
            {"support": "none"},
            {"support": "both"},
            {"duration_s": 0},
            {"right_ankle": [0] * 6},
        ):
            proposal = {**self.replies[0], "action": {**action, **changes}}
            status, error, path = self.agent.submit(json.dumps(proposal), self.ref)
            self.assertEqual(status, "rejected")
            self.assertIsNone(path)
            self.assertTrue(error)
            self.assertEqual(self.agent.version, 1)
        self.assertTrue((original == self.ref).all())
        self.assertEqual(len(self.agent.history), 5)
        status, _, plan = self.agent.submit(json.dumps(self.replies[0]), self.ref)
        self.assertEqual(status, "accepted")
        self.assertEqual(self.agent.version, 2)
        self.assertGreater(plan.steps, 1)
        self.assertTrue((original == plan.poses[0]).all())

    def test_bad_envelopes_and_stale_finish(self):
        for raw in (
            "{}",
            "null",
            '{"action":{},"action":{}}',
            "bad",
            json.dumps(self.replies[-1]),
            json.dumps({**self.replies[-1], "action": {"type": "finish", "state_version": True}}),
        ):
            self.assertEqual(self.agent.submit(raw, self.ref)[0], "rejected")
        end = {**self.replies[-1], "action": {"type": "finish", "state_version": 1}}
        self.assertEqual(self.agent.submit(json.dumps(end), self.ref), ("finish", None, None))

    def test_provider_schema_and_visible_fields(self):
        with patch.dict(
            os.environ,
            {
                "HUA_CHAT_URL": "https://example.invalid/v1/chat/completions",
                "HUA_CHAT_MODEL": "example",
            },
            clear=True,
        ):
            provider = Chat()
            request = self.agent.request(
                "Look around.", 4, {"state_version": 1}, (b"h", b"w", b"s")
            )
            result = io.BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}')
            with patch.object(provider.http, "open", return_value=result) as send:
                self.assertEqual(provider.respond(request), "ok")
            body = json.loads(send.call_args.args[0].data)
        self.assertEqual(len(body["messages"][1]["content"]), 4)
        self.assertNotIn("landmarks", request.response_schema["properties"])
        descriptor = body["response_format"]["json_schema"]
        self.assertTrue(descriptor["strict"])
        variants = descriptor["schema"]["properties"]["action"]["anyOf"]
        self.assertEqual(
            [v["properties"]["type"]["enum"][0] for v in variants],
            ["five_point", "finish", "abort"],
        )
        action = self.replies[0]["action"]
        self.assertEqual(set(variants[0]["required"]), set(action))
        self.assertEqual(_display_action({**action, "private": "ignored"}), action)

    def test_setup_rejects_changed_download(self):
        from hua.g1.anchor.__main__ import fetch

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("hua.g1.anchor.__main__.urlopen", return_value=io.BytesIO(b"corrupt")),
        ):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                fetch(Path(tmp), "json.hpp")


@unittest.skipUnless(os.getenv("HUA_TEST_ANCHOR") == "1", "requires a local Anchor CPU setup")
class KitchenTest(unittest.TestCase):
    def test_offline_replay_with_physics_and_integrity_checks(self):
        from hua.g1.anchor.episode import demo
        from hua.g1.runtime import verify_episode

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "kitchen"
            result = demo(folder)
            self.assertEqual(result["requests"], 14)
            self.assertEqual(result["model_calls"], 0)
            self.assertTrue(result["strict"])
            self.assertEqual(verify_episode(folder)["steps"], 55800)
            path = folder / "public/trace.json"
            log = json.loads(path.read_bytes())
            event = next(r for r in log["turns"] if "grip_at_ms" in r)
            event["grip_at_ms"] += 20
            path.write_text(json.dumps(log))
            with self.assertRaisesRegex(ValueError, "execution time"):
                verify_episode(folder)

    def test_provider_retry_and_custom_instruction(self):
        from hua.g1.anchor.episode import simulate
        from hua.g1.runtime import verify_episode

        seen = []

        class Provider:
            def respond(self, request):
                seen.append(request)
                if len(seen) == 1:
                    return "invalid"
                return json.dumps(
                    {
                        "action": {"type": "finish", "state_version": 1},
                        "progress": "Done.",
                        "evidence": "Checked.",
                    }
                )

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "trial"
            result = simulate(Provider(), folder, task="Look around.", limit=2)
            self.assertEqual(result["rejected"], 1)
            self.assertEqual(seen[0].rgb, seen[1].rgb)
            payload = json.loads(seen[1].payload)
            self.assertEqual(payload["history"][-1]["result"], "format")
            self.assertEqual(payload["remaining"], 1)
            self.assertEqual(payload["observation"]["state_version"], 1)
            self.assertEqual(
                set(payload["observation"]),
                {
                    "state_version",
                    "reference",
                    "measured",
                    "cameras",
                    "frame_in_start_xy_yaw_deg",
                    "left_tcp_xyz",
                    "left_jaw_width",
                    "grip",
                },
            )
            self.assertTrue(verify_episode(folder)["diagnostics_only"])
