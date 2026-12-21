"""Optional foreground multi-protocol endpoint. Loopback only."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import secrets

import protocols
import sessions
from dotnative import DotError


class LocalServer(HTTPServer):
    auth: bytes
    state: sessions.Sessions

    def service_actions(self):
        self.state.expire()


class Handler(BaseHTTPRequestHandler):
    server: LocalServer
    timeout = 15

    def log_message(self, format, *args):
        pass

    def respond(self, status, value, stream=False):
        if stream and self.path != "/v1/chat/completions":
            anthropic = self.path == "/v1/messages"
            frames = []
            for index, event in enumerate(protocols.events(value, anthropic)):
                if not anthropic:
                    event["sequence_number"] = index
                frames.append(
                    "event: " + event["type"] + "\ndata: " + json.dumps(event) + "\n\n"
                )
            data = "".join(frames).encode()
        else:
            data = json.dumps(value).encode()
        if stream and self.path == "/v1/chat/completions":
            data = b"data: " + data + b"\n\ndata: [DONE]\n\n"
        self.send_response(status)
        self.send_header(
            "Content-Type", "text/event-stream" if stream else "application/json"
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_request(self):
        auth = self.headers.get("Authorization", "").encode()
        if self.path == "/v1/messages" and not auth:
            auth = b"Bearer " + self.headers.get("x-api-key", "").encode()
        if self.headers.get("Origin") or not secrets.compare_digest(
            auth, self.server.auth
        ):
            return self.respond(401, {"error": {"message": "Unauthorized"}})
        if self.command == "GET" and self.path == "/v1/models":
            return self.respond(
                200,
                {
                    "object": "list",
                    "data": [
                        {"id": "dot-native", "object": "model", "owned_by": "local"}
                    ],
                },
            )
        if self.command == "DELETE" and self.path == "/v1/session":
            try:
                self.server.state.reset(sessions.label(self.headers))
            except ValueError:
                return self.respond(
                    400, {"error": {"message": "Named session required"}}
                )
            return self.respond(200, {"reset": True})
        if self.command != "POST" or self.path not in (
            "/v1/chat/completions",
            "/v1/messages",
            "/v1/responses",
        ):
            return self.respond(404, {"error": {"message": "Unknown endpoint"}})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 12000000 or self.headers.get("Transfer-Encoding"):
                raise ValueError()
            request = json.loads(self.rfile.read(size))
            if request["model"] != "dot-native" or request.get("n", 1) != 1:
                raise ValueError()
            stream = request.get("stream", False)
            if not isinstance(stream, bool):
                raise ValueError()
            chat = self.path == "/v1/chat/completions"
            anthropic = self.path == "/v1/messages"
            args = request if chat else protocols.translate(request, anthropic)
            value = self.server.state.complete(sessions.label(self.headers), args)
            if not chat:
                value = protocols.encode(value, anthropic)
        except DotError as exc:
            return self.respond(400, {"error": {"message": str(exc)}})
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            return self.respond(
                400, {"error": {"message": "Invalid or unsupported request"}}
            )
        except Exception:
            return self.respond(
                502,
                {
                    "error": {
                        "message": "Dot unavailable; check delivery before retrying"
                    }
                },
            )
        self.respond(200, value, stream)

    do_GET = do_POST = do_DELETE = handle_request


def server(key, port=8791):
    if not key.isascii() or len(key.strip()) < 32 or not key.isprintable():
        raise ValueError(
            "Set DOT_ADAPTER_KEY to a private random key of at least 32 ASCII characters"
        )
    http = LocalServer(("127.0.0.1", port), Handler)
    http.state = sessions.Sessions()
    http.auth = ("Bearer " + key).encode()
    return http


if __name__ == "__main__":
    with server(os.environ.pop("DOT_ADAPTER_KEY", "")) as http:
        http.serve_forever()
