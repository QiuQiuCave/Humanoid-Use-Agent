"""Validate HUA-5P routing without a model, simulator, or tracker installation."""

import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import MagicMock, patch

from hua.g1.__main__ import main


def invoke(*args, **modules):
    output = StringIO()
    with (
        patch.dict(os.environ),
        patch.object(sys, "argv", ["hua.g1", *args]),
        patch.dict(sys.modules, {f"hua.g1.{k}": v for k, v in modules.items()}),
        patch("hua.g1.assets.verify_assets"),
        patch("importlib.util.find_spec", return_value=object()),
        redirect_stdout(output),
    ):
        main()
    return output.getvalue()


class SonicCLITests(unittest.TestCase):
    def test_check_uses_selected_tracker(self):
        kitchen, sonic = MagicMock(), MagicMock()
        output = invoke(
            "check", "--controller", "HUA-5P", "--backend", "SONIC", kitchen=kitchen, sonic=sonic
        )
        sonic.check.assert_called_once_with(kitchen.kitchen.return_value)
        self.assertIn("HUA-5P · SONIC", output)

    def test_conflicts_rejected_before_opening_a_provider(self):
        for flags in (
            ("--controller", "motion"),
            ("--controller", "hua-motion"),
            ("--controller", "anchor"),
            ("--scene", "shelf"),
        ):
            with (
                self.subTest(flags=flags),
                patch("hua.g1.__main__.factory") as provider,
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                invoke("run", "--viewer", "--backend", "sonic", *flags)
            self.assertEqual(error.exception.code, 2)
            provider.assert_not_called()

    def test_replay_and_provider_share_the_same_execution_backend(self):
        episode = MagicMock()
        episode.demo.return_value = episode.simulate.return_value = {}
        modules = {"anchor.episode": episode}
        with patch("hua.g1.__main__.factory") as factory:
            result = invoke("demo", "--backend", "sonic", **modules)
            self.assertIn("recorded with Anchor 1", result)
            factory.assert_not_called()
            self.assertEqual(episode.demo.call_args.kwargs["backend"], "sonic")
            invoke(
                "run", "--backend", "sonic", "--provider", "test:Fake", "--limit", "3", **modules
            )
        factory.assert_called_once_with("test:Fake")
        self.assertIs(episode.simulate.call_args.args[0], factory.return_value)
        self.assertEqual(episode.simulate.call_args.kwargs["backend"], "sonic")
        self.assertEqual(episode.simulate.call_args.kwargs["limit"], 3)

    def test_console_and_offline_chat_route_to_sonic(self):
        console, dialogue, body = MagicMock(), MagicMock(), MagicMock()
        invoke("skydive", "--controller", "hua-5p", "--backend", "sonic", skydive=console)
        self.assertEqual(console.serve.call_args.args[0].controller, "sonic")
        dialogue.converse.return_value = {}
        with patch("hua.g1.__main__.factory", side_effect=AssertionError("unexpected provider")):
            result = invoke(
                "chat",
                "--backend",
                "sonic",
                "--replay",
                dialogue=dialogue,
                offline_chat=MagicMock(),
                **{"anchor.body": body},
            )
        self.assertIn("recorded with Anchor 1", result)
        dialogue.converse.call_args.kwargs["open_body"]("viewer", "session")
        body.open_body.assert_called_once_with("viewer", "session", backend="sonic")
