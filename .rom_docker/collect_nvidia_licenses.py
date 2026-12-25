"""Copy NVIDIA CUDA wheel license files into a frozen application resource folder."""

import argparse
import importlib.metadata
import shutil
from pathlib import Path


def collect(output: Path) -> int:
    output.mkdir(parents=True, exist_ok=True)
    copied = 0
    distributions = sorted(
        (
            distribution
            for distribution in importlib.metadata.distributions()
            if (distribution.metadata.get("Name") or "").lower().startswith("nvidia-")
        ),
        key=lambda distribution: distribution.metadata.get("Name", "").lower(),
    )
    if not distributions:
        raise RuntimeError("No NVIDIA CUDA runtime wheel distributions were installed.")
    for distribution in distributions:
        package = distribution.metadata.get("Name", "nvidia-runtime")
        version = distribution.version
        prefix = f"{package}-{version}".replace("/", "_")
        for item in distribution.files or ():
            relative = Path(str(item))
            if "licenses" not in {part.lower() for part in relative.parts}:
                continue
            source = Path(distribution.locate_file(item))
            if not source.is_file():
                continue
            target = output / prefix / relative.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied += 1
    if not copied:
        raise RuntimeError("NVIDIA CUDA wheels did not include discoverable license files.")
    return copied


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(f"Copied {collect(args.output)} NVIDIA CUDA license files to {args.output}")
