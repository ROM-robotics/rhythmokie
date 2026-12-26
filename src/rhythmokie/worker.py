"""One isolated processing job; stdout is a newline-delimited JSON protocol."""

import argparse
import contextlib
import json
import os
import sys
import traceback
from pathlib import Path

from rhythmokie import support


def main() -> int:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", type=Path)
    source.add_argument("--library", type=Path)
    source.add_argument("--lyrics-url")
    parser.add_argument("--song")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--action")
    parser.add_argument("--model")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if args.library and not args.song:
        parser.error("--library requires --song")
    if args.source and not (args.output and args.cache and args.action):
        parser.error("--source requires --output, --cache and --action")
    if sys.platform == "linux" and os.getpgrp() != os.getpid():
        # A launcher may already have assigned this worker its own process group.
        # setsid() rejects group leaders; their existing group is safe to cancel.
        os.setsid()
    protocol = sys.stdout
    support.activate_worker_pack()

    def emit(event: str, **payload) -> None:
        protocol.write(json.dumps({"event": event, **payload}, ensure_ascii=True) + "\n")
        protocol.flush()

    try:
        # Third-party output belongs on stderr, never mixed into the protocol.
        with contextlib.redirect_stdout(sys.stderr):

            from rhythmokie.engine.progress import Progress

            def emit_progress(message, percent):
                emit("progress", message=message, percent=percent)

            report = Progress(emit_progress)

            if args.lyrics_url:
                from rhythmokie.engine.song_links import fetch_song_sheet

                result = {"lyrics": fetch_song_sheet(args.lyrics_url)}
            elif args.library:
                from rhythmokie.engine.prepare import prepare_song

                result = prepare_song(args.library, args.song, report)
            else:
                from rhythmokie.engine.model_ids import DEFAULT_MODEL
                from rhythmokie.engine.pipeline import run

                result = run(
                    args.source,
                    args.output,
                    args.cache,
                    args.action,
                    args.model or DEFAULT_MODEL,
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
