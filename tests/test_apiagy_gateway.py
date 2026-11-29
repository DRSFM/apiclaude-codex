from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import urllib.error
import urllib.request

import pytest

import apiagy_gateway as mod

urlopen = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def test_schema_compatibility_preserves_tools_and_user_values():
    schema = {"type": "OBJECT", "properties": {
        "steps": {"type": "ARRAY", "maxItems": "12", "items": {"type": "STRING", "minLength": "1"}},
        "maxItems": {"type": "STRING", "default": "12", "enum": ["12"]}},
        "default": {"maxItems": "12"}, "additionalProperties": False,
        "anyOf": [{"minProperties": "2"}], "$defs": {"named": {"maxLength": "42"}}}
    body = {"tools": [{"functionDeclarations": [{"name": "update_steps", "parameters": schema}]}],
            "contents": [{"parts": [{"text": "maxItems: 12"}]}]}
    original = json.dumps(body)
    fixed = mod.compatible_request(body)
    normalized = fixed["tools"][0]["functionDeclarations"][0]["parameters"]
    assert normalized["properties"]["steps"]["maxItems"] == 12
    assert normalized["properties"]["steps"]["items"]["minLength"] == 1
    assert normalized["anyOf"][0]["minProperties"] == 2
    assert normalized["$defs"]["named"]["maxLength"] == 42
    assert normalized["properties"]["maxItems"] == schema["properties"]["maxItems"]
    assert normalized["default"] == {"maxItems": "12"}
    assert normalized["type"] == "OBJECT" and normalized["additionalProperties"] is False
    assert fixed["contents"] == body["contents"] and json.dumps(body) == original


@contextmanager
def upstream(monkeypatch, status=200, payload=b'data: {"text":"ok"}\n\n', location=None):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(status)
            if location:
                self.send_header("Location", location)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(mod, "BASE_URL", f"http://127.0.0.1:{server.server_port}")
    try:
        yield seen
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def request(gateway, *, path=None, body=None, token=None, headers=None):
    return urllib.request.Request(gateway.url + (path or f"/v1beta/models/{mod.MODEL}:streamGenerateContent?alt=sse"),
        data=json.dumps(body or {"contents": []}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + (token or gateway.token), **(headers or {})})


@pytest.mark.parametrize("model,level", [
    ("gemini-4-neon", "LOW"), ("gemini-4-neon", "MEDIUM"), ("gemini-4-neon", "HIGH"),
    ("gemini-4-neon", "XHIGH"), ("gemini-4-carbon", "LOW"),
    ("gemini-4-carbon", "MEDIUM"), ("gemini-4-carbon", "HIGH")])
def test_streaming_forwarding_preserves_native_thinking_and_keeps_local_token_private(monkeypatch, model, level):
    with upstream(monkeypatch) as seen, mod.Gateway("synthetic-upstream") as gateway:
        body = {"tools": [{"functionDeclarations": [{"name": "a", "parameters": {"maxItems": "12"}}]}],
                "generationConfig": {"thinkingConfig": {"includeThoughts": True, "thinkingLevel": level}},
                "contents": [{"role": "model", "parts": [{"text": "prior answer", "thoughtSignature": "synthetic-signature"}]}]}
        route = f"/v1beta/models/{model}:streamGenerateContent?alt=sse"
        with urlopen(request(gateway, body=body, path=route)) as response:
            assert response.read() == b'data: {"text":"ok"}\n\n'
        path, headers, payload = seen[0]
        assert path == route
        assert headers["Authorization"] == "Bearer synthetic-upstream"
        assert gateway.token not in json.dumps(seen)
        assert payload["tools"][0]["functionDeclarations"][0]["parameters"]["maxItems"] == 12
        assert payload["generationConfig"] == body["generationConfig"]
        assert payload["contents"] == body["contents"]
    with pytest.raises(urllib.error.URLError):
        urlopen(request(gateway), timeout=1)


@pytest.mark.parametrize("options,status", [({"token": "wrong"}, 403),
    ({"headers": {"Origin": "https://untrusted.invalid"}}, 403),
    ({"headers": {"Host": "untrusted.invalid"}}, 403),
    ({"path": "/v1beta/models/other:streamGenerateContent?alt=sse"}, 404),
    ({"path": "/v1beta/models/gemini-4-carbon-xhigh:streamGenerateContent?alt=sse"}, 404),
    ({"path": "/v1beta/models/gemini-4-neon:streamGenerateContent?alt=sse&key=leak"}, 404)])
def test_loopback_gateway_rejects_untrusted_requests_before_forwarding(monkeypatch, options, status):
    with upstream(monkeypatch) as seen, mod.Gateway("synthetic-upstream") as gateway:
        with pytest.raises(urllib.error.HTTPError) as error:
            urlopen(request(gateway, **options))
        assert error.value.code == status and seen == []


@pytest.mark.parametrize("status,payload,location", [(401, b'synthetic-upstream', None),
    (302, b'redirect', 'http://127.0.0.1:9/stolen'), (200, b'', None)])
def test_errors_are_bounded_and_do_not_echo_credentials(monkeypatch, status, payload, location):
    with upstream(monkeypatch, status, payload, location) as seen, mod.Gateway("synthetic-upstream") as gateway:
        with pytest.raises(urllib.error.HTTPError) as error:
            urlopen(request(gateway))
        assert error.value.code == (401 if status == 401 else 502)
        assert b"synthetic-upstream" not in error.value.read()
        assert len(seen) == 1
