"""Download and verify the redistribution-cleared UVR model subset."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def _digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def download(url: str, target: Path, expected: str) -> None:
    if target.is_file() and _digest(target) == expected:
        print(f"Using verified UVR model: {target.name}", flush=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    request = Request(url, headers={"User-Agent": "Rhythmokie-UVR-model-cache/1"})
    for attempt in range(1, 4):
        partial.unlink(missing_ok=True)
        try:
            with urlopen(request, timeout=120) as response, partial.open("wb") as stream:
                while block := response.read(1024 * 1024):
                    stream.write(block)
            if _digest(partial) != expected:
                raise RuntimeError(f"SHA-256 mismatch for UVR asset {target.name}")
            partial.replace(target)
            return
        except HTTPError as error:
            partial.unlink(missing_ok=True)
            if error.code < 500 or attempt == 3:
                raise
        except (OSError, RuntimeError):
            partial.unlink(missing_ok=True)
            if attempt == 3:
                raise
        time.sleep(attempt * 2)


def prepare(source: Path, destination: Path) -> None:
    catalog = json.loads(
        (source / "src/rhythmokie/resources/uvr_models.json").read_text(encoding="utf-8")
    )
    model_dir = destination / "MDX_Net_Models"
    base_url = f"https://huggingface.co/{catalog['repository']}/resolve/{catalog['revision']}/"
    print(
        f"Preparing UVR6 XLANCE MSR models ({catalog['license']})…",
        flush=True,
    )
    for model in catalog["models"]:
        download(
            base_url + model["source_file"],
            model_dir / model["file"],
            model["sha256"],
        )
    download(
        catalog["license_url"].replace("/blob/", "/resolve/"),
        destination / "XLANCE-MSR-LICENSE.txt",
        catalog["license_sha256"],
    )
    uvr_raw = (
        f"https://raw.githubusercontent.com/{catalog['uvr_repository']}/{catalog['uvr_revision']}/"
    )
    for source_name, target_name, key in (
        ("LICENSE", "UVR6-LICENSE.txt", "uvr_license_sha256"),
        ("THIRD_PARTY_NOTICES.md", "UVR6-THIRD-PARTY-NOTICES.md", "uvr_notices_sha256"),
    ):
        download(uvr_raw + source_name, destination / target_name, catalog[key])
    (destination / "model-catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.source, args.destination)
