"""Local protocol checks and optional physical regression tests. No model service required."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from hua import Request, profile
from hua.chat import Chat, ChatHTTPError
from hua.g1.assets import POLICY_REL, verify_assets
from hua.replay import digest

HERE = Path(__file__).resolve().parents[1]


class DeploymentTests(unittest.TestCase):
    def test_resources_and_body(self):
        root = verify_assets()
        self.assertEqual(
            digest((root / POLICY_REL / "actor.onnx").read_bytes()),
            "cf4067087eabfb6b8d56d514705ffb1f39f32cebdde7defad506ea9c8102b62a",
        )
        self.assertEqual(
            set(profile("g1")["actions"]),
            {"turn", "forward", "adjust", "squat", "motion", "finish", "abort"},
        )

    def test_bad_explicit_root_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"HUA_G1_ASSETS": tmp}):
            with self.assertRaisesRegex(FileNotFoundError, "HUA_G1_ASSETS"):
                verify_assets()

    def test_chat_request_is_public_only(self):
        with patch.dict(
            os.environ,
            {
                "HUA_CHAT_URL": "https://example.invalid/v1/chat/completions",
                "HUA_CHAT_MODEL": "example",
            },
            clear=True,
        ):
            provider = Chat()
            req = Request(
                "Display",
                json.dumps({"body": profile("g1"), "task": "Inspect."}),
                (b"head", b"wrist", b"side"),
            )
            result = io.BytesIO(b'{"choices":[{"message":{"content":"test-reply"}}]}')
            with patch.object(provider.http, "open", return_value=result) as call:
                self.assertEqual(provider.respond(req), "test-reply")
            call.assert_called_once()
            packet = json.loads(call.call_args.args[0].data)
            system, user = packet["messages"]
            self.assertEqual(len(user["content"]), 4)
            self.assertEqual(system["content"] + user["content"][0]["text"], req.prompt)
            self.assertEqual(packet["response_format"]["json_schema"]["name"], "hua_decision")
            self.assertNotIn("qpos", str(packet))

    def test_no_default_online_service(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
            Chat()

    def test_chat_error_reports_bounded_detail_without_secrets_or_retries(self):
        env = {
            "HUA_CHAT_URL": "https://example.invalid/v1/chat/completions",
            "HUA_CHAT_MODEL": "example",
            "HUA_CHAT_KEY": "secret-test-key",
        }
        request = Request("System", json.dumps({"body": profile("g1")}), (b"a", b"b", b"c"))
        cases = (
            (400, b'{"error":{"message":"unsupported anyOf","input":"private"}}', "anyOf"),
            (401, b"Invalid key secret-test-key\nBearer private", "Invalid key"),
            (422, b'{"detail":[{"msg":"bad schema","input":"private"}]}', "bad schema"),
            (500, b"<html>private</html>", "HTTP 500"),
            (503, b"busy " + b"x" * 1000, "busy"),
        )
        with patch.dict(os.environ, env, clear=True):
            provider = Chat()
            for code, body, detail in cases:
                error = HTTPError(provider.endpoint, code, "failure", {}, io.BytesIO(body))
                with (
                    self.subTest(code=code),
                    patch.object(provider.http, "open", side_effect=error) as call,
                ):
                    with self.assertRaises(ChatHTTPError) as caught:
                        provider.respond(request)
                    call.assert_called_once()
                    message = str(caught.exception)
                    self.assertIn(f"HTTP {code}", message)
                    self.assertIn(detail, message)
                    self.assertNotRegex(message, "secret-test-key|private|\n")
                    self.assertLess(len(message), 550)
                    self.assertTrue(error.closed)


@unittest.skipUnless(os.getenv("HUA_TEST_G1") == "1", "set HUA_TEST_G1=1 for MuJoCo integration")
class PhysicsTests(unittest.TestCase):
    def test_recorded_rollout(self):
        import numpy as np

        from hua.g1.runtime import demo, verify_episode

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "demo"
            result = demo(folder, scene="shelf")
            self.assertEqual((result["requests"], result["rejected"]), (11, 0))
            comparison = json.loads((folder / "comparison.json").read_bytes())
            self.assertEqual(result["matches_recording"], all(comparison.values()))
            if os.getenv("HUA_TEST_EXACT") == "1":
                self.assertTrue(result["matches_recording"], comparison)
            score = verify_episode(folder)
            self.assertTrue(score["placement_complete"])
            self.assertEqual(score["steps"], 29440)
            self.assertEqual([k for k, v in score["checks"].items() if not v], ["tucked"])
            with self.assertRaises(FileExistsError):
                demo(folder, scene="shelf")

            # Only alter this test's disposable recording. Reject drift before torque replay.
            for file, change, reason in (
                ("scene.json", {"actor_sha256": "0" * 64}, "checkpoint"),
                ("scene.json", {"predictive_forward": False}, "controller"),
                ("comparison.json", {"history": not comparison["history"]}, "comparison"),
            ):
                path = folder / file
                original = path.read_bytes()
                path.write_text(json.dumps({**json.loads(original), **change}))
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, reason):
                    verify_episode(folder)
                path.write_bytes(original)
            physics = folder / "physics.npz"
            with np.load(physics, allow_pickle=False) as data:
                streams = dict(data)
            streams["raw"][0, 0] += 1
            np.savez(physics, **streams)
            with self.assertRaisesRegex(ValueError, "physics stream digest"):
                verify_episode(folder)
            del streams["commands"]
            np.savez(physics, **streams)
            with self.assertRaisesRegex(ValueError, "incomplete demo physics"):
                verify_episode(folder)

    def test_crouch_correction_and_false_finish(self):
        from hua.g1.runtime import simulate, verify_episode

        public = []
        actions = iter(
            [
                {"type": "squat", "drop_m": 0.045},
                {"type": "adjust", "frame": "base_at_obs", "dx_m": -0.04, "dy_m": 0.01},
                {"type": "squat", "drop_m": 0.0},
                {"type": "adjust", "frame": "base_at_obs", "dx_m": -0.04, "dy_m": 0.01},
                {"type": "finish"},
            ]
        )

        class Local:
            def respond(self, req):
                packet = json.loads(req.payload)
                public.append((packet, req.rgb))
                return json.dumps(
                    {
                        "action": {
                            **next(actions),
                            "state_version": packet["observation"]["state_version"],
                        },
                        "evidence": "Offline test.",
                        "progress": "Checking.",
                        "landmarks": [],
                    }
                )

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "check"
            result = simulate(Local(), folder, scene="shelf", limit=5)
            self.assertEqual(result["outcome"], "finish")
            self.assertEqual(result["rejected"], 1)
            self.assertEqual(public[2][0]["error"], "wrong_mode")
            self.assertEqual(public[1][0]["observation"], public[2][0]["observation"])
            self.assertEqual(public[1][1], public[2][1])
            for payload, frames in public:
                self.assertEqual(
                    set(payload), {"body", "task", "error", "remaining", "memory", "observation"}
                )
                for key in ("test_cylinder", "qpos", "shelf_1", "contact_force", "seed"):
                    self.assertNotIn(key, json.dumps(payload))
                self.assertEqual(len(frames), 3)
            score = verify_episode(folder)
            self.assertTrue(score["checks"]["upright"])
            self.assertFalse(score["placement_complete"])
            self.assertFalse(score["checks"]["upper_alone"])

    def test_invalid_response_and_budget(self):
        from hua.g1.runtime import simulate, verify_episode

        class Malformed:
            def respond(self, req):
                return "bad response"

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "check"
            result = simulate(Malformed(), folder, limit=1)
            self.assertEqual(result["outcome"], "request_limit")
            self.assertEqual(result["simulation_seconds"], 1.8)
            self.assertFalse(verify_episode(folder)["passed"])

    def test_other_task_uses_diagnostics_only(self):
        from hua.g1.runtime import simulate, verify_episode

        class Finish:
            def respond(self, req):
                return json.dumps(
                    {
                        "action": {"type": "finish", "state_version": 1},
                        "evidence": "RGB received.",
                        "progress": "Observed.",
                        "landmarks": [],
                    }
                )

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "observe"
            summary = simulate(Finish(), folder, scene="shelf", task="Look at the table.", limit=1)
            self.assertNotIn("placement_complete", summary)
            report = verify_episode(folder)
            self.assertTrue(report["diagnostics_only"])
            self.assertIn("upper_alone", report["checks"])
            self.assertNotIn("placement_complete", report)
            self.assertNotIn("passed", report)

    def test_provider_failure_is_recorded(self):
        from hua.g1.runtime import simulate, verify_episode

        class Failing:
            def respond(self, req):
                raise TimeoutError("offline check")

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "check"
            with self.assertRaises(TimeoutError):
                simulate(Failing(), folder, limit=2)
            self.assertEqual((folder / "outcome.txt").read_text(), "interrupted")
            self.assertEqual(json.loads((folder / "summary.json").read_bytes())["requests"], 1)
            self.assertTrue((folder / "public/001/prompt.txt").exists())
            self.assertFalse(json.loads((folder / "verification.json").read_bytes())["passed"])
            trace = folder / "public/trace.json"
            evidence = trace.read_bytes()
            with self.assertRaisesRegex(ValueError, "interrupted episode"):
                verify_episode(folder)
            self.assertEqual(trace.read_bytes(), evidence)
            self.assertNotIn("reply", json.loads(evidence)["turns"][-1])
