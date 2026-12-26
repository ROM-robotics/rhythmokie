"""GPU Support Pack configuration, secure download, verification and runtime paths."""

from __future__ import annotations

import hashlib
import html
import http.cookiejar
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "resources" / "gpu_support.json"
REQUIRED_MODEL_FILES = 8
CHUNK_SIZE = 1024 * 1024


def load_config(path: Path | None = None) -> dict:
    target = path or CONFIG_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"schema": 1, "version": "", "packs": {}}
    if not isinstance(data, dict):
        return {"schema": 1, "version": "", "packs": {}}
    return data


def platform_key(os_release: Path | None = None) -> str:
    """Return the support-pack key for the running OS."""
    system = platform.system().lower()
    if system == "windows":
        return "windows11"
    release = os_release or Path(os.environ.get("RHYTHMOKIE_OS_RELEASE", "/etc/os-release"))
    values = {}
    try:
        for line in release.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        values = {}
    distro = values.get("ID", "").lower()
    version = values.get("VERSION_ID", "")
    if distro == "ubuntu" and version.startswith("22"):
        return "ubuntu22"
    if distro == "ubuntu" and version.startswith("26"):
        return "ubuntu26"
    return f"{distro or system}{version}".lower()


def config_for(key: str | None = None) -> dict:
    key = key or platform_key()
    config = load_config()
    raw = (config.get("packs") or {}).get(key, {})
    entry = dict(raw) if isinstance(raw, dict) else {}
    upper = key.upper()
    env_url = os.environ.get(f"RHYTHMOKIE_GPU_SUPPORT_URL_{upper}") or os.environ.get(
        "RHYTHMOKIE_GPU_SUPPORT_URL"
    )
    env_sha = os.environ.get(f"RHYTHMOKIE_GPU_SUPPORT_SHA256_{upper}") or os.environ.get(
        "RHYTHMOKIE_GPU_SUPPORT_SHA256"
    )
    env_size = os.environ.get(f"RHYTHMOKIE_GPU_SUPPORT_SIZE_{upper}") or os.environ.get(
        "RHYTHMOKIE_GPU_SUPPORT_SIZE"
    )
    if env_url:
        entry["url"] = env_url
    if env_sha:
        entry["sha256"] = env_sha
    if env_size:
        try:
            entry["size"] = int(env_size)
        except ValueError:
            pass
    entry.setdefault("label", key)
    entry.setdefault("url", "")
    entry.setdefault("sha256", "")
    entry.setdefault("size", 0)
    entry.setdefault("instruction_only", False)
    entry["key"] = key
    return entry


def pack_root(key: str | None = None) -> Path:
    key = key or platform_key()
    override = os.environ.get("RHYTHMOKIE_GPU_PACK_ROOT")
    if override:
        return Path(override).expanduser() / key
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        return base / "Rhythmokie" / "gpu-support" / key
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "rhythmokie" / "gpu-support" / key


def _model_dir(root: Path) -> Path:
    return root / "models" / "uvr"


def _site_packages(root: Path) -> Path:
    return root / "site-packages"


def _pack_is_complete(root: Path, entry: dict) -> bool:
    if not root.is_dir():
        return False
    state_file = root / "installed.json"
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(state, dict) or state.get("schema") != 1:
        return False
    if state.get("platform") != entry.get("key"):
        return False
    expected_sha = str(entry.get("sha256") or "")
    if expected_sha and state.get("sha256") != expected_sha:
        return False
    if state.get("instruction_only"):
        return (root / "README.txt").is_file()
    site = _site_packages(root)
    if not (site / "torch" / "__init__.py").is_file():
        return False
    if not (site / "torchaudio" / "__init__.py").is_file():
        return False
    models = _model_dir(root) / "MDX_Net_Models"
    checkpoints = [path for path in models.glob("*.ckpt") if path.stat().st_size > 0]
    if len(checkpoints) < REQUIRED_MODEL_FILES:
        return False
    return True


def installed_info(key: str | None = None) -> dict:
    key = key or platform_key()
    entry = config_for(key)
    root = pack_root(key)
    installed = _pack_is_complete(root, entry)
    state = {}
    if installed:
        try:
            state = json.loads((root / "installed.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
    return {
        "platform": key,
        "label": entry.get("label", key),
        "root": str(root),
        "installed": installed,
        "instruction_only": bool(state.get("instruction_only", entry.get("instruction_only"))),
        "sha256": str(entry.get("sha256") or ""),
        "url": str(entry.get("url") or ""),
        "state": state,
    }


def gpu_available() -> tuple[bool, str]:
    """Check that an NVIDIA GPU and its installed OS driver are usable."""
    executable = shutil.which("nvidia-smi")
    if not executable and os.name == "nt":
        candidate = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32" / "nvidia-smi.exe"
        if candidate.is_file():
            executable = str(candidate)
    if not executable:
        return False, "NVIDIA driver/GPU မတွေ့ပါ (nvidia-smi မရှိပါ)."
    try:
        result = subprocess.run(
            [executable, "-L"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"NVIDIA GPU စစ်ဆေးလို့မရပါ: {error}"
    if result.returncode != 0 or not result.stdout.strip():
        detail = (result.stderr or result.stdout or "").strip()
        return False, f"NVIDIA GPU/driver အဆင်မပြေပါ: {detail or 'nvidia-smi failed'}"
    count = len([line for line in result.stdout.splitlines() if line.strip().startswith("GPU ")])
    return True, f"NVIDIA GPU တွေ့ပါတယ် ({count or 1} card)."


def status(key: str | None = None) -> dict:
    key = key or platform_key()
    info = installed_info(key)
    gpu_ok, gpu_message = gpu_available()
    ready = bool(info["installed"] and gpu_ok)
    if not info["installed"]:
        message = "GPU Support Pack မထည့်ရသေးပါ။"
    elif not gpu_ok:
        message = "Pack ထည့်ပြီးပါပြီ၊ ဒါပေမယ့် " + gpu_message
    else:
        message = "GPU Support Pack အဆင်သင့်ဖြစ်ပြီး XLANCE MSR models ရွေးနိုင်ပါပြီ။"
    return {
        **info,
        "gpu_available": gpu_ok,
        "gpu_message": gpu_message,
        "ready": ready,
        "message": message,
    }


def gpu_ready(key: str | None = None) -> bool:
    return bool(status(key)["ready"])


class _FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms: list[dict] = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "form":
            self.forms.append(
                {
                    "action": values.get("action") or "",
                    "method": (values.get("method") or "get").lower(),
                    "inputs": {},
                }
            )
        elif tag in ("input", "button") and self.forms and values.get("name"):
            self.forms[-1]["inputs"][values["name"]] = values.get("value", "")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def direct_download_url(url: str) -> str:
    """Convert a Google Drive share link to a direct download URL when possible."""
    value = url.strip()
    parsed = urllib.parse.urlsplit(value)
    host = (parsed.hostname or "").lower()
    if host.endswith("drive.google.com") or host.endswith("drive.usercontent.google.com"):
        match = re.search(r"/file/d/([^/]+)", parsed.path)
        file_id = match.group(1) if match else None
        if not file_id:
            file_id = urllib.parse.parse_qs(parsed.query).get("id", [None])[0]
        if file_id:
            if "drive.usercontent.google.com" in host and parsed.path.endswith("/download"):
                query = dict(urllib.parse.parse_qsl(parsed.query))
                query.setdefault("id", file_id)
                query.setdefault("export", "download")
                query.setdefault("confirm", "t")
                return urllib.parse.urlunsplit(
                    (
                        "https",
                        "drive.usercontent.google.com",
                        parsed.path,
                        urllib.parse.urlencode(query),
                        "",
                    )
                )
            return (
                "https://drive.google.com/uc?export=download&id="
                + urllib.parse.quote(file_id)
                + "&confirm=t"
            )
    return value


def _open_download(url: str):
    current = direct_download_url(url)
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 Rhythmokie/1.0"
        )
    }
    pending_action = ""
    pending_body: bytes | None = None
    pending_method = "GET"
    for _ in range(5):
        if pending_action:
            request = urllib.request.Request(
                pending_action,
                data=pending_body,
                headers=headers,
                method=pending_method,
            )
        else:
            request = urllib.request.Request(current, headers=headers)
        response = opener.open(request, timeout=120)
        content_type = (response.headers.get("Content-Type") or "").lower()
        if "text/html" not in content_type and "xhtml" not in content_type:
            return response
        body = response.read(2 * 1024 * 1024)
        response_url = response.geturl()
        response.close()
        text = body.decode("utf-8", errors="replace")
        parser = _FormParser()
        try:
            parser.feed(text)
        except Exception:
            parser = None
        form = next((item for item in (parser.forms if parser else []) if item["action"]), None)
        if form is not None:
            action = urllib.parse.urljoin(response_url, form["action"])
            inputs = urllib.parse.urlencode(form["inputs"]).encode("utf-8")
            method = form["method"].upper()
            if method == "POST":
                pending_action = action
                pending_body = inputs
                pending_method = "POST"
            else:
                pending_action = ""
                pending_body = None
                pending_method = "GET"
                separator = "&" if "?" in action else "?"
                current = action + separator + inputs.decode("utf-8")
            continue
        match = re.search(
            r"https?://[^\"'\s<>]*drive\.usercontent\.google\.com/download\?[^\"'\s<>]+",
            text,
        )
        if match:
            current = html.unescape(match.group(0))
            pending_action = ""
            pending_body = None
            pending_method = "GET"
            continue
        raise RuntimeError(
            "Download link returned an HTML page instead of the GPU Support ZIP. "
            "Use a Google Drive file share link or direct download URL, and make sure "
            "the file is shared with anyone who has the link."
        )
    raise RuntimeError("Could not resolve the Google Drive download link.")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(block)
    return digest.hexdigest()


def _safe_relative_path(name: str) -> Path:
    if not name or "\\" in name:
        raise ValueError("GPU Support Pack contains an invalid path.")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("GPU Support Pack contains an unsafe path.")
    return path


def _library_dirs(site: Path) -> list[str]:
    directories: list[str] = []
    for relative in ("torch/lib", "torchaudio/lib"):
        path = site / relative
        if path.is_dir():
            directories.append(f"site-packages/{relative}")
    nvidia = site / "nvidia"
    if nvidia.is_dir():
        for package in sorted(nvidia.iterdir()):
            lib = package / "lib"
            if lib.is_dir():
                directories.append(f"site-packages/nvidia/{package.name}/lib")
    return directories


def download_and_install(
    url: str,
    expected_sha256: str,
    *,
    expected_size: int = 0,
    key: str | None = None,
    progress=None,
    timeout: int = 120,
) -> dict:
    """Download, verify and atomically install one GPU Support Pack."""
    key = key or platform_key()
    entry = config_for(key)
    url = url or entry.get("url", "")
    expected_sha256 = (expected_sha256 or entry.get("sha256", "")).lower()
    if not url:
        raise ValueError("GPU Support Pack download link မသတ်မှတ်ရသေးပါ။")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("GPU Support Pack SHA-256 checksum မသတ်မှတ်ရသေးပါ။")

    def emit(stage: str, percent: float) -> None:
        if progress:
            progress(stage, max(0.0, min(100.0, float(percent))))

    root = pack_root(key)
    parent = root.parent
    parent.mkdir(parents=True, exist_ok=True)
    partial_zip = parent / f".{key}.download.part"
    temporary_dir: Path | None = None
    emit("download", 0.0)
    total = int(expected_size or 0)
    downloaded = 0
    digest = hashlib.sha256()
    try:
        response = _open_download(url)
        try:
            content_length = response.headers.get("Content-Length")
            if not total and content_length and content_length.isdigit():
                total = int(content_length)
            with partial_zip.open("wb") as output:
                while True:
                    block = response.read(CHUNK_SIZE)
                    if not block:
                        break
                    output.write(block)
                    digest.update(block)
                    downloaded += len(block)
                    if total > 0:
                        emit("download", min(99.0, 100.0 * downloaded / total))
        finally:
            response.close()
        if total > 0 and downloaded != total:
            raise RuntimeError(
                f"GPU Support Pack download မပြည့်စုံပါ ({downloaded}/{total} bytes)."
            )
        actual_sha = digest.hexdigest()
        if actual_sha != expected_sha256:
            raise RuntimeError(
                "GPU Support Pack checksum မကိုက်ညီပါ။ "
                f"Expected {expected_sha256}, got {actual_sha}"
            )
        emit("download", 100.0)

        with zipfile.ZipFile(partial_zip) as archive:
            try:
                manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            except (KeyError, UnicodeDecodeError, ValueError) as error:
                raise RuntimeError("GPU Support Pack manifest မမှန်ပါ။") from error
            if not isinstance(manifest, dict) or manifest.get("schema") != 1:
                raise RuntimeError("GPU Support Pack manifest version မပံ့ပိုးပါ။")
            if manifest.get("platform") != key:
                raise RuntimeError(
                    f"GPU Support Pack OS မကိုက်ပါ: {manifest.get('platform')} != {key}"
                )
            files = manifest.get("files")
            if not isinstance(files, list):
                raise RuntimeError("GPU Support Pack file list မမှန်ပါ။")
            group_totals = {"models": 0, "driver": 0}
            valid_files = []
            for item in files:
                if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                    raise RuntimeError("GPU Support Pack file entry မမှန်ပါ။")
                relative = _safe_relative_path(item["path"])
                size = int(item.get("size", 0))
                group = item.get("group")
                if group in group_totals:
                    group_totals[group] += max(0, size)
                valid_files.append((relative, item, group))
            required_bytes = sum(int(item.get("size", 0)) for _, item, _ in valid_files)
            free = shutil.disk_usage(parent).free
            if free < required_bytes + 64 * 1024 * 1024:
                needed = (required_bytes + 64 * 1024 * 1024) / 1e9
                raise RuntimeError(
                    f"Disk space မလုံလောက်ပါ။ လိုအပ်ချက် ~{needed:.1f} GB"
                )
            emit("models", 0.0)
            emit("driver", 0.0)
            temporary_dir = Path(tempfile.mkdtemp(prefix=f".{key}-", dir=parent))
            done_bytes = {"models": 0, "driver": 0}
            for relative, item, group in valid_files:
                destination = temporary_dir.joinpath(*relative.parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                digest_file = hashlib.sha256()
                size = 0
                try:
                    source = archive.open(item["path"])
                except KeyError as error:
                    raise RuntimeError(
                        f"GPU Support Pack ထဲမှာ {item['path']} မပါပါ။"
                    ) from error
                with source, destination.open("wb") as output:
                    while True:
                        block = source.read(CHUNK_SIZE)
                        if not block:
                            break
                        output.write(block)
                        digest_file.update(block)
                        size += len(block)
                        if group in done_bytes:
                            done_bytes[group] += len(block)
                            total_group = group_totals[group]
                            if total_group > 0:
                                emit(group, 100.0 * done_bytes[group] / total_group)
                expected_file_sha = str(item.get("sha256") or "").lower()
                if size != int(item.get("size", size)) or (
                    expected_file_sha and digest_file.hexdigest() != expected_file_sha
                ):
                    raise RuntimeError(f"GPU Support Pack file checksum မမှန်ပါ: {item['path']}")
                if group in group_totals and group_totals[group] > 0:
                    emit(group, 100.0 * done_bytes[group] / group_totals[group])
            emit("models", 100.0)
            emit("driver", 100.0)
            site = _site_packages(temporary_dir)
            state = {
                "schema": 1,
                "platform": key,
                "label": manifest.get("label", entry.get("label", key)),
                "version": str(manifest.get("version") or ""),
                "sha256": expected_sha256,
                "size": downloaded,
                "instruction_only": bool(manifest.get("instruction_only")),
                "groups": manifest.get("groups", {}),
                "library_dirs": _library_dirs(site),
                "installed_at": datetime.now(timezone.utc).isoformat(),
            }
            (temporary_dir / "installed.json").write_text(
                json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        if root.exists():
            shutil.rmtree(root)
        temporary_dir.rename(root)
        temporary_dir = None
        emit("status", 100.0)
        return status(key)
    finally:
        partial_zip.unlink(missing_ok=True)
        if temporary_dir is not None and temporary_dir.exists():
            shutil.rmtree(temporary_dir, ignore_errors=True)


def worker_env_overrides() -> dict[str, str]:
    """Environment variables that let a worker import a verified external GPU pack."""
    info = installed_info()
    if not info["installed"] or info["instruction_only"]:
        return {}
    root = Path(info["root"])
    site = _site_packages(root)
    models = _model_dir(root)
    overrides: dict[str, str] = {
        "RHYTHMOKIE_GPU_PACK": str(root),
        "RHYTHMOKIE_GPU_SITE_PACKAGES": str(site),
    }
    if models.is_dir():
        overrides["RHYTHMOKIE_UVR_MODELS"] = str(models)
    python_path = os.environ.get("PYTHONPATH", "")
    overrides["PYTHONPATH"] = str(site) + (os.pathsep + python_path if python_path else "")
    library_dirs = [
        str(root / relative)
        for relative in info["state"].get("library_dirs", [])
        if (root / relative).is_dir()
    ]
    if library_dirs:
        if os.name == "nt":
            path = os.environ.get("PATH", "")
            overrides["PATH"] = os.pathsep.join(library_dirs + ([path] if path else []))
        else:
            ld_path = os.environ.get("LD_LIBRARY_PATH", "")
            overrides["LD_LIBRARY_PATH"] = os.pathsep.join(
                library_dirs + ([ld_path] if ld_path else [])
            )
    return overrides


def activate_worker_pack() -> bool:
    """Make an installed pack importable inside a worker process."""
    info = installed_info()
    if not info["installed"] or info["instruction_only"]:
        return False
    root = Path(info["root"])
    site = _site_packages(root)
    if site.is_dir() and str(site) not in sys.path:
        sys.path.insert(0, str(site))
    models = _model_dir(root)
    if models.is_dir():
        os.environ.setdefault("RHYTHMOKIE_UVR_MODELS", str(models))
    for relative in info["state"].get("library_dirs", []):
        path = root / relative
        if not path.is_dir():
            continue
        if os.name != "nt":
            os.environ["LD_LIBRARY_PATH"] = str(path) + (
                os.pathsep + os.environ["LD_LIBRARY_PATH"]
                if os.environ.get("LD_LIBRARY_PATH")
                else ""
            )
    return True
