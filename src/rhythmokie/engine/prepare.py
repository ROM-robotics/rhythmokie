from pathlib import Path
from typing import Callable

from rhythmokie.engine.pipeline import run
from rhythmokie.engine.youtube import download_audio
from rhythmokie.library import Library


def prepare_song(root: Path, song_id: str, report: Callable[[str], None]) -> dict:
    library = Library(root)
    song = library.get(song_id)
    if song["status"] == "ready":
        result = library.ready_result(song_id)
        if result.get("practice_ready"):
            return result
    directory = library.root / "songs" / song_id
    directory.mkdir(parents=True, exist_ok=True)
    try:
        source = library.path(song["source"]) if song["source"] else None
        if source is None or not source.is_file():
            library.update(song_id, status="downloading", error="")
            source, title = download_audio(song["url"], directory, report)
            library.update(song_id, title=title, source=library.relative(source))
        library.update(song_id, status="separating", error="")

        stage = "separating"

        def progress(message):
            nonlocal stage
            next_stage = stage
            if message.startswith("Estimating key"):
                next_stage = "analyzing"
            if next_stage != stage:
                stage = next_stage
                library.update(song_id, status=stage)
            report(message)

        result = run(
            source,
            directory,
            library.root / ".stems",
            "practice",
            model=song["model"],
            device=song["device"],
            report=progress,
        )
        library.update(
            song_id,
            status="ready",
            error="",
            audio=library.relative(Path(result["audio"])),
            metadata=library.relative(Path(result["metadata"])),
        )
        return library.ready_result(song_id)
    except Exception as error:
        library.update(song_id, status="failed", error=str(error))
        raise
