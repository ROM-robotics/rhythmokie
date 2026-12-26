"""Use UVR6's verified, MIT-licensed XLANCE MSR models for instrument stems."""

import hashlib
import json
import os
import shutil
from contextlib import redirect_stdout
from pathlib import Path
from urllib.request import Request, urlopen

from rhythmokie import __file__ as package_file
from rhythmokie.engine.progress import progress_update

MODEL_ID = "xlance-msr"
LICENSE_NAME = "MIT"


def _catalog() -> dict:
    path = Path(package_file).parent / "resources" / "uvr_models.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def _user_models_dir() -> Path:
    override = os.environ.get("RHYTHMOKIE_UVR_MODELS")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        return root / "Rhythmokie" / "models" / "uvr"
    root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return root / "rhythmokie" / "models" / "uvr"


def _select_device(device: str, report) -> str:
    """XLANCE MSR models always require CUDA; CPU is never a fallback."""
    if device not in ("auto", "cpu", "cuda"):
        raise ValueError("Unsupported device.")
    if device == "cpu":
        report("XLANCE MSR requires NVIDIA CUDA GPU; ignoring CPU selection.")
    try:
        import torch
    except ImportError as error:
        raise RuntimeError(
            "XLANCE MSR requires PyTorch with CUDA support. "
            "Use Spleeter 2stems for CPU-only computers."
        ) from error
    if not torch.cuda.is_available():
        raise RuntimeError(
            "XLANCE MSR requires an NVIDIA CUDA GPU, but CUDA is unavailable. "
            "Choose Spleeter 2stems for CPU-only computers."
        )
    report(f"Using NVIDIA CUDA GPU: {torch.cuda.get_device_name(0)}")
    return "cuda"


def _is_complete(model_root: Path, catalog: dict) -> bool:
    model_dir = model_root / "MDX_Net_Models"
    if not all(
        (model_dir / item["file"]).is_file()
        and (model_dir / item["file"]).stat().st_size == item["size"]
        for item in catalog["models"]
    ):
        return False
    for name, key in (
        ("XLANCE-MSR-LICENSE.txt", "license_sha256"),
        ("UVR6-LICENSE.txt", "uvr_license_sha256"),
        ("UVR6-THIRD-PARTY-NOTICES.md", "uvr_notices_sha256"),
    ):
        path = model_root / name
        if not path.is_file() or _digest(path) != catalog[key]:
            return False
    return True


def models_dir() -> Path:
    """Find bundled weights, or populate the per-user model cache on source installs."""
    catalog = _catalog()
    bundled = Path(package_file).parent / "resources" / "models" / "uvr"
    if _is_complete(bundled, catalog):
        return bundled
    model_root = _user_models_dir()
    if _is_complete(model_root, catalog):
        return model_root
    base_url = f"https://huggingface.co/{catalog['repository']}/resolve/{catalog['revision']}/"
    targets = [
        (
            base_url + item["source_file"],
            model_root / "MDX_Net_Models" / item["file"],
            item["sha256"],
        )
        for item in catalog["models"]
    ]
    targets.append(
        (
            catalog["license_url"].replace("/blob/", "/resolve/"),
            model_root / "XLANCE-MSR-LICENSE.txt",
            catalog["license_sha256"],
        )
    )
    uvr_raw = (
        f"https://raw.githubusercontent.com/{catalog['uvr_repository']}/{catalog['uvr_revision']}/"
    )
    targets.extend(
        (
            uvr_raw + source_name,
            model_root / target_name,
            catalog[hash_key],
        )
        for source_name, target_name, hash_key in (
            ("LICENSE", "UVR6-LICENSE.txt", "uvr_license_sha256"),
            (
                "THIRD_PARTY_NOTICES.md",
                "UVR6-THIRD-PARTY-NOTICES.md",
                "uvr_notices_sha256",
            ),
        )
    )
    for url, target, expected in targets:
        if target.is_file() and _digest(target) == expected:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(target.suffix + ".part")
        partial.unlink(missing_ok=True)
        request = Request(url, headers={"User-Agent": "Rhythmokie/UVR-model-cache"})
        try:
            with urlopen(request, timeout=120) as response, partial.open("wb") as stream:
                while block := response.read(1024 * 1024):
                    stream.write(block)
            if _digest(partial) != expected:
                raise RuntimeError(f"UVR model checksum failed: {target.name}")
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
    (model_root / "model-catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return model_root


class _ReportStream:
    def __init__(self, report):
        self.report = report
        self.buffer = ""
        self.encoding = "utf-8"

    def write(self, text: str) -> int:
        self.buffer += text
        while "\n" in self.buffer or "\r" in self.buffer:
            indexes = [
                index for index in (self.buffer.find("\n"), self.buffer.find("\r")) if index >= 0
            ]
            index = min(indexes)
            line, self.buffer = self.buffer[:index], self.buffer[index + 1 :]
            if line.strip():
                self.report(line.strip())
        return len(text)

    def flush(self) -> None:
        if self.buffer.strip():
            self.report(self.buffer.strip())
        self.buffer = ""


def separate_instruments(
    source: Path,
    output: Path,
    report,
    *,
    device: str = "cuda",
    target_stems: tuple[str, ...] | None = None,
) -> dict[str, Path]:
    """Run selected UVR models on the required NVIDIA CUDA GPU from the support pack."""
    source = Path(source).resolve(strict=True)
    if not source.is_file():
        raise ValueError("Select an audio file.")
    progress_update(report, 0, "Checking XLANCE MSR models on NVIDIA CUDA…")
    _select_device(device, report)
    from uvr6.cli import main as uvr_main
    root = models_dir()
    data = _catalog()
    models = data["models"]
    if target_stems is not None:
        requested = set(target_stems)
        models = [item for item in models if item["stem"] in requested]
        if not requested or {item["stem"] for item in models} != requested:
            raise ValueError("Unsupported UVR stem selection.")
    output.mkdir(parents=True, exist_ok=True)
    user_data = output / ".uvr-user-data"
    stems = {}
    total = len(models)
    progress_update(report, 10, f"Running {total} XLANCE MSR model(s) on NVIDIA CUDA…")
    for number, item in enumerate(models, 1):
        progress_update(
            report,
            10 + 85 * (number - 1) / total,
            f"UVR6 · {item['stem'].title()} separation ({number}/{total})…",
        )
        work = output / f".uvr-{item['stem']}"
        work.mkdir(parents=True, exist_ok=True)
        arguments = [
            "--models-dir",
            str(root),
            "--user-data-dir",
            str(user_data),
        ]
        arguments.append("separate")
        arguments.extend(
            [
                "--method",
                "mdx",
                "--model",
                item["file"],
                "--defaults",
                "--format",
                "WAV",
                "--set",
                "is_primary_stem_only=true",
                "--set",
                'wav_type_set="32-bit Float"',
                "--output",
                str(work),
                str(source),
            ]
        )
        output_stream = _ReportStream(report)
        with redirect_stdout(output_stream):
            status = uvr_main(arguments)
        output_stream.flush()
        if status != 0:
            raise RuntimeError(f"UVR6 could not separate the {item['stem']} track.")
        files = sorted(work.glob("*.wav"))
        if len(files) != 1:
            raise RuntimeError(f"UVR6 expected one {item['stem']} stem, but produced {len(files)}.")
        target = output / f"stem_{item['stem']}.wav"
        shutil.copy2(files[0], target)
        stems[item["stem"]] = target
        shutil.rmtree(work)
        progress_update(
            report,
            10 + 85 * number / total,
            f"UVR6 · {item['stem'].title()} separation complete ({number}/{total}).",
        )
    shutil.rmtree(user_data, ignore_errors=True)
    progress_update(report, 100, "UVR6 XLANCE MSR separation finished on NVIDIA CUDA.")
    return stems
