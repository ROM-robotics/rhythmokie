"""One isolated processing job; stdout is a newline-delimited JSON protocol."""

import argparse
import contextlib
import json
import os
import sys
import traceback
from pathlib import Path


def main() -> int:
    if sys.platform == "linux":
        os.setsid()
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", type=Path)
    source.add_argument("--library", type=Path)
    parser.add_argument("--song")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--action")
    parser.add_argument("--model", default="htdemucs")
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    if args.library and not args.song:
        parser.error("--library requires --song")
    if args.source and not (args.output and args.cache and args.action):
        parser.error("--source requires --output, --cache and --action")
    protocol = sys.stdout

    def emit(event: str, **payload) -> None:
        protocol.write(json.dumps({"event": event, **payload}, ensure_ascii=True) + "\n")
        protocol.flush()

    try:
        # Third-party output belongs on stderr, never mixed into the protocol.
        with contextlib.redirect_stdout(sys.stderr):

            def report(message):
                emit("progress", message=message)

            if args.library:
                from rhythmokie.engine.prepare import prepare_song

                result = prepare_song(args.library, args.song, report)
            else:
                from rhythmokie.engine.pipeline import run

                result = run(
                    args.source,
                    args.output,
                    args.cache,
                    args.action,
                    args.model,
                    args.device,
                    report=report,
                )
        emit("result", result=result)
        return 0
    except Exception as error:
        traceback.print_exc(file=sys.stderr)
        emit("error", message=str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
