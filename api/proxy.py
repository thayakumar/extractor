"""GET /api/proxy?url=<image-url> → proxied image bytes (CORS bypass)."""

import http.client
import re
from http.server import BaseHTTPRequestHandler

IMAGE = re.compile(r"https://online\.anyflip\.com(/[A-Za-z0-9_-]{1,80}/[A-Za-z0-9_-]{1,80}/files/(?:large|mobile)/[A-Za-z0-9_-]{1,160}\.(?:webp|jpe?g|png))")


def _try_fetch(url):
    match = IMAGE.fullmatch(url)
    if not match:
        raise ValueError("Invalid image")
    conn = http.client.HTTPSConnection("online.anyflip.com", timeout=10)
    try:
        conn.request("GET", match[1], headers={"Accept": "image/webp,image/jpeg,image/png"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Image unavailable")
        mime = response.getheader("Content-Type", "").split(";")[0]
        if mime not in ("image/webp", "image/jpeg", "image/png"):
            raise ValueError("Unsupported type")
        data = response.read(4194305)
        if not data or len(data) > 4194304:
            raise ValueError("Unsupported size")
        return data, mime
    finally:
        conn.close()


def _fallback_url(url):
    """If /files/large/ fails, try /files/mobile/ (Lofter1 approach)."""
    if "/files/large/" in url:
        alt = url.replace("/files/large/", "/files/mobile/")
        if alt.endswith(".webp"):
            alt = alt[:-5] + ".jpg"
        return alt
    return None


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        from urllib.parse import urlparse, parse_qs

        qs = parse_qs(urlparse(self.path).query)
        url = qs.get("url", [None])[0]

        if not url or not IMAGE.fullmatch(url):
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Bad request")
            return

        try:
            data, content_type = _try_fetch(url)
        except Exception:
            fallback = _fallback_url(url)
            if fallback:
                try:
                    data, content_type = _try_fetch(fallback)
                except Exception as e:
                    self.send_response(502)
                    self.end_headers()
                    self.wfile.write(b"Upstream fetch failed")
                    return
            else:
                self.send_response(502)
                self.end_headers()
                self.wfile.write(b"Upstream fetch failed")
                return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)
