"""One explicitly provided question in, a validated dry run out."""

from urllib.parse import urlsplit
import urllib.request, os, json
from .core import Recipe


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirect refused")


def suggest(question, remote=False):
    base = os.getenv("NWP_AI_BASE", "http://127.0.0.1:8000/v1").rstrip("/")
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
    instructions = "Return only a JSON object with start (UTC YYYY-MM-DDTHHZ), lat, lon in degrees, spacing (array of integer metres with adjacent ratio 3), hours (multiple of 6). Use only values supplied. If any are missing return {}."
    headers = {"Content-Type": "application/json"}
    if key := os.getenv("NWP_AI_KEY"):
        headers["Authorization"] = "Bearer " + key
    body = dict(
        model=os.environ["NWP_AI_MODEL"],
        messages=[
            dict(role="system", content=instructions),
            dict(role="user", content=question),
        ],
        temperature=0.1,
    )
    req = urllib.request.Request(
        base + "/chat/completions", json.dumps(body).encode(), headers
    )
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with client.open(req, timeout=60) as resp:
        content = json.loads(resp.read(65536))["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("The model did not return JSON text")
    data = json.loads(content)
    if not isinstance(data, dict) or set(data) != {
        "start",
        "lat",
        "lon",
        "spacing",
        "hours",
    }:
        raise ValueError("Incomplete model proposal")
    return Recipe(**data).plan()
