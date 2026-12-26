import shutil
from pathlib import Path
from typing import Callable

from rhythmokie.engine.pipeline import run
from rhythmokie.engine.progress import HookedProgress, progress_scoped, progress_update
from rhythmokie.engine.youtube import download_audio
from rhythmokie.library import Library


def _flatten_song_folder(result: dict, directory: Path) -> dict:
    """Move the pipeline's job export directly into the song's title folder."""
    job_folder = Path(result.get("folder", ""))
    if job_folder.resolve() == directory.resolve() or not job_folder.is_dir():
        return result
    for item in list(job_folder.iterdir()):
        target = directory / item.name
        if target.exists():
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
        item.replace(target)
    job_folder.rmdir()
    result["audio"] = str(directory / Path(result["audio"]).name)
    result["metadata"] = str(directory / Path(result["metadata"]).name)
    result["folder"] = str(directory)
    if result.get("tracks"):
        result["tracks"] = {
            name: str(directory / Path(path).name) for name, path in result["tracks"].items()
        }
    if result.get("stems"):
        result["stems"] = {
            name: str(directory / Path(path).name) for name, path in result["stems"].items()
        }
    if result.get("lyrics_path"):
        result["lyrics_path"] = str(directory / Path(result["lyrics_path"]).name)
    if result.get("lyrics_override_path"):
        result["lyrics_override_path"] = str(directory / "user_lyrics.json")
    return result


def prepare_song(root: Path, song_id: str, report: Callable[[str], None]) -> dict:
    library = Library(root)
    song = library.get(song_id)
    if song["status"] == "ready":
        result = library.ready_result(song_id)
        if result.get("practice_ready"):
            return result
    directory = library.song_directory(song_id)
    directory.mkdir(parents=True, exist_ok=True)
    try:
        source = library.path(song["source"]) if song["source"] else None
        pipeline_start = 0.0
        if source is None or not source.is_file():
            library.update(song_id, status="downloading", error="")
            source, title = download_audio(
                song["url"], directory, progress_scoped(report, 0, 15)
            )
            pipeline_start = 15.0
            library.update(song_id, title=title, source=library.relative(source))
            if not song.get("folder") and title and title != song["url"]:
                directory = library.assign_title_folder(song_id, title)
                source = library.path(library.get(song_id)["source"])
        elif not song.get("folder") and song.get("title") and song["title"] != song["url"]:
            directory = library.assign_title_folder(song_id, song["title"])
            source = library.path(library.get(song_id)["source"])
        library.update(song_id, status="separating", error="")
        progress_update(report, pipeline_start, "Starting audio separation…")

        stage = "separating"

        def advance_stage(message):
            nonlocal stage
            next_stage = stage
            if message.startswith("Estimating key"):
                next_stage = "analyzing"
            if next_stage != stage:
                stage = next_stage
                library.update(song_id, status=stage)

        pipeline_report = progress_scoped(report, pipeline_start, 100)

        result = run(
            source,
            directory,
            library.root / ".stems",
            "practice",
            model=song["model"],
            device=song["device"],
            report=HookedProgress(pipeline_report, advance_stage),
        )
        result = _flatten_song_folder(result, directory)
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
