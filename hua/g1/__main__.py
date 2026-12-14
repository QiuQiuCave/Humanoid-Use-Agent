"""One explicitly selected provider or the offline G1M04EN demonstration."""

import argparse
import importlib
import json
from pathlib import Path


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
    sub.add_parser("check", help="verify model, mesh and checkpoint hashes")
    demo = sub.add_parser("demo", help="simulate G1M04EN using archived model replies")
    live = sub.add_parser("run", help="run a user-selected provider in the same room")
    for cmd in (demo, live):
        cmd.add_argument("--output", type=Path, required=True, help="new episode directory")
        cmd.add_argument("--video", action="store_true", help="also render replay.mp4")
    live.add_argument("--provider", required=True, help="Python module:factory")
    live.add_argument("--limit", type=int, required=True, help="maximum calls to respond()")
    live.add_argument("--task", required=True)
    live.add_argument("--seed", type=int, default=1659343387)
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
    from .assets import verify_assets

    try:
        verify_assets()
        if args.mode == "check":
            print("Stable-1000 and G1 assets verified")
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
        from .runtime import demo as replay_demo
        from .runtime import simulate

        if args.mode == "demo":
            result = replay_demo(args.output)
        else:
            result = simulate(
                factory(args.provider),
                args.output,
                task=args.task,
                limit=args.limit,
                seed=args.seed,
            )
        print(json.dumps(result, indent=2), flush=True)
        if args.video:
            from .video import render

            render(args.output, args.output / "replay.mp4")
    except (OSError, ValueError, ModuleNotFoundError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
