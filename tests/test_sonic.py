"""HUA-5P adapter checks, including an optional real SONIC CPU session."""

import json
import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch


class AssetTests(unittest.TestCase):
    def test_mismatched_release_rejected(self):
        from hua.g1.sonic.assets import verified_files

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HUA_SONIC_ROOT=tmp):
            with self.assertRaisesRegex(ValueError, "HUA_SONIC_ROOT"):
                verified_files()
            Path(tmp, "model_encoder.onnx").write_bytes(b"wrong variant")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                verified_files()


@unittest.skipUnless(find_spec("onnxruntime") and find_spec("numpy"), "requires g1")
class PacketTests(unittest.TestCase):
    def test_g1_mode_joint_order_and_rotation(self):
        import numpy as np

        from hua.g1.sonic.policy import encoder_input

        positions = np.arange(290).reshape(10, 29)
        base = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        packet = encoder_input(base, positions, -positions, np.tile(np.eye(3), (10, 1, 1)))
        self.assertEqual(packet.shape, (1, 1762))
        row = packet[0]
        np.testing.assert_equal(row[4:10], [0, 6, 12, 1, 7, 13])
        np.testing.assert_equal(row[294:584], -row[4:294])
        np.testing.assert_equal(row[601:661], np.tile([0, 1, -1, 0, 0, 0], 10))
        self.assertFalse(np.any(np.r_[row[:4], row[584:601], row[661:]]))


@unittest.skipUnless(os.getenv("HUA_TEST_SONIC") == "1", "set HUA_TEST_SONIC=1 for SONIC")
class IntegrationTests(unittest.TestCase):
    def test_provider_motion_and_independent_verification(self):
        import numpy as np

        from hua.g1.anchor.episode import simulate
        from hua.g1.runtime import verify_episode
        from hua.g1.skydive_commands import build_action, parse_line

        requests = []

        class Local:
            def respond(self, request):
                requests.append(request)
                obs = json.loads(request.payload)["observation"]
                if len(requests) == 1:
                    return "invalid"
                if len(requests) == 2:
                    action = build_action(parse_line("F50")[0], obs, "sonic")
                else:
                    action = {"type": "finish", "state_version": obs["state_version"]}
                return json.dumps({"action": action, "progress": "Testing", "evidence": "RGB"})

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "test"
            summary = simulate(Local(), out, task="Move forward.", backend="sonic", limit=3)
            self.assertEqual(summary["controller"], "sonic")
            self.assertEqual(summary["rejected"], 1)
            self.assertEqual(requests[0].rgb, requests[1].rgb)
            self.assertNotIn("Anchor", requests[0].system)
            self.assertEqual(len(requests[0].rgb), 3)
            self.assertTrue(verify_episode(out)["diagnostics_only"])
            with np.load(out / "physics.npz") as data:
                n = len(data["ctrl"]) // 20
                self.assertEqual(data["sonic_encoder"].shape, (n, 1762))
                self.assertTrue(np.isfinite(data["raw"]).all())
                self.assertGreater(data["measured"][-1, 0, 0], 0.3)
                self.assertGreater(data["measured"][:, 0, 2].min(), 0.6)
            scene = json.loads((out / "scene.json").read_text())
            scene["sonic_files"]["model_encoder.onnx"] = "invalid"
            (out / "scene.json").write_text(json.dumps(scene))
            with self.assertRaisesRegex(ValueError, "SONIC checkpoint"):
                verify_episode(out)
