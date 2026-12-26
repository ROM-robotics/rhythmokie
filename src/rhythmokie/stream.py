"""Local WiFi HTTP/SSE stream for Android lyrics/chords playback clients."""

from __future__ import annotations

import copy
import json
import math
import os
import socket
import struct
import sys
import threading
import time
from bisect import bisect_right
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from rhythmokie.engine.sheet_alignment import sheet_timeline

SERVICE_NAME = "rhythmokie"
STREAM_VERSION = 1
STREAM_PROTOCOL = "http-sse"
STREAM_PROTOCOL_LABEL = "HTTP + SSE (JSON)"
DEFAULT_STREAM_PORT = 8765
BIND_HOST = "0.0.0.0"


_TUNNEL_HINTS = (
    "tun",
    "tap",
    "wg",
    "tailscale",
    "zerotier",
    "zt",
    "vpn",
    "outline",
    "docker",
    "veth",
    "br-",
    "virbr",
    "vmnet",
    "utun",
    "ppp",
    "ipsec",
    "nordlynx",
    "mullvad",
    "wireguard",
)


def _interface_ipv4s() -> list[tuple[str, str]]:
    """Enumerate UP IPv4 interfaces when the OS exposes interface names."""
    result: list[tuple[str, str]] = []
    if sys.platform.startswith("linux"):
        try:
            import fcntl
        except ImportError:
            fcntl = None
        if fcntl is not None:
            try:
                interfaces = socket.if_nameindex()
            except OSError:
                interfaces = []
            for _index, name in interfaces:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    request = struct.pack("256s", name[:15].encode("utf-8"))
                    flags = struct.unpack(
                        "H", fcntl.ioctl(sock.fileno(), 0x8913, request)[16:18]
                    )[0]
                    if not flags & 0x1:  # IFF_UP
                        continue
                    address = socket.inet_ntoa(
                        fcntl.ioctl(sock.fileno(), 0x8915, request)[20:24]
                    )
                except OSError:
                    continue
                finally:
                    sock.close()
                if address and not address.startswith("127."):
                    result.append((name, address))
    if not result:
        try:
            for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                address = item[4][0]
                if address and not address.startswith("127."):
                    result.append(("", address))
        except OSError:
            pass
    return result


def _route_address() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        finally:
            sock.close()
    except OSError:
        return ""


def _is_tunnel(name: str) -> bool:
    lower = name.lower()
    return any(hint in lower for hint in _TUNNEL_HINTS)


def _candidate_score(name: str, address: str) -> tuple[int, int, int, str]:
    tunnel = _is_tunnel(name)
    physical = 0 if name.lower().startswith(("wl", "wifi", "en", "eth")) else 1
    if address.startswith("192.168."):
        network = 0
    elif address.startswith("10."):
        network = 2
    elif address.startswith("172."):
        network = 3
    else:
        network = 1
    if address.startswith("169.254."):
        network = 5
    return (1 if tunnel else 0, physical, network, address)


def local_ip_candidates() -> list[str]:
    """Return LAN-reachable IPv4 addresses, preferring WiFi/Ethernet over VPN/tunnels."""
    override = os.environ.get("RHYTHMOKIE_STREAM_IP", "").strip()
    interfaces = _interface_ipv4s()
    route = _route_address()
    points = list(interfaces)
    if route and all(address != route for _name, address in points):
        points.append(("", route))
    seen: set[str] = set()
    physical: list[tuple[str, str]] = []
    fallback: list[tuple[str, str]] = []
    for name, address in points:
        if not address or address in seen or address.startswith("127."):
            continue
        seen.add(address)
        if _is_tunnel(name):
            fallback.append((name, address))
        else:
            physical.append((name, address))
    ordered = sorted(physical, key=lambda item: _candidate_score(*item))
    if not ordered:
        ordered = sorted(fallback, key=lambda item: _candidate_score(*item))
    result = [address for _name, address in ordered]
    if override and override not in result:
        result.insert(0, override)
    elif override:
        result.remove(override)
        result.insert(0, override)
    return result or ["127.0.0.1"]


def local_ip() -> str:
    return local_ip_candidates()[0]


def connect_url(ip: str, port: int, protocol: str = STREAM_PROTOCOL) -> str:
    return f"http://{ip}:{int(port)}/connect?protocol={protocol}"


def connection_manifest(
    ip: str, port: int, protocol: str = STREAM_PROTOCOL
) -> dict:
    """Self-describing endpoint payload; also the target encoded by the QR code."""
    base = f"http://{ip}:{int(port)}"
    return {
        "service": SERVICE_NAME,
        "type": "connection",
        "version": STREAM_VERSION,
        "protocol": protocol,
        "protocol_label": STREAM_PROTOCOL_LABEL,
        "ip": ip,
        "host": ip,
        "port": int(port),
        "connect_url": connect_url(ip, port, protocol),
        "base_url": base,
        "state_url": f"{base}/state",
        "events_url": f"{base}/events",
        "health_url": f"{base}/health",
        "qr_payload": connect_url(ip, port, protocol),
        "events": {
            "transport": "Server-Sent Events",
            "content_type": "text/event-stream",
            "event": "state",
            "format": "json",
        },
        "description": (
            "Scan with the Rhythmokie Android client, then subscribe to /events "
            "or poll /state on the same WiFi network."
        ),
    }


def _number(value, fallback: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return fallback
    return result if math.isfinite(result) else fallback


def _rounded(value, fallback: float = 0.0) -> float:
    return round(_number(value, fallback), 3)


def _normalize_chords(chords: list) -> list[dict]:
    result = []
    for chord in chords or []:
        if not isinstance(chord, dict):
            continue
        label = chord.get("label")
        if not isinstance(label, str):
            continue
        result.append(
            {
                "start": _rounded(chord.get("start")),
                "end": _rounded(chord.get("end")),
                "label": label,
                "confidence": _rounded(chord.get("confidence")),
            }
        )
    return result


def build_playback_state(
    result: dict | None,
    *,
    position_ms: int | float = 0,
    duration_ms: int | float = 0,
    playing: bool = False,
    vocal_on: bool = False,
    rhythm_on: bool = True,
    track: str = "",
    model: str = "",
    device: str = "",
) -> dict:
    """Create the JSON payload mirrored to Android clients over the stream."""
    result = result if isinstance(result, dict) else {}
    analysis = result.get("analysis")
    if not isinstance(analysis, dict):
        analysis = {}
    lyrics = result.get("lyrics")
    if not isinstance(lyrics, dict):
        lyrics = {}
    chords = _normalize_chords(analysis.get("chords", []))
    duration_seconds = _number(duration_ms) / 1000.0
    if duration_seconds <= 0:
        duration_seconds = _number(analysis.get("duration"))
    if duration_seconds <= 0 and chords:
        duration_seconds = max(chord["end"] for chord in chords)
    position = max(0.0, _number(position_ms)) / 1000.0
    if duration_seconds <= 0:
        duration_seconds = 0.0

    rows: list[dict] = []
    raw_events: list[dict] = []
    try:
        rows, raw_events, timing = sheet_timeline(analysis, lyrics)
    except (KeyError, TypeError, ValueError):
        timing = "none"
    lines = []
    for row in rows:
        lines.append(
            {
                "text": str(row.get("text", "")),
                "start": _rounded(row.get("start")),
                "end": _rounded(row.get("end")),
            }
        )
    events = []
    for event in raw_events:
        events.append(
            {
                "line": int(event.get("line", 0)),
                "offset": int(event.get("offset", 0)),
                "label": str(event.get("label", "")),
                "start": _rounded(event.get("start")),
                "end": _rounded(event.get("end")),
            }
        )

    line_starts = [line["start"] for line in lines]
    line_index = None
    active_line = None
    if line_starts:
        candidate = bisect_right(line_starts, position) - 1
        if 0 <= candidate < len(lines) and position < lines[candidate]["end"]:
            line_index = candidate
            active_line = lines[candidate]

    event_starts = [event["start"] for event in events]
    event_index = None
    active_event = None
    if event_starts:
        candidate = bisect_right(event_starts, position) - 1
        if 0 <= candidate < len(events) and position < events[candidate]["end"]:
            event_index = candidate
            active_event = events[candidate]

    ai_index = next(
        (
            index
            for index, chord in enumerate(chords)
            if chord["start"] <= position < chord["end"]
        ),
        None,
    )
    sheet_chord = active_event["label"] if active_event else ""
    ai_chord = chords[ai_index]["label"] if ai_index is not None else ""
    text = lyrics.get("text")
    if not isinstance(text, str):
        text = "\n".join(line["text"] for line in lines)

    return {
        "service": SERVICE_NAME,
        "type": "playback_state",
        "version": STREAM_VERSION,
        "protocol": STREAM_PROTOCOL,
        "server_time": round(time.time(), 3),
        "playing": bool(playing),
        "position_ms": int(max(0.0, _number(position_ms))),
        "duration_ms": int(max(0.0, duration_seconds * 1000)),
        "position_seconds": round(position, 3),
        "duration_seconds": round(duration_seconds, 3),
        "title": str(result.get("title") or ""),
        "song_id": str(result.get("song_id") or ""),
        "separation_mode": str(result.get("separation_mode") or ""),
        "key": str(analysis.get("key") or ""),
        "bpm": analysis.get("bpm") if _number(analysis.get("bpm")) > 0 else None,
        "lyrics": {
            "status": str(lyrics.get("status") or "none"),
            "source_url": str(lyrics.get("source_url") or ""),
            "text": text,
            "timing": timing,
            "lines": lines,
            "events": events,
        },
        "chords": chords,
        "current": {
            "line_index": line_index,
            "line": active_line["text"] if active_line else "",
            "line_start": active_line["start"] if active_line else None,
            "line_end": active_line["end"] if active_line else None,
            "event_index": event_index,
            "sheet_chord": sheet_chord,
            "ai_chord_index": ai_index,
            "ai_chord": ai_chord,
            "chord": sheet_chord or ai_chord,
        },
        "mix": {
            "vocal_on": bool(vocal_on),
            "rhythm_on": bool(rhythm_on),
            "track": str(track or ""),
            "model": str(model or ""),
            "device": str(device or ""),
        },
    }


class _ThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self) -> None:
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        super().server_bind()


class _StreamHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "RhythmokieStream/1.0"
    sys_version = ""
    stream: "StreamServer"

    def log_message(self, format, *args) -> None:
        pass

    def _headers(self, content_type: str, length: int | None = None) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("Connection", "close")

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self._headers("application/json; charset=utf-8", len(body))
        self.end_headers()
        try:
            self.wfile.write(body)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        self.close_connection = True

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._headers("text/plain; charset=utf-8", 0)
        self.end_headers()
        self.close_connection = True

    def do_GET(self) -> None:
        path = urlsplit(self.path).path.rstrip("/") or "/"
        if path in ("/", "/connect", "/manifest"):
            self._send_json(self.stream.manifest())
        elif path == "/state":
            self._send_json(self.stream.snapshot())
        elif path == "/health":
            self._send_json(
                {
                    "ok": True,
                    "service": SERVICE_NAME,
                    "streaming": self.stream.running,
                    "protocol": STREAM_PROTOCOL,
                    "sequence": self.stream.sequence,
                }
            )
        elif path in ("/events", "/stream"):
            self._send_events()
        else:
            self._send_json({"error": "not_found", "path": path}, status=404)

    def _send_events(self) -> None:
        owner = self.stream
        self.send_response(200)
        self._headers("text/event-stream; charset=utf-8")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        revision = -1
        try:
            while not owner.closing:
                with owner._condition:
                    while not owner.closing and owner._revision == revision:
                        owner._condition.wait(timeout=15.0)
                    if owner.closing:
                        break
                    changed = owner._revision != revision
                    revision = owner._revision
                    state = copy.deepcopy(owner._state) if changed else None
                if state is not None:
                    payload = json.dumps(
                        state, ensure_ascii=False, separators=(",", ":")
                    ).encode("utf-8")
                    self.wfile.write(b"event: state\ndata: " + payload + b"\n\n")
                else:
                    self.wfile.write(b": keepalive\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass


class StreamServer:
    """Small threaded HTTP/SSE server owned by the desktop application."""

    def __init__(
        self,
        *,
        host: str = BIND_HOST,
        port: int = DEFAULT_STREAM_PORT,
        advertised_host: str | None = None,
    ):
        self.host = host
        self.requested_port = int(port)
        self._bound_port = int(port)
        self.advertised_host = advertised_host or local_ip()
        self._server: _ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._closing = threading.Event()
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._revision = 0
        self._state = build_playback_state(None)
        self._state["sequence"] = 0

    @property
    def running(self) -> bool:
        return self._server is not None and self._thread is not None and self._thread.is_alive()

    @property
    def port(self) -> int:
        if self._server is not None:
            return int(self._server.server_address[1])
        return self._bound_port

    @property
    def closing(self) -> bool:
        return self._closing.is_set()

    @property
    def sequence(self) -> int:
        with self._lock:
            return self._revision

    def manifest(self) -> dict:
        return connection_manifest(self.advertised_host, self.port)

    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._state)

    def update_state(self, state: dict) -> int:
        with self._condition:
            self._revision += 1
            snapshot = copy.deepcopy(state)
            snapshot["sequence"] = self._revision
            snapshot.setdefault("service", SERVICE_NAME)
            snapshot.setdefault("type", "playback_state")
            snapshot.setdefault("version", STREAM_VERSION)
            snapshot.setdefault("protocol", STREAM_PROTOCOL)
            self._state = snapshot
            self._condition.notify_all()
            return self._revision

    def start(self) -> None:
        if self.running:
            return
        handler = type("BoundStreamHandler", (_StreamHandler,), {"stream": self})
        self._closing.clear()
        server = _ThreadingHTTPServer((self.host, self.requested_port), handler)
        self._bound_port = int(server.server_address[1])
        self._server = server
        self._thread = threading.Thread(
            target=server.serve_forever,
            name="rhythmokie-stream",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        server = self._server
        thread = self._thread
        if server is None:
            return
        self._closing.set()
        with self._condition:
            self._condition.notify_all()
        self._server = None
        self._thread = None
        try:
            server.shutdown()
        finally:
            server.server_close()
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=2.0)

    def __enter__(self) -> "StreamServer":
        self.start()
        return self

    def __exit__(self, *args) -> None:
        self.stop()
