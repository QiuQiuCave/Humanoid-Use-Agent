"""Optional user-selected multimodal Chat Completions transport. No default endpoint."""

import base64
import json
import os
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .action import schema
from .agent import Request as Decision


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Chat:
    """Send a single public request per decision to the explicitly configured model."""

    def __init__(self):
        self.endpoint = os.getenv("HUA_CHAT_URL", "")
        self.model = os.getenv("HUA_CHAT_MODEL", "")
        parts = urlsplit(self.endpoint)
        local = parts.scheme == "http" and parts.hostname in ("127.0.0.1", "::1", "localhost")
        if not self.model or not parts.hostname or (parts.scheme != "https" and not local):
            raise ValueError("set HUA_CHAT_MODEL and HUA_CHAT_URL (HTTPS or loopback)")
        if parts.username or parts.password or parts.fragment or parts.query:
            raise ValueError("use a plain endpoint URL and pass credentials via HUA_CHAT_KEY")
        self.http = build_opener(_NoRedirect)

    def respond(self, request: Decision) -> str:
        content = [{"type": "text", "text": request.prompt[len(request.system) :]}]
        for image in request.rgb:
            url = "data:image/png;base64," + base64.b64encode(image).decode("ascii")
            content.append({"type": "image_url", "image_url": {"url": url}})
        packet = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": content},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "hua_decision",
                    "strict": True,
                    "schema": schema(json.loads(request.payload)["body"]),
                },
            },
        }
        headers = {"Content-Type": "application/json"}
        if key := os.getenv("HUA_CHAT_KEY"):
            headers["Authorization"] = "Bearer " + key
        wire = Request(self.endpoint, data=json.dumps(packet).encode(), headers=headers)
        with self.http.open(wire, timeout=240) as result:
            raw = json.load(result)["choices"][0]["message"]["content"]
        if not isinstance(raw, str):
            raise ValueError("the model did not return text")
        return raw
