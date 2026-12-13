"""One explicitly provided question in, a validated dry run out."""

from urllib.parse import urlsplit
import urllib.request, os, json
from .core import Recipe


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirect refused")


def suggest(question, remote=False, *, port=None, model="", windows=False):
    base = os.getenv("NWP_AI_BASE", "http://127.0.0.1:8000/v1").rstrip("/")
    if port:
        base = f"http://127.0.0.1:{port}/v1"
    u = urlsplit(base)
    if u.username or u.password or u.query or u.fragment or not u.hostname:
        raise ValueError("Check endpoint")
    local = u.hostname in ("127.0.0.1", "::1")
    if (not local and (not remote or u.scheme != "https")) or u.scheme not in (
        "http",
        "https",
    ):
        raise ValueError("Remote connections require HTTPS and explicit --allow-remote")
    if not 1 <= len(question) <= 4000:
        raise ValueError("Supply a short, explicit request")
    instructions = "Return only a JSON object with start (UTC YYYY-MM-DDTHHZ), lat, lon in degrees, spacing (array of integer metres with adjacent ratio 3), hours (multiple of 6). Copy the UTC cycle exactly, including the final uppercase Z, for example 2024-01-01T00Z. Use only values supplied. If any are missing return {}."
    headers = {"Content-Type": "application/json"}
    if not port and (key := os.getenv("NWP_AI_KEY")):
        headers["Authorization"] = "Bearer " + key
    body = dict(
        model=model or os.environ["NWP_AI_MODEL"],
        messages=[
            dict(role="system", content=instructions),
            dict(role="user", content=question),
        ],
        temperature=0.1,
    )
    if port:
        properties = dict(
            start={
                "type": "string",
                "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T(00|06|12|18)Z$",
            },
            lat={"type": "number"},
            lon={"type": "number"},
            spacing={"type": "array", "items": {"type": "integer"}},
            hours={"type": "integer"},
        )
        body["response_format"] = dict(
            type="json_schema",
            json_schema=dict(
                name="forecast",
                strict=True,
                schema=dict(
                    type="object", properties=properties, additionalProperties=False
                ),
            ),
        )
    req = urllib.request.Request(
        base + "/chat/completions", json.dumps(body).encode(), headers
    )
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    if windows:
        import subprocess, platform

        if (
            not port
            or "microsoft" not in platform.release().lower()
            or type(port) is not int
            or not 1024 <= port <= 65535
        ):
            raise ValueError("Select a Windows loopback port from WSL")
        try:
            raw = subprocess.run(
                [
                    "curl.exe",
                    "-q",
                    "--noproxy",
                    "*",
                    "--fail",
                    "--silent",
                    "--max-time",
                    "90",
                    "--max-filesize",
                    "65536",
                    "-H",
                    "Content-Type: application/json",
                    "--data-binary",
                    "@-",
                    req.full_url,
                ],
                input=req.data,
                stdout=subprocess.PIPE,
                check=True,
                timeout=95,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(
                "Check Windows curl.exe, the local model server and the model ID"
            ) from exc
    else:
        with client.open(req, timeout=90) as resp:
            raw = resp.read(65536)
    content = json.loads(raw)["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("The model did not return JSON text")
    content = content.strip()
    if content.startswith("```json\n") and content.endswith("\n```"):
        content = content[8:-4]
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Expected one JSON forecast. Retry or enter the settings manually."
        ) from exc
    if not isinstance(data, dict) or set(data) != {
        "start",
        "lat",
        "lon",
        "spacing",
        "hours",
    }:
        raise ValueError("Incomplete model proposal")
    return Recipe(**data).plan()
