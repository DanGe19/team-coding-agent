"""
http.request - a tiny HTTP client for probing the dev server.

Lets the reviewer verify a spec rule by sending its own request instead of
trusting the coder's tests. Localhost only.
"""
import json
import urllib.request
import urllib.error
from typing import Any, Dict

from ..tool import Tool, ToolArgument
from ..env import AgentEnvironment

MAX_BODY = 4000


class HttpRequestTool(Tool):
    def __init__(self):
        super().__init__("http.request")
        self.schema.register_argument(ToolArgument("method", "GET, POST, PUT, PATCH or DELETE", True, str))
        self.schema.register_argument(ToolArgument("path", "Path on the dev server, e.g. /api/items?x=1", True, str))
        self.schema.register_argument(ToolArgument("body", "JSON body (object) for POST/PUT/PATCH", False, dict))
        self.port = 3000
        self.timeout = 10

    def initialize(self, env: AgentEnvironment):
        port = env.get_config_value("server.port")
        if port:
            self.port = int(port)

    def description(self) -> str:
        return """`http.request` - Send one HTTP request to the running dev server (http://localhost:3000) and \
see the status code and response body. Arguments: `method` (GET/POST/PUT/PATCH/DELETE), `path` (e.g. "/api/items"), \
optional `body` (JSON object). Use it to check spec rules yourself: exact status codes, field names, \
formats, validation errors. The server must be running (`npm.start`)."""

    def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        method = str(input.get("method", "GET")).upper()
        path = str(input.get("path", "/"))
        if not path.startswith("/"):
            path = "/" + path
        url = f"http://localhost:{self.port}{path}"
        data = None
        headers = {"Accept": "application/json, text/html;q=0.9, */*;q=0.8"}
        if input.get("body") is not None and method in ("POST", "PUT", "PATCH", "DELETE"):
            data = json.dumps(input["body"]).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status, ctype, raw = resp.status, resp.headers.get("Content-Type", ""), resp.read()
        except urllib.error.HTTPError as e:
            status, ctype, raw = e.code, e.headers.get("Content-Type", ""), e.read()
        except Exception as e:
            return {"ok": False, "data": None, "error": f"request failed: {e} (is the server running?)"}
        text = raw.decode("utf-8", errors="replace")
        body: Any = text
        if "json" in ctype:
            try:
                body = json.loads(text)
            except Exception:
                pass
        if isinstance(body, str) and len(body) > MAX_BODY:
            body = body[:MAX_BODY] + f"... [truncated, {len(text)} chars total]"
        return {"ok": True, "data": {"status": status, "content_type": ctype, "body": body}, "error": None}
