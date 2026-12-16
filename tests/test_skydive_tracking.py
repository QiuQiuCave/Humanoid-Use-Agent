"""Motion command shaping and measured operator receipts."""

import os
import unittest
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import Mock


@unittest.skipUnless(find_spec("mujoco") and find_spec("numpy"), "install the g1 extra")
class Tracking(unittest.TestCase):
    def test_short_move_preserves_frame_duration_and_limits(self):
        import numpy as np

        from hua.g1.skydive_walk import short_move

        base = np.eye(4)
        base[:2, :2] = [[0, -1], [1, 0]]
        base[:2, 3] = [1.2, -0.2]
        history = []
        robot = SimpleNamespace(base=base.copy, tick=history.append)
        for desired in ([0.2, 0, 0], [0, 0, 0.1], [0, 0, 0]):
            self.assertFalse(short_move(robot, base, np.array(desired)))
        self.assertFalse(history)
        for x, y in ((0.02, 0), (0, -0.08), (-0.09, 0.12), (1e-10, -1e-10)):
            history.clear()
            target = np.array([x, y, 0])
            self.assertTrue(short_move(robot, base, target))
            self.assertEqual(len(history), 150)
            self.assertTrue(np.isfinite(history).all())
            self.assertLessEqual(np.abs(history).max(), 0.25)
            self.assertGreater(history[0] @ target, 0)
            self.assertAlmostEqual(history[0][0] * y, history[0][1] * x)
            np.testing.assert_array_equal(history[-55:], np.zeros((55, 3)))
        self.assertLess(np.abs(history).max(), 1e-6)

    def test_motion_feedback_does_not_confuse_finished_with_reached(self):
        from hua.g1.skydive_commands import parse_line
        from hua.g1.skydive_telemetry import feedback

        for text, end, failed in (
            ("A 0.2 0", [0, 0, 0], True),
            ("A 2 0", [-0.1, 0, 0], True),
            ("A 2 0", [0.2, 0.1, 0], True),
            ("F10", [9.8, 0.1, 0], False),
            ("T5", [0, 0, 2.5], True),
            ("T5", [0, 0, 5.2], False),
        ):
            with self.subTest(text=text, end=end):
                _, issue, _ = feedback(
                    parse_line(text)[0], {}, {"base": [0, 0, 0]}, {"base": end}, {}
                )
                self.assertEqual(bool(issue), failed)

    def test_wrist_reversal_suppresses_grip_and_reports_only_actual_prefix(self):
        import numpy as np

        from hua.g1.skydive_commands import parse_line
        from hua.g1.skydive_session import World
        from hua.g1.skydive_telemetry import feedback

        console = SimpleNamespace(args=SimpleNamespace(controller="motion", task="test"))
        console.continue_sequence = Mock(return_value=True)
        world = World(console, None)
        start, target, actual = np.eye(4), np.eye(4), np.eye(4)
        target[1, 3], actual[1, 3] = -0.03, 0.012
        self.assertFalse(world.allow_tail(start, target, actual))
        self.assertFalse(world.allow_tail(start, target, start))
        console.continue_sequence.assert_not_called()
        self.assertTrue(world.allow_tail(start, target, target))
        console.continue_sequence.assert_called_once()
        row = {
            "actual": {"xyz_m": actual[:3, 3].tolist()},
            "duration_s": 0.4,
            "error_mm": 42.0,
            "error_deg": 0.1,
        }
        count, issue, values = feedback(
            parse_line("L 0 -3 0 C")[0],
            {"type": "motion", "actions": [{}, {}]},
            {"left": {"xyz": [0, 0, 0]}},
            {},
            {"previous": [row]},
        )
        self.assertEqual(count, 1)
        self.assertIn("opposite", issue)
        self.assertIn("1/2", issue)
        self.assertIn("+1.20", values["delta"])

    @unittest.skipUnless(os.getenv("HUA_TEST_G1") == "1", "set HUA_TEST_G1=1 for MuJoCo")
    def test_five_small_steps_and_sideways_adjustment_with_native_actor(self):
        import numpy as np

        from hua.g1.assets import POLICY_REL, verify_assets
        from hua.g1.kitchen import kitchen
        from hua.g1.plant import StandingPlant, heading
        from hua.g1.skydive_walk import short_move
        from hua.g1.squat import SquatMobile, SquatPolicy

        policy = SquatPolicy(verify_assets() / POLICY_REL)
        plant = StandingPlant(kitchen(), policy.initial)
        robot = SquatMobile(policy, plant.sensors, plant.transition)
        self.assertIsNone(robot.operator_move)
        robot.operator_move = short_move
        for _ in range(90):
            robot.tick(np.zeros(3))
        for target in (np.array([0.02, 0, 0]), np.array([0, -0.02, 0])):
            start = robot.base()
            for _ in range(5):
                robot.move(robot.base(), target)
            delta = heading(start).T @ (robot.base()[:2, 3] - start[:2, 3])
            self.assertLess(np.linalg.norm(delta - 5 * target[:2]), 0.03)
