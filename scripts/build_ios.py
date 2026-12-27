"""Build the iPad app archive and IPA with the git tag in their file names."""

from __future__ import annotations

import argparse
import importlib.util
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SCHEME = "RhythmokiePad"
ARCH = "arm64"


def project_version(source: Path) -> str:
    """Resolve the current or nearest git tag using the shared build helper."""
    helper = source / ".rom_docker" / "artifacts.py"
    spec = importlib.util.spec_from_file_location("rhythmokie_build_artifacts", helper)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Missing version helper: {helper}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.project_version(source)


def artifact_stem(version: str) -> str:
    return f"Rhythmokie-iOS-{version}-{ARCH}"


def archive_path(output: Path, version: str) -> Path:
    return output / f"{artifact_stem(version)}.xcarchive"


def ipa_path(output: Path, version: str) -> Path:
    return output / f"{artifact_stem(version)}.ipa"


def build(
    source: Path,
    output: Path,
    *,
    version: str | None = None,
    method: str = "development",
    team_id: str = "",
    archive_only: bool = False,
) -> dict[str, Path]:
    if platform.system() != "Darwin":
        raise RuntimeError("Build this target on macOS with Xcode.")
    source = source.resolve()
    output = output.resolve()
    project = source / "apple" / "RhythmokiePad.xcodeproj"
    if not project.is_dir():
        raise RuntimeError(f"Missing Xcode project: {project}")
    resolved_version = version or project_version(source)
    output.mkdir(parents=True, exist_ok=True)
    archive = archive_path(output, resolved_version)
    command = [
        "xcodebuild",
        "-project",
        str(project),
        "-scheme",
        SCHEME,
        "-configuration",
        "Release",
        "-destination",
        "generic/platform=iOS",
        "-archivePath",
        str(archive),
    ]
    if team_id:
        command.append(f"DEVELOPMENT_TEAM={team_id}")
    command.append("archive")
    subprocess.run(command, check=True)
    result = {"archive": archive}
    if archive_only:
        return result
    with tempfile.TemporaryDirectory(prefix=".ios-export-", dir=output) as temporary:
        work = Path(temporary)
        options = work / "ExportOptions.plist"
        payload = {"method": method, "signingStyle": "automatic"}
        if team_id:
            payload["teamID"] = team_id
        with options.open("wb") as stream:
            plistlib.dump(payload, stream)
        export_dir = work / "export"
        export_dir.mkdir()
        subprocess.run(
            [
                "xcodebuild",
                "-exportArchive",
                "-archivePath",
                str(archive),
                "-exportPath",
                str(export_dir),
                "-exportOptionsPlist",
                str(options),
            ],
            check=True,
        )
        exported = sorted(export_dir.glob("*.ipa"))
        if not exported:
            raise RuntimeError("xcodebuild did not produce an IPA file.")
        target = ipa_path(output, resolved_version)
        staging = target.with_name(target.name + ".part")
        try:
            shutil.copyfile(exported[0], staging)
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)
    result["ipa"] = target
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--version", help="Override the git tag version")
    parser.add_argument(
        "--method",
        default="development",
        help="xcodebuild export method (default: development)",
    )
    parser.add_argument("--team-id", default="", help="Apple Developer Team ID")
    parser.add_argument(
        "--archive-only",
        action="store_true",
        help="Create the xcarchive without exporting an IPA",
    )
    args = parser.parse_args()
    source = args.source.resolve()
    output = (args.output or source / "build").resolve()
    try:
        paths = build(
            source,
            output,
            version=args.version,
            method=args.method,
            team_id=args.team_id,
            archive_only=args.archive_only,
        )
    except (RuntimeError, subprocess.CalledProcessError, OSError) as error:
        print(f"iOS build failed: {error}", file=sys.stderr)
        return 2
    for label, path in paths.items():
        print(f"{label.capitalize()}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
