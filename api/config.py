"""GET /api/config?url=<anyflip-url> → book metadata + page hash list."""

import json
import re
import http.client
from http.server import BaseHTTPRequestHandler


def _parse_url(url):
    m = re.fullmatch(r"https?://(?:(?:online|www)\.)?anyflip\.com/([A-Za-z0-9_-]{1,80}/[A-Za-z0-9_-]{1,80})(?:/mobile(?:/index\.html)?)?/?(?:[?#][^\s]*)?", url.strip())
    return f"https://online.anyflip.com/{m[1]}" if m else None


def _fetch(url):
    conn = http.client.HTTPSConnection("online.anyflip.com", timeout=12)
    try:
        conn.request("GET", url.removeprefix("https://online.anyflip.com"))
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Config unavailable")
        data = response.read(2097153)
        if len(data) > 2097152:
            raise ValueError("Config too large")
        return data.decode("utf-8", errors="replace")
    finally:
        conn.close()


def _extract_json(text):
    """Extract the JSON object from config.js — find first { to matching }."""
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return None
    return None


def _get_page_count(config):
    """Check multiple sources for page count (AlimulK approach)."""
    for key in ("totalPageCount", "pageCount"):
        v = config.get(key)
        if v and isinstance(v, int):
            return v
    meta = config.get("meta", {})
    for key in ("totalPageCount", "pageCount"):
        v = meta.get(key)
        if v and isinstance(v, int):
            return v
    pages = config.get("fliphtml5_pages", [])
    return len(pages)


def _clean_path(path):
    """Normalize a page path — remove backslashes, deduplicate segments."""
    path = path.replace("\\", "/")
    while "//" in path:
        path = path.replace("//", "/")
    parts = path.split("/")
    cleaned = []
    for p in parts:
        if p == "..":
            if cleaned:
                cleaned.pop()
        elif p and p != ".":
            cleaned.append(p)
    return "/".join(cleaned)


def _resolve_pages(config, base):
    """Extract and resolve page URLs from config (inspired by both repos)."""
    pages_arr = config.get("fliphtml5_pages", [])
    page_count = _get_page_count(config)

    if not 0 <= page_count <= 300 or len(pages_arr) > 300:
        raise ValueError("Page limit exceeded")
    resolved = []
    if pages_arr:
        for p in pages_arr:
            names = p.get("n", [])
            if not names:
                continue
            raw = names[0]
            cleaned = _clean_path(raw)
            if cleaned.startswith("http"):
                resolved.append(cleaned)
            elif cleaned.startswith("files/"):
                resolved.append(f"{base}/{cleaned}")
            else:
                resolved.append(f"{base}/files/large/{cleaned}")

    if not resolved:
        for i in range(1, page_count + 1):
            resolved.append(f"{base}/files/large/{i}.webp")

    for page in resolved:
        if not re.fullmatch(re.escape(base) + r"/files/(?:large|mobile)/[A-Za-z0-9_-]{1,160}\.(?:webp|jpe?g|png)", page):
            raise ValueError("Unsupported image path")
    return resolved


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        from urllib.parse import urlparse, parse_qs

        qs = parse_qs(urlparse(self.path).query)
        url = qs.get("url", [None])[0]
        if not url:
            self._json({"error": "Missing ?url= parameter"}, 400)
            return

        base = _parse_url(url)
        if not base:
            self._json({"error": "Not a valid AnyFlip URL"}, 400)
            return

        try:
            text = _fetch(f"{base}/mobile/javascript/config.js")
            config = _extract_json(text)
            if not config:
                self._json({"error": "Could not parse config.js"}, 500)
                return
        except Exception as e:
            self._json({"error": "Failed to fetch config"}, 500)
            return

        meta = config.get("meta", {})
        try:
            pages = _resolve_pages(config, base)
        except (ValueError, TypeError, AttributeError):
            self._json({"error": "Unsupported page list or more than 300 pages"}, 422)
            return
        bc = config.get("bookConfig")
        bc_title = bc.get("BookTitle", "") if isinstance(bc, dict) else ""
        title = (
            bc_title
            or meta.get("title", "")
            or config.get("bookTitle", "")
            or "flipbook"
        )

        self._json({
            "title": title,
            "pageCount": _get_page_count(config),
            "pageWidth": meta.get("pageWidth", 595),
            "pageHeight": meta.get("pageHeight", 842),
            "pages": pages,
        })

    def _json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
