"""Reproduce the kitchen demo or connect a model to the same G1 simulation."""

import argparse
import importlib
import json
import os
from datetime import datetime
from functools import partial
from pathlib import Path
from secrets import token_hex

from .live import LiveViewer, add_viewer_options, configure_renderer

_TRACKERS = ("anchor", "sonic")


def _controller(parser, interface, backend):
    """Map public names and legacy selectors to the stored execution ID."""
    if backend is not None:
        if interface in ("motion", "hua-motion"):
            parser.error("--backend selects a tracker for --controller hua-5p only")
        if interface == "anchor" and backend != "anchor":
            parser.error(
                "--controller anchor selects Anchor 1. Use --controller hua-5p --backend sonic"
            )
        return backend
    return "anchor" if interface in ("hua-5p", "anchor") else "motion"


def factory(path):
    module, sep, name = path.partition(":")
    if not sep or not module or not name:
        raise ValueError("provider must have the form module:factory")
    provider = getattr(importlib.import_module(module), name)()
    if not callable(getattr(provider, "respond", None)):
        raise TypeError("provider requires respond(request)")
    return provider


def main():
    parser = argparse.ArgumentParser(prog="python -m hua.g1")
    sub = parser.add_subparsers(dest="mode", required=True)
    assets = sub.add_parser("check", help="check the G1 assets, checkpoint and kitchen")
    demo = sub.add_parser("demo", help="run offline with archived model decisions")
    live = sub.add_parser("run", help="run a user-selected provider in the same room")
    chat = sub.add_parser("chat", help="give G1 successive tasks from the live browser")
    console = sub.add_parser(
        "skydive", help="control G1 directly from the browser, without a provider"
    )
    add_viewer_options(console, always_on=True, default_port=0)
    console.add_argument(
        "--operator",
        choices=("human", "automation", "skydive"),
        default="human",
        help="record who operates the keyboard (metadata only)",
    )
    console.add_argument("--task", help="display and log a custom English instruction")
    console.add_argument("--output", type=Path, help="new session directory")
    console.add_argument("--no-sequences", action="store_true", help="only allow single commands")
    console.add_argument(
        "--spectator",
        nargs="?",
        type=int,
        const=2,
        metavar="SCREEN",
        help="open a read-only front follow view (Mac display number, default 2)",
    )
    for command in (assets, demo, live, chat, console):
        command.add_argument(
            "--controller",
            type=str.lower,
            choices=("hua-motion", "hua-5p", "motion", "anchor"),
            help="HUA-Motion (default) or HUA-5P",
        )
        command.add_argument(
            "--backend",
            type=str.lower,
            choices=_TRACKERS,
            help="HUA-5P tracker (default: anchor). Implies --controller hua-5p",
        )
    add_viewer_options(chat)
    chat.set_defaults(viewer=True)
    source = chat.add_mutually_exclusive_group()
    source.add_argument("--provider", default="hua.chat:Chat", help="Python module:factory")
    source.add_argument(
        "--astra",
        action="store_const",
        const="hua.astra:Astra",
        dest="provider",
        help="use GPT-6.3 Astra through Codex CLI (online, requires --limit)",
    )
    source.add_argument(
        "--replay",
        action="store_true",
        help="offline S1-A-T5 chat: pick up the red can, then put it on the upper shelf",
    )
    chat.add_argument(
        "--limit", type=int, help="total requests across tasks and scene resets (default 40)"
    )
    chat.add_argument("--output", type=Path, help="new session directory")
    for cmd in (demo, live):
        cmd.add_argument(
            "--scene",
            choices=("kitchen", "shelf"),
            default="kitchen",
            help="S1-A-T5 kitchen (default) or original G1M04EN shelf",
        )
        add_viewer_options(cmd)
        cmd.add_argument("--output", type=Path, help="new directory (default: unique under runs/)")
        cmd.add_argument("--video", action="store_true", help="also render replay.mp4")
    live.add_argument("--provider", help="Python module:factory (viewer default: hua.chat:Chat)")
    live.add_argument("--limit", type=int, help="maximum provider requests (viewer default: 40)")
    live.add_argument("--task", help="override the original English instruction")
    live.add_argument("--seed", type=int, help="scene seed (kitchen is fixed at 1401)")
    check = sub.add_parser("verify", help="repeat protocol and torque checks for a saved run")
    check.add_argument("folder", type=Path)
    film = sub.add_parser("video", help="render a saved run with FFmpeg")
    film.add_argument("folder", type=Path)
    film.add_argument("--view", choices=["follow", "hand"], default="follow")
    film.add_argument("--output", type=Path, required=True)
    report = sub.add_parser("report", help="build a standalone two-angle HTML replay")
    report.add_argument("folder", type=Path)
    report.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    five_point = False
    if hasattr(args, "controller"):
        args.controller = _controller(parser, args.controller, args.backend)
        five_point = args.controller in _TRACKERS
        if five_point and getattr(args, "scene", "kitchen") != "kitchen":
            parser.error("Use --scene kitchen for HUA-5P")
    if args.mode == "skydive" and args.spectator is not None and args.spectator < 1:
        parser.error("--spectator requires a positive display number")
    if args.mode in ("chat", "run"):
        if args.provider == "hua.astra:Astra" and args.limit is None:
            parser.error("Astra requires --limit with the authorized request count")
        if args.limit is not None and args.limit < 1:
            parser.error("--limit must be positive")
    configure_renderer(args)
    if args.mode in ("demo", "skydive") or getattr(args, "replay", False):
        # Match the recording's IK solve before NumPy loads. Respect explicit overrides.
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    from .assets import verify_assets

    try:
        verify_assets()
        if five_point:
            from importlib.util import find_spec

            if find_spec("scipy") is None:
                parser.error(f"HUA-5P needs SciPy. Run pip install '.[g1,{args.controller}]'")
            if args.controller == "sonic" and (
                args.mode == "demo" or getattr(args, "replay", False)
            ):
                print(
                    "HUA-5P cross-backend replay: applying actions recorded with Anchor 1 "
                    "to SONIC. The physical outcome may differ.",
                    flush=True,
                )
        if args.mode == "check":
            from .kitchen import kitchen

            model = kitchen()
            if args.controller == "sonic":
                from .sonic import check as check_sonic

                check_sonic(model)
                print("HUA-5P · SONIC CPU ready at 50 Hz. G1 kitchen compiled.")
            elif args.controller == "anchor":
                from tempfile import TemporaryDirectory

                from .anchor import five_point
                from .anchor.assets import root
                from .anchor.bridge import open_anchor

                with TemporaryDirectory() as tmp, open_anchor(root(), Path(tmp) / "check.log"):
                    print(
                        f"HUA-5P · Anchor 1 CPU ready at {five_point.HZ} Hz. G1 kitchen compiled."
                    )
            else:
                print("HUA-Motion · Stable-1000 and G1 assets verified. S1-A-T5 kitchen compiled.")
            return
        if args.mode == "video":
            from .video import render

            render(args.folder, args.output, view=args.view)
            return
        if args.mode == "report":
            from ..viewer import render_simulation

            if args.output.suffix.lower() != ".html" or args.output.exists():
                parser.error("choose a new .html file")
            page = render_simulation(args.folder)
            args.output.write_text(page, encoding="utf-8")
            print(f"Saved {args.output}")
            return
        if args.mode == "verify":
            from .runtime import verify_episode

            print(json.dumps(verify_episode(args.folder), indent=2))
            return
        if args.mode == "skydive":
            from .skydive import serve

            serve(args)
            return
        if args.output is None:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            args.output = Path("runs") / f"{stamp}-{args.mode}-{token_hex(3)}"
        if args.mode == "chat":
            from .dialogue import ChatViewer, converse

            if five_point:
                from .anchor.body import open_body as five_point_body

                open_body = partial(five_point_body, backend=args.controller)
            else:
                from .dialogue_body import open_body

            limit = 40 if args.limit is None else args.limit
            if args.replay:
                from .offline_chat import KitchenReplay

                provider = KitchenReplay()
            else:
                provider = factory(args.provider)
            print(f"Session directory: {args.output}", flush=True)
            with ChatViewer(args) as viewer:
                result = converse(viewer, provider, args.output, limit=limit, open_body=open_body)
            print(json.dumps(result, indent=2))
            return
        if five_point:
            from .anchor.episode import demo as replay_demo
            from .anchor.episode import simulate
        else:
            from .runtime import demo as replay_demo
            from .runtime import simulate

        options = {"backend": args.controller} if five_point else {}
        if args.mode == "run":
            if not args.viewer and (args.provider is None or args.limit is None):
                parser.error("run requires --provider and --limit without --viewer")
            provider = factory(args.provider or "hua.chat:Chat")
        print(f"Episode directory: {args.output}", flush=True)
        with LiveViewer(args) as viewer:
            if args.mode == "demo":
                result = replay_demo(args.output, scene=args.scene, viewer=viewer, **options)
            else:
                result = simulate(
                    provider,
                    args.output,
                    scene=args.scene,
                    task=args.task,
                    limit=40 if args.limit is None else args.limit,
                    seed=args.seed,
                    viewer=viewer,
                    **options,
                )
            if viewer:
                viewer.finish(result)
        print(json.dumps(result, indent=2), flush=True)
        if args.video:
            from .video import render

            render(args.output, args.output / "replay.mp4")
            print(f"Saved {args.output / 'replay.mp4'}")
    except (OSError, ValueError, ModuleNotFoundError) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        parser.exit(130, "Stopped.\n")


if __name__ == "__main__":
    main()
