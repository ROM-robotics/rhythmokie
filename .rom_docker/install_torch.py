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


def _curl(url: str, target: Path, *, timeout: int = 600) -> None:
    host = urlsplit(url).hostname
    if not host:
        raise ValueError(f"Invalid wheel URL: {url}")
    target.parent.mkdir(parents=True, exist_ok=True)
    errors = []
    addresses = {host: _addresses(host)}
    if host.endswith("pytorch.org"):
        addresses["download.pytorch.org"] = _addresses("download.pytorch.org")
        addresses["download-r2.pytorch.org"] = _addresses("download-r2.pytorch.org")
    for address in addresses[host]:
        partial = target.with_suffix(target.suffix + ".part")
        partial.unlink(missing_ok=True)
        command = [
            "curl",
            "--fail",
            "--location",
            "--silent",
            "--show-error",
            "--connect-timeout",
            "10",
            "--max-time",
            str(timeout),
        ]
        for resolved_host, ips in addresses.items():
            resolved_ip = address if resolved_host == host else ips[0]
            command.extend(["--resolve", f"{resolved_host}:443:{resolved_ip}"])
        command.extend([url, "--output", str(partial)])
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode == 0:
            partial.replace(target)
            return
        errors.append(result.stderr.strip())
        partial.unlink(missing_ok=True)
    raise RuntimeError(f"Could not download {url}: {'; '.join(errors)}")


def wheel_from_index(package: str, index: str, cache: Path) -> Path:
    html_path = cache / f"{package}-index.html"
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
    if not target.is_file() or _sha256(target) != expected.group(1):
        target.unlink(missing_ok=True)
        _curl(match.split("#", 1)[0], target)
    if _sha256(target) != expected.group(1):
        target.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-256 mismatch for {package} {CUDA_VERSION} wheel.")
    return target


def install(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    wheels = [
        wheel_from_index(
            name,
            f"https://download.pytorch.org/whl/{CUDA_VERSION}/{name}/",
            cache,
        )
        for name in ("torch", "torchaudio")
    ]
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
    args = parser.parse_args()
    install(args.cache)
