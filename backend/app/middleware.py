"""Protections applied to every request and reply."""

import json

MAX_BODY_BYTES = 64 * 1024  # the biggest real request is a few hundred bytes


class RequestTooLarge(Exception):
    pass


class LimitRequestSize:
    """Refuses oversized requests, whether or not they announce their size, before they fill memory."""

    def __init__(self, app, limit: int = MAX_BODY_BYTES):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > self.limit:
            return await self._refuse(send)

        received = 0
        started = False

        async def counting_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.limit:
                    raise RequestTooLarge
            return message

        async def tracking_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except RequestTooLarge:
            if not started:
                await self._refuse(send)

    async def _refuse(self, send):
        body = json.dumps({"detail": "That request is too large."}).encode()
        await send({"type": "http.response.start", "status": 413, "headers": [
            (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


class SecurityHeaders:
    """Tells browsers not to guess file types, not to be framed, not to keep API replies, and what a page may load."""

    def __init__(self, app, content_security_policy=None, hsts=False):
        self.app = app
        self.content_security_policy = content_security_policy
        self.hsts = hsts

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        is_api = scope["path"].startswith("/api/")

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                present = {name.lower() for name, _ in headers}
                extra = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
                         (b"referrer-policy", b"no-referrer")]
                if is_api:
                    extra.append((b"cache-control", b"no-store"))
                elif self.content_security_policy:
                    extra.append((b"content-security-policy", self.content_security_policy.encode()))
                if self.hsts:  # only when the site is reached over HTTPS
                    extra.append((b"strict-transport-security", b"max-age=31536000"))
                headers.extend(pair for pair in extra if pair[0] not in present)
            await send(message)

        await self.app(scope, receive, send_with_headers)
