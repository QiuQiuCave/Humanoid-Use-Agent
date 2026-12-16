"""Interactive wrist timing and shoulder clearance using only the empty robot fixture."""

import copy
import unittest
from importlib.util import find_spec

from hua.g1.skydive_commands import build_action, parse_line


@unittest.skipUnless(find_spec("mujoco") and find_spec("numpy"), "install the g1 extra")
class WristOperators(unittest.TestCase):
    def observation(self, arm):
        import mujoco as mj
        import numpy as np

        from hua.g1.arm import frame
        from hua.g1.motion import describe
        from hua.g1.skydive_wrist import _geometry

        model, addresses, pair = _geometry()
        d = mj.MjData(model)
        d.qpos[addresses[15:22]] = arm
        mj.mj_fwdPosition(model, d)
        tcp = np.linalg.inv(frame(d.body("pelvis"))) @ frame(d.site("left_tcp"))
        contact = any(set(model.geom_bodyid[c.geom]) == pair for c in d.contact)
        obs = {
            "state_version": 1,
            "grip": {"left": 0},
            "joints_rad": d.qpos[addresses].tolist(),
            "tcp": describe(tcp),
        }
        return obs, contact

    def test_preflight_blocks_inward_sweep_and_grip_but_allows_escape(self):
        for roll, touching in ((-0.11, False), (-0.19, True)):
            with self.subTest(roll=roll):
                obs, contact = self.observation([-0.91, roll, -0.03, -0.05, 0.11, 1.17, 0.42])
                self.assertEqual(contact, touching)
                original = copy.deepcopy(obs)
                with self.assertRaisesRegex(ValueError, "shoulder"):
                    build_action(parse_line("L 0 -3 0 C")[0], obs, "motion")
                away = build_action(parse_line("L 0 2 0")[0], obs, "motion")
                y = away["actions"][0]["xyz_m"][1]
                self.assertAlmostEqual(y, obs["tcp"]["xyz_m"][1] + 0.02)
                self.assertEqual(away["actions"][0]["grip"], 0)
                self.assertEqual(obs, original)

    def test_elbow_rate_extends_time_without_changing_target(self):
        obs, contact = self.observation([0.19, 0.20, 0, 0.60, 0, 0, 0])
        self.assertFalse(contact)
        move, hold = build_action(parse_line("L 0 0 -2 C")[0], obs, "motion")["actions"]
        self.assertGreater(move["duration_s"], 0.2)
        self.assertAlmostEqual(move["xyz_m"][2], obs["tcp"]["xyz_m"][2] - 0.02)
        self.assertEqual(hold, {**move, "grip": 1, "duration_s": 1.7})
        self.assertEqual(move["grip"], 0)

    def test_speed_limited_motion_still_goes_to_native_gate(self):
        obs, _ = self.observation([0.19, 0.20, 0, 0.60, 0, 0, 0])
        move, hold = build_action(parse_line("L 120 0 0 C")[0], obs, "motion")["actions"]
        self.assertEqual(move["duration_s"], 5.0)
        self.assertAlmostEqual(move["xyz_m"][0], obs["tcp"]["xyz_m"][0] + 1.2)
        self.assertEqual((move["grip"], hold["grip"]), (0, 1))
