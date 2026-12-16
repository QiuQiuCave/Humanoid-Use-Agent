"""Motion operator yaw compensation has no dependency on a scene or renderer."""

import math
import unittest

from hua.g1.skydive_commands import build_action, parse_line
from hua.g1.skydive_turn import turn_radians


class MotionTurns(unittest.TestCase):
    def test_invalid_requests_are_not_clamped_into_valid_turns(self):
        for angle in (0, 90.1, -91, math.inf, -math.inf, math.nan, 5e-324):
            with self.subTest(angle=angle), self.assertRaises(ValueError):
                turn_radians(angle)

    def test_direction_monotonicity_and_bounds(self):
        for direction in (1, -1):
            previous = 0
            for i in range(1, 9001):
                angle = i / 100
                native = direction * math.degrees(turn_radians(direction * angle))
                self.assertGreater(native, 0)
                self.assertLessEqual(native, 90)
                self.assertLessEqual(abs(native - angle), 3.25 + 1e-12)
                self.assertGreaterEqual(native, previous)
                self.assertLessEqual(native - previous, 0.0275 + 1e-12)
                previous = native
        self.assertEqual(turn_radians(-90), -math.pi / 2)

    def test_both_directions_boost_small_turns_and_correct_leftward_bias_at_speed(self):
        for angle in (0.1, 1, 2.5, 5):
            self.assertGreater(turn_radians(angle), math.radians(angle))
            self.assertLess(turn_radians(-angle), math.radians(-angle))
        for angle in (13, -13, 24, -31.5, 75, -86):
            self.assertLess(turn_radians(angle), math.radians(angle))

    def test_one_native_turn_keeps_operator_target(self):
        (command,) = parse_line("T -7.3")
        actual = build_action(command, {"state_version": 42}, "motion")
        self.assertEqual(command.args, (-7.3,))
        self.assertEqual(
            actual,
            {
                "state_version": 42,
                "frame": "base_at_obs",
                "type": "turn",
                "yaw_rad": turn_radians(-7.3),
            },
        )
