"""Serve Little Learning Club with Python's standard library."""

import argparse
import json
from dataclasses import asdict
from hashlib import sha256
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playroom import build_views, load_content


ROOT = Path(__file__).resolve().parent
JSON = "application/json; charset=utf-8"
HTML = "text/html; charset=utf-8"
JAVASCRIPT = "text/javascript; charset=utf-8"
STATIC_FILES = {
    "browser.js": JAVASCRIPT,
    "trace.js": JAVASCRIPT,
    "music.js": JAVASCRIPT,
    "style.css": "text/css; charset=utf-8",
    "manifest.webmanifest": "application/manifest+json",
    "icon.png": "image/png",
}
Resource = tuple[str, bytes]


def json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def build_resources(root: Path = ROOT) -> dict[str, Resource]:
    content = load_content(root / "content.json")
    views = build_views(content)
    payloads = {path: asdict(view) for path, view in views.items()}
    audio_files = sorted(set(content.narration.values()))

    home = views["home"]
    template = (root / "index.html").read_text(encoding="utf-8")
    page = template.replace("<!-- home -->", home.html).replace(
        'data-prompt=""', f'data-prompt="{escape(json.dumps(asdict(home.prompt)))}"'
    ).encode("utf-8")

    resources = {
        "/": (HTML, page),
        "/index.html": (HTML, page),
        "/api/offline": (JSON, json_bytes({"views": payloads, "audio": audio_files})),
    }
    resources.update(
        {f"/api/view/{path}": (JSON, json_bytes(view)) for path, view in payloads.items()}
    )
    for path, content_type in STATIC_FILES.items():
        resources[f"/{path}"] = content_type, (root / path).read_bytes()
    for path in audio_files:
        try:
            resources[f"/{path}"] = "audio/mpeg", (root / path).read_bytes()
        except FileNotFoundError as error:
            raise ValueError(f"Missing narration clip: {path}") from error

    worker = (root / "sw.js").read_bytes()
    revision = sha256(worker)
    for path, (_, body) in sorted(resources.items()):
        revision.update(path.encode("utf-8"))
        revision.update(sha256(body).digest())
    version = revision.hexdigest()[:16].encode("ascii")
    resources["/sw.js"] = JAVASCRIPT, worker.replace(b"__CLUB_REVISION__", version)
    return resources


class ClubServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], resources: dict[str, Resource]) -> None:
        self.resources = resources
        super().__init__(address, ClubHandler)


class ClubHandler(BaseHTTPRequestHandler):
    server: ClubServer

    def do_GET(self) -> None:
        self.serve_resource(include_body=True)

    def do_HEAD(self) -> None:
        self.serve_resource(include_body=False)

    def serve_resource(self, *, include_body: bool) -> None:
        try:
            path = urlsplit(self.path).path
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return

        # A request can only address generated views and explicitly bundled assets.
        resource = self.server.resources.get(path)
        if resource is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type, body = resource
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if include_body:
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # The browser cancels superseded requests during rapid navigation.
            return


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()

    try:
        resources = build_resources()
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Could not load Little Learning Club: {error}\n")

    with ClubServer((args.host, args.port), resources) as server:
        print(f"Little Learning Club is running at http://{args.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
