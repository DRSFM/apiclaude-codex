"""Loopback-only Gemini gateway for Antigravity Desktop / AnyRouter."""
from __future__ import annotations

from copy import deepcopy
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading
import urllib.error
import urllib.request

from apiagy_api import BASE_URL, MODEL


# Native 2.35.2 model IDs supply both picker metadata and thinkingConfig.
# Keep the original IDs for Neon High / Carbon Medium so saved choices and
# existing conversations remain valid. Do not add an unsupported Carbon XHigh.
# Keep Neon High first: the native gateway also uses the first ID for auxiliary tasks.
GATEWAY_MODELS = (MODEL, "gemini-4-neon-low", "gemini-4-neon-medium", "gemini-4-neon-xhigh",
                  "gemini-4-carbon", "gemini-4-carbon-low", "gemini-4-carbon-high")
# Native requests use vertexModelId (the base model), not the picker ID.
UPSTREAM_MODELS = (MODEL, "gemini-4-carbon")
INTEGER_CONSTRAINTS = {"minItems", "maxItems", "minLength", "maxLength", "minProperties", "maxProperties"}
SCHEMA_MAPS = {"properties", "patternProperties", "$defs", "definitions", "dependentSchemas"}
SCHEMA_CHILDREN = {"items", "additionalProperties", "contains", "not", "if", "then", "else",
                   "propertyNames", "unevaluatedItems", "unevaluatedProperties"}
SCHEMA_LISTS = {"allOf", "anyOf", "oneOf", "prefixItems"}
MAX_BODY = 64 * 1024 * 1024


def normalize_schema(value: object) -> None:
    """Fix protobuf JSON int64 strings, without altering defaults or enum values."""
    if not isinstance(value, dict):
        return
    for name, item in list(value.items()):
        if name in INTEGER_CONSTRAINTS and isinstance(item, str) and item.isascii() and item.isdigit():
            value[name] = int(item)
        elif name in SCHEMA_MAPS and isinstance(item, dict):
            for child in item.values():
                normalize_schema(child)
        elif name in SCHEMA_CHILDREN:
            if isinstance(item, list):
                for child in item:
                    normalize_schema(child)
            else:
                normalize_schema(item)
        elif name in SCHEMA_LISTS and isinstance(item, list):
            for child in item:
                normalize_schema(child)


def compatible_request(body: dict) -> dict:
    result = deepcopy(body)
    for tool in result.get("tools", []):
        for function in tool.get("functionDeclarations", []):
            for field in ("parameters", "parametersJsonSchema"):
                normalize_schema(function.get(field))
    return result


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Gateway:
    """No request logging, persistent keys, arbitrary upstreams, or open proxy routes."""

    def __init__(self, key: str):
        self.token = secrets.token_urlsafe(32)
        self.key = key
        self.opener = urllib.request.build_opener(NoRedirects())
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def setup(self):
                super().setup()
                self.connection.settimeout(90)

            def error(self, status: int, message: str):
                body = json.dumps({"error": {"message": message}}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if (self.headers.get("Host") != gateway.address or self.headers.get("Origin")
                        or not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + gateway.token)):
                    self.error(403, "Local gateway authentication required.")
                    return
                routes = {f"/v1beta/models/{model}:{operation}" for model in UPSTREAM_MODELS
                          for operation in ("streamGenerateContent?alt=sse", "generateContent")}
                if self.path not in routes:
                    self.error(404, "This gateway only serves the configured AnyRouter models.")
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if self.headers.get("Transfer-Encoding") or not 0 < length <= MAX_BODY:
                        self.error(413, "Invalid or oversized gateway request.")
                        return
                    body = json.loads(self.rfile.read(length))
                    if not isinstance(body, dict):
                        raise ValueError
                    payload = json.dumps(compatible_request(body), ensure_ascii=False).encode("utf-8")
                except (ValueError, TypeError, AttributeError):
                    self.error(400, "Invalid Gemini request.")
                    return
                request = urllib.request.Request(BASE_URL + self.path, data=payload,
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + gateway.key,
                             "User-Agent": "apiagy-desktop/1"})
                headers_sent = False
                try:
                    with gateway.opener.open(request, timeout=90) as response:
                        chunk = response.read1(65536)
                        if not chunk:
                            self.error(502, "AnyRouter returned an empty response.")
                            return
                        self.send_response(response.status)
                        self.send_header("Content-Type", response.headers.get("Content-Type", "text/event-stream"))
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Connection", "close")
                        self.end_headers()
                        headers_sent = True
                        while chunk:
                            self.wfile.write(chunk)
                            self.wfile.flush()
                            chunk = response.read1(65536)
                except urllib.error.HTTPError as exc:
                    # Do not echo upstream bodies: they can contain request credentials.
                    self.error(exc.code if 400 <= exc.code <= 599 else 502,
                               f"AnyRouter rejected the request (HTTP {exc.code}).")
                except (OSError, urllib.error.URLError):
                    if not headers_sent:
                        self.error(502, "Could not receive a response from AnyRouter.")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.address = f"127.0.0.1:{self.server.server_port}"
        self.url = "http://" + self.address
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
