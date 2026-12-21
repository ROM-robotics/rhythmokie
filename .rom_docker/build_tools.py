"""Download the AppImage tool/runtime once, while building the full Docker image."""

import argparse
import shutil
import time
import urllib.request
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError

TOOLS = {
    "appimagetool-x86_64.AppImage": (
        "https://github.com/AppImage/appimagetool/releases/latest/download/"
        "appimagetool-x86_64.AppImage"
    ),
    "runtime-x86_64": (
        "https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64"
    ),
}


def download(url: str, target: Path, attempts: int = 5) -> None:
    temporary = target.with_suffix(target.suffix + ".part")
    for attempt in range(1, attempts + 1):
        print(f"Downloading {target.name} (attempt {attempt}/{attempts})…", flush=True)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Rhythmokie-builder/0.1"})
            with (
                urllib.request.urlopen(request, timeout=120) as response,
                temporary.open("wb") as out,
            ):
                shutil.copyfileobj(response, out)
                length = getattr(response, "headers", {}).get("Content-Length")
                if length is not None and out.tell() != int(length):
                    raise IncompleteRead(b"", max(0, int(length) - out.tell()))
            with temporary.open("rb") as downloaded:
                if downloaded.read(4) != b"\x7fELF":
                    raise RuntimeError(
                        f"Downloaded build tool is not an ELF executable: {target.name}"
                    )
            temporary.chmod(0o755)
            temporary.replace(target)
            return
        except (URLError, OSError, IncompleteRead) as error:
            if isinstance(error, HTTPError) and error.code not in (408, 429, 500, 502, 503, 504):
                raise RuntimeError(
                    f"Cannot download {target.name}: HTTP {error.code} ({url})"
                ) from error
            if attempt == attempts:
                raise RuntimeError(
                    f"Cannot download {target.name} after {attempts} attempts: {error}. "
                    "Check the connection and rerun docker build; completed layers are cached."
                ) from error
            delay = min(2 ** (attempt - 1), 8)
            print(f"Download interrupted: {error}. Retrying in {delay}s…", flush=True)
        finally:
            temporary.unlink(missing_ok=True)
        time.sleep(delay)


def prepare(directory: Path, names: list[str] | None = None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in names if names is not None else TOOLS:
        download(TOOLS[name], directory / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("/opt/rhythmokie-assets/tools"))
    parser.add_argument("--tool", choices=TOOLS)
    args = parser.parse_args()
    prepare(args.output, [args.tool] if args.tool else None)
