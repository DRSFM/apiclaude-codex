"""Expose the existing SJTU Overleaf MCP to AnyRouter Desktop over stdio.

The desktop's HTTP client sends environment placeholders as literal headers.
Only this child reads the shared token. No listener, token file or redirect.
"""
from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    # Desktop starts this helper with -I. Only load modules beside the installed script.
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from apiagent import clean_hidden_prefix


HOST = "latexpro.sjtu.edu.cn"
TOKEN_ENV = "SJTU_LATEXPRO_GIT_TOKEN"


def project_path(home: Path) -> str | None:
    """Require matching, enabled official and public definitions on every run."""
    try:
        import tomllib

        agy = json.loads((home / ".gemini/config/mcp_config.json").read_text(encoding="utf-8-sig"))
        public = tomllib.loads((home / ".agents/mcp/shared-config.toml").read_text(encoding="utf-8-sig"))
        server = public["mcp_servers"]["overleaf"]
        url = server["url"]
        match = re.fullmatch(r"https://" + re.escape(HOST) + r"(/project/[0-9a-fA-F]{24}/mcp)", url)
        if (not match or server.get("enabled", True) is not True
                or set(server) - {"url", "enabled", "bearer_token_env_var"}
                or server.get("bearer_token_env_var") != TOKEN_ENV):
            return None
        # Don't accidentally discard a new permission restriction or copy a literal token.
        if agy["mcpServers"]["overleaf"] != {
            "url": url, "headers": {"Authorization": f"Bearer ${{{TOKEN_ENV}}}"}
        }:
            return None
        return match[1]
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def exchange(path: str, headers: dict[str, str], request: dict) -> dict | None:
    """The project endpoint returns JSON for requests and 202 for notifications."""
    conn = http.client.HTTPSConnection(HOST, timeout=180)
    try:
        conn.request("POST", path, json.dumps(request).encode(), headers)
        response = conn.getresponse()
        if response.status not in (200, 202):
            raise ValueError("Overleaf rejected the request")
        if "id" not in request:
            return None
        if response.status != 200:
            raise ValueError("Missing MCP response")
        message = json.load(response)
        if not isinstance(message, dict) or message.get("id") != request["id"]:
            raise ValueError("Unexpected MCP response")
        if request.get("method") == "initialize" and "result" in message:
            headers["MCP-Protocol-Version"] = message["result"]["protocolVersion"]
            if session := response.getheader("Mcp-Session-Id"):
                headers["Mcp-Session-Id"] = session
        return message
    finally:
        conn.close()


def serve(home: Path) -> int:
    path = project_path(home)
    token = clean_hidden_prefix(os.environ.get(TOKEN_ENV, ""))
    if not path or not token or not token.isascii() or not token.isprintable():
        print("Missing or mismatched Overleaf configuration or environment.", file=sys.stderr)
        return 1
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "Authorization": "Bearer " + token}
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
                return 1
        except ValueError:
            return 1
        try:
            reply = exchange(path, headers, request)
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            # Do not log response bodies, headers or exception text. Never replay a write.
            if "id" not in request:
                continue
            reply = {"jsonrpc": "2.0", "id": request["id"],
                     "error": {"code": -32000, "message": "Overleaf MCP request failed."}}
        if reply is not None:
            print(json.dumps(reply), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(serve(Path(sys.argv[1])))
