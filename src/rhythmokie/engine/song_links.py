"""Import a user-selected StudioMaj7 or Chordie song sheet without executing website content."""

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SEARCH_URL = "https://studiomaj7.com"
STUDIOMAJ7_HOSTS = ("studiomaj7.com", "www.studiomaj7.com")
CHORDIE_HOSTS = ("www.chordie.com", "chordie.com")
MAX_PAGE_BYTES = 2_000_000
MAX_SHEET_LINES = 2_000
MAX_SHEET_CHORDS = 4_000
TIMEOUT_SECONDS = 20
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "wbr"}
_IGNORED = {"script", "style", "svg", "button", "nav", "form", "iframe", "noscript"}
_INLINE = {"a", "b", "br", "code", "em", "i", "small", "span", "strong", "sub", "sup", "u"}


def _song_target(value: str) -> tuple[str, str]:
    try:
        parts = urlsplit(value.strip())
        host = (parts.hostname or "").lower()
        if (
            parts.scheme != "https"
            or parts.username is not None
            or parts.password is not None
            or parts.port not in (None, 443)
        ):
            raise ValueError
        if host in STUDIOMAJ7_HOSTS:
            match = re.fullmatch(r"/songs/([0-9]+)/?", parts.path)
            if not match:
                raise ValueError
            return f"https://studiomaj7.com/songs/{match[1]}/", "StudioMaj7"
        if host in CHORDIE_HOSTS:
            match = re.fullmatch(r"/source-songs/([0-9]+)/?", parts.path)
            if not match:
                raise ValueError
            return f"https://www.chordie.com/source-songs/{match[1]}/", "Chordie"
        raise ValueError
    except (ValueError, AttributeError):
        raise ValueError(
            "Use a StudioMaj7 song link such as https://studiomaj7.com/songs/2156/ or a "
            "Chordie source-song link such as "
            "https://www.chordie.com/source-songs/6721409/."
        ) from None


def song_url(value: str) -> str:
    """Validate a public song URL and discard tracking/query/fragment components."""
    return _song_target(value)[0]


@dataclass
class _Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        if len(self.stack) > 256:
            raise ValueError("The song page contains too much nested markup.")
        node = _Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def _classes(node: _Node) -> set[str]:
    return set((node.attrs.get("class") or "").split())


def _ignored(node: _Node) -> bool:
    return (
        node.tag in _IGNORED
        or "hidden" in node.attrs
        or node.attrs.get("aria-hidden") == "true"
        or node.attrs.get("data-slot") == "hover-card-trigger"
    )


def _find(root: _Node, predicate) -> _Node | None:
    stack = [root]
    while stack:
        node = stack.pop()
        if _ignored(node):
            continue
        if predicate(node):
            return node
        stack.extend(child for child in reversed(node.children) if isinstance(child, _Node))
    return None


def _plain(node: _Node) -> str:
    if _ignored(node):
        return ""
    return "".join(child if isinstance(child, str) else _plain(child) for child in node.children)


def _inline_rows(children: list, section: bool = False, preformatted: bool = False) -> list[dict]:
    rows = []
    text = ""
    chords = []

    def finish():
        nonlocal text, chords
        leading = len(text) - len(text.lstrip())
        value = text.strip()
        if value or chords:
            row = {
                "text": value,
                "chords": [
                    {
                        "offset": max(0, min(len(value), item["offset"] - leading)),
                        "label": item["label"],
                    }
                    for item in chords
                ],
            }
            if section:
                row["section"] = True
            rows.append(row)
        text, chords = "", []

    def append(value):
        nonlocal text
        if value and not value.strip():
            if "\n" not in value and text and not text.endswith(" "):
                text += " "
            return
        value = re.sub(r"\s+", " ", value)
        if text.endswith(" "):
            value = value.lstrip()
        text += value

    def consume(child):
        if isinstance(child, str):
            if preformatted and "\n" in child:
                for index, part in enumerate(child.split("\n")):
                    if index:
                        finish()
                    append(part)
            else:
                append(child)
            return
        if _ignored(child):
            return
        if child.tag == "br":
            finish()
            return
        if "data-chord" in child.attrs or "chord" in _classes(child):
            label = (child.attrs.get("data-chord") or _plain(child)).strip()
            if label and len(label) <= 64:
                chords.append({"offset": len(text), "label": label})
            return
        for item in child.children:
            consume(item)

    for child in children:
        consume(child)
    finish()
    return rows


def _sheet_rows(node: _Node) -> list[dict]:
    if _ignored(node):
        return []
    if node.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        return _inline_rows(node.children, section=True)
    if node.tag in ("p", "pre") or "flex-wrap" in _classes(node):
        return _inline_rows(node.children, preformatted=node.tag == "pre")
    rows, inline = [], []
    for child in node.children:
        if isinstance(child, str) or child.tag in _INLINE:
            inline.append(child)
        else:
            rows.extend(_inline_rows(inline))
            inline = []
            rows.extend(_sheet_rows(child))
    rows.extend(_inline_rows(inline))
    return rows


def _chordie_rows(content: _Node) -> list[dict]:
    rows = []
    stack = [content]
    while stack:
        node = stack.pop()
        if _ignored(node):
            continue
        classes = _classes(node)
        if "sheet-line" in classes:
            if "kind-tab" not in classes:
                rows.extend(
                    _inline_rows(
                        node.children,
                        section="kind-comment" in classes and "song-note" not in classes,
                    )
                )
            continue
        stack.extend(
            child for child in reversed(node.children) if isinstance(child, _Node)
        )
    return rows


def parse_song_page(html: str, url: str) -> dict:
    """Preserve original rows and chord offsets. The website supplies no timing."""
    canonical, source = _song_target(url)
    if len(html) > MAX_PAGE_BYTES:
        raise ValueError("The song page is too large to import.")
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    if source == "Chordie":
        content = _find(parser.root, lambda node: "song-sheet" in _classes(node))
        missing = "No Chordie chords/lyrics sheet was found on this page."
    else:
        content = _find(parser.root, lambda node: "lyrics-content" in _classes(node))
        if content is None:
            content = _find(parser.root, lambda node: "lyrics-content-container" in _classes(node))
        missing = "No StudioMaj7 chords/lyrics sheet was found on this page."
    if content is None:
        raise ValueError(missing)
    lines = _chordie_rows(content) if source == "Chordie" else _sheet_rows(content)
    if (
        len(lines) > MAX_SHEET_LINES
        or sum(len(line["chords"]) for line in lines) > MAX_SHEET_CHORDS
    ):
        raise ValueError("The song sheet contains too many lines or chords to import.")
    if not lines or not any(
        line["chords"] or line["text"] for line in lines if not line.get("section")
    ):
        raise ValueError(f"This {source} song sheet is empty.")
    heading = _find(parser.root, lambda node: node.tag == "h1")
    title = re.sub(r"\s+", " ", _plain(heading)).strip() if heading else f"{source} song"
    return {
        "status": "linked",
        "source": source,
        "source_url": canonical,
        "title": title,
        "text": "\n".join(line["text"] for line in lines),
        "lines": lines,
        "segments": [],
        "language": None,
    }


class _SongRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, song_url(newurl))


def fetch_song_sheet(url: str) -> dict:
    """Fetch only an explicitly supplied public song, with bounded reads."""
    canonical, source = _song_target(url)
    request = Request(
        canonical,
        headers={
            "User-Agent": "Rhythmokie/0.1 (+local song-sheet import)",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Encoding": "identity",
        },
    )
    try:
        with build_opener(_SongRedirects()).open(request, timeout=TIMEOUT_SECONDS) as response:
            final_url = song_url(response.geturl())
            content_type = response.headers.get_content_type()
            if content_type not in ("text/html", "application/xhtml+xml"):
                raise ValueError("The song link did not return an HTML song sheet.")
            raw = response.read(MAX_PAGE_BYTES + 1)
            if len(raw) > MAX_PAGE_BYTES:
                raise ValueError("The song page is too large to import.")
            encoding = response.headers.get_content_charset() or "utf-8"
            page = raw.decode(encoding)
    except HTTPError as error:
        raise ValueError(f"{source} could not load this song (HTTP {error.code}).") from error
    except (URLError, OSError) as error:
        raise ValueError(f"Cannot reach {source}. Check the connection and try again.") from error
    except (UnicodeError, LookupError) as error:
        raise ValueError(f"The {source} page has an unsupported text encoding.") from error
    return parse_song_page(page, final_url)
