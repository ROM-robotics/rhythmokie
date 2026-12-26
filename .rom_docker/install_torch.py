"""Install checksum-verified CUDA-enabled PyTorch wheels with CPU fallback support."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen

PYTORCH_VERSION = "2.9.1"
CUDA_VERSION = "cu128"
PYTHON_TAG = "cp311-cp311"
PLATFORM_TAG = "manylinux_2_28_x86_64"


class WheelLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _addresses(host: str) -> list[str]:
    url = f"https://dns.google/resolve?name={host}&type=A"
    with urlopen(url, timeout=30) as response:
        answers = json.load(response).get("Answer", [])
    addresses = []
    for answer in answers:
        if answer.get("type") == 1 and answer.get("data") not in addresses:
            addresses.append(answer["data"])
    if not addresses:
        raise RuntimeError(f"Could not resolve PyTorch wheel host: {host}")
    return addresses


def _curl(
    url: str,
    target: Path,
    *,
    attempts: int = 5,
    timeout: int | None = None,
) -> None:
    host = urlsplit(url).hostname
    if not host:
        raise ValueError(f"Invalid wheel URL: {url}")
    target.parent.mkdir(parents=True, exist_ok=True)
    errors = []
    addresses = {host: _addresses(host)}
    if host.endswith("pytorch.org"):
        addresses["download.pytorch.org"] = _addresses("download.pytorch.org")
        addresses["download-r2.pytorch.org"] = _addresses("download-r2.pytorch.org")
    partial = target.with_suffix(target.suffix + ".part")
    for _attempt in range(attempts):
        for address in addresses[host]:
            command = [
                "curl",
                "--fail",
                "--location",
                "--silent",
                "--show-error",
                "--connect-timeout",
                "15",
                "--speed-limit",
                "1024",
                "--speed-time",
                "120",
                "--continue-at",
                "-",
            ]
            if timeout is not None:
                command.extend(["--max-time", str(timeout)])
            for resolved_host, ips in addresses.items():
                resolved_ip = address if resolved_host == host else ips[0]
                command.extend(["--resolve", f"{resolved_host}:443:{resolved_ip}"])
            command.extend([url, "--output", str(partial)])
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode == 0:
                partial.replace(target)
                return
            errors.append(result.stderr.strip() or f"curl exit {result.returncode}")
            # A server that rejects resume ranges needs a fresh file; transient timeouts
            # keep the partial file so the next attempt can continue from its last byte.
            if result.returncode in (33, 416):
                partial.unlink(missing_ok=True)
    raise RuntimeError(f"Could not download {url}: {'; '.join(errors)}")


def wheel_from_index(package: str, index: str, cache: Path) -> Path:
    html_path = cache / f"{package}-index.html"
    if not html_path.is_file() or not html_path.stat().st_size:
        _curl(index, html_path)
    parser = WheelLinks()
    parser.feed(html_path.read_text(encoding="utf-8"))
    suffix = f"{PYTHON_TAG}-{PLATFORM_TAG}.whl"
    prefix = f"{package}-{PYTORCH_VERSION}+{CUDA_VERSION}-"
    match = next(
        (
            href
            for href in parser.links
            if unquote(urlsplit(href).path.rsplit("/", 1)[-1]).startswith(prefix)
            and unquote(urlsplit(href).path.rsplit("/", 1)[-1]).endswith(suffix)
        ),
        None,
    )
    if not match:
        raise RuntimeError(
            f"{CUDA_VERSION} wheel {package} {PYTORCH_VERSION} for Python 3.11 was not found."
        )
    parts = urlsplit(match)
    expected = re.search(r"(?:#|&)sha256=([0-9a-f]{64})", match)
    if not expected:
        raise RuntimeError(f"PyTorch index did not publish a SHA-256 for {package}.")
    filename = unquote(parts.path.rsplit("/", 1)[-1])
    target = cache / filename
    expected_digest = expected.group(1)
    if target.is_file() and _sha256(target) == expected_digest:
        return target
    url = match.split("#", 1)[0]
    for _attempt in range(2):
        target.unlink(missing_ok=True)
        _curl(url, target)
        if _sha256(target) == expected_digest:
            return target
        target.unlink(missing_ok=True)
        target.with_suffix(target.suffix + ".part").unlink(missing_ok=True)
    raise RuntimeError(f"SHA-256 mismatch for {package} {CUDA_VERSION} wheel.")


def prepare_wheels(cache: Path) -> list[Path]:
    cache.mkdir(parents=True, exist_ok=True)
    return [
        wheel_from_index(
            name,
            f"https://download.pytorch.org/whl/{CUDA_VERSION}/{name}/",
            cache,
        )
        for name in ("torch", "torchaudio")
    ]


def prepare_dependencies(cache: Path, wheels: list[Path]) -> None:
    """Download every wheel needed by torch/torchaudio into the offline wheelhouse."""
    command = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--dest",
        str(cache),
        "--no-cache-dir",
        "--only-binary=:all:",
        "--index-url",
        "https://pypi.org/simple",
    ]
    if sys.version_info[:2] != (3, 11) or sys.implementation.name != "cp":
        command.extend(
            [
                "--python-version",
                "3.11",
                "--implementation",
                "cp",
                "--abi",
                "cp311",
            ]
        )
        for platform_tag in (
            "manylinux_2_28_x86_64",
            "manylinux_2_27_x86_64",
            "manylinux_2_17_x86_64",
            "manylinux2014_x86_64",
            "manylinux_2_12_x86_64",
            "manylinux2010_x86_64",
            "linux_x86_64",
        ):
            command.extend(["--platform", platform_tag])
    command.extend(str(wheel) for wheel in wheels)
    subprocess.run(command, check=True)


def install(cache: Path) -> None:
    wheels = prepare_wheels(cache)
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--no-index",
                "--find-links",
                str(cache),
                *(str(wheel) for wheel in wheels),
            ],
            check=True,
        )
    except subprocess.CalledProcessError:
        print(
            "Cached dependency wheels are incomplete; falling back to PyPI for missing wheels.",
            file=sys.stderr,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--index-url",
                "https://pypi.org/simple",
                *(str(wheel) for wheel in wheels),
            ],
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("/downloads/torch-wheels"))
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Download and verify all wheels into the cache without installing them",
    )
    args = parser.parse_args()
    if args.prepare_only:
        wheels = prepare_wheels(args.cache)
        prepare_dependencies(args.cache, wheels)
        for wheel in sorted(args.cache.glob("*.whl")):
            print(wheel)
    else:
        install(args.cache)
