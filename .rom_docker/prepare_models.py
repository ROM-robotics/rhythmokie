"""Download and verify the UVR model bundle during the builder image build."""

import argparse
import json
from pathlib import Path


def prepare(source: Path, models: Path) -> None:
    from prepare_uvr_assets import prepare as prepare_uvr

    destination = models / "uvr"
    prepare_uvr(source, destination)
    catalog = json.loads(
        (source / "src/rhythmokie/resources/uvr_models.json").read_text(encoding="utf-8")
    )
    (models / "catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--models", type=Path, default=Path("/downloads/models"))
    args = parser.parse_args()
    prepare(args.source, args.models)
