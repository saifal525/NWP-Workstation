"""Single-use, loopback-only desktop setup for trusted solver installations."""

import html
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from nwp_workstation.core import load_installations

ROOT = Path(__file__).resolve().parent
from first_run import desktop_environment

BIN = desktop_environment() / "bin"
FIELDS = {
    "WRF_ROOT": "main/wrf.exe",
    "WPS_ROOT": "geogrid.exe",
    "WPS_GEOG": "topo_gmted2010_30s/index",
}
PREFS = Path.home() / ".config/nwp-workstation/forecast.json"


def ready():
    return (BIN / "nwp").is_file() and subprocess.run(
        [BIN / "python", "-c", "import fastapi,netCDF4,metpy,mcp,uvicorn"],
        capture_output=True,
    ).returncode == 0


def choose_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    if sys.version_info < (3, 11):
        sys.exit("Install Python 3.11 or newer with venv.")
    os.chdir(ROOT)
    load_installations()
    saved = json.loads(PREFS.read_text()) if PREFS.is_file() else {}
    token = secrets.token_urlsafe(32)
    installed = ready()
    child = None

    def page(error=""):
        inputs = ""
        for key, probe in FIELDS.items():
            value = saved.get(key, os.getenv(key, ""))
            inputs += f'<label>{key} · folder containing {probe}<input required name="{key}" value="{html.escape(value)}"></label>'
        checks = (
            "MPI found"
            if shutil.which("mpirun")
            else "Missing mpirun. Install a compatible MPI runtime."
        )
        action = (
            "Open workstation"
            if installed
            else "Install Python packages from PyPI and open"
        )
        return f"""<!doctype html><meta charset="utf-8"><title>Forecast setup</title>
        <style>body{{font:17px/1.5 system-ui;color:#16364c;background:#f1f6fa;max-width:680px;margin:6vh auto;padding:20px}}
        input,button{{font:inherit;box-sizing:border-box;padding:10px;border-radius:6px;border:1px solid #83a7b5}}
        input:not([type]){{display:block;width:100%;margin:4px 0 16px}}button{{background:#006e68;color:white;display:block;margin-top:20px}}</style>
        <b>NWP Workstation / Forecast setup</b><h1>Connect your weather models</h1>
        <p>{checks} · Python {sys.version.split()[0]} · {shutil.disk_usage(Path.home()).free // 2**30} GiB free in home</p>
        <p>Enter trusted Linux paths only. These programs run with your user privileges. Bring your own WRF, WPS and static geography. See docs/wrf.md in the download.</p>
        <strong role="alert">{html.escape(error)}</strong>
        <form method="post" onsubmit="this.querySelector('button').disabled=true;document.querySelector('strong').textContent='Preparing your environment. First installation can take several minutes. Keep this page open.'">
        {inputs}<label><input type="checkbox" name="save"> Remember these folders for this launcher</label>
        <button>{action}</button></form>""".encode()

    class Setup(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def valid(self):
            return self.headers.get("Host") == origin[7:] and self.path == "/" + token

        def show(self, error=""):
            content = page(error)
            self.send_response(200)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if not self.valid():
                return self.send_error(403)
            self.show()

        def do_POST(self):
            nonlocal child
            if not self.valid() or self.headers.get("Origin") != origin:
                return self.send_error(403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size < 16384:
                    return self.send_error(400)
                form = parse_qs(self.rfile.read(size).decode())
                paths = {}
                for key, probe in FIELDS.items():
                    path = Path(form.get(key, [""])[0]).expanduser()
                    if not path.is_absolute() or not (path / probe).is_file():
                        return self.show("Check " + key + " for " + probe)
                    paths[key] = str(path.resolve())
                if not shutil.which("mpirun"):
                    return self.show("Missing mpirun")
                if not installed:
                    subprocess.run(
                        [sys.executable, "first_run.py", "agent", "--yes", "--desktop"],
                        check=True,
                    )
                if "save" in form:
                    PREFS.parent.mkdir(parents=True, exist_ok=True)
                    with PREFS.with_suffix(".tmp").open("x") as f:
                        json.dump(paths, f)
                    PREFS.with_suffix(".tmp").replace(PREFS)
                port = choose_port()
                session = secrets.token_urlsafe()
                child = subprocess.Popen(
                    [BIN / "nwp", "start", "--port", str(port)],
                    env={**os.environ, **paths, "NWP_DESKTOP_KEY": session},
                )
                for _ in range(180):
                    if child.poll() is not None:
                        break
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=1):
                            break
                    except OSError:
                        time.sleep(0.5)
                else:
                    child.terminate()
                    child.wait()
                if child.poll() is not None:
                    child = None
                    return self.show(
                        "Startup failed. Check the Python environment and local disk."
                    )
                self.send_response(303)
                self.send_header(
                    "Location", f"http://127.0.0.1:{port}/#forecast={session}"
                )
                self.end_headers()
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                self.show(
                    "Check Python 3.11+, venv, PyPI connectivity and paths. " + str(exc)
                )

    with HTTPServer(("127.0.0.1", 0), Setup) as server:
        origin = "http://127.0.0.1:" + str(server.server_port)
        url = origin + "/" + token
        print("Opening forecast setup", flush=True)
        if shutil.which("explorer.exe"):
            subprocess.Popen(["explorer.exe", url])
        else:
            webbrowser.open(url)
        while child is None:
            server.handle_request()
    return child.wait()


if __name__ == "__main__":
    sys.exit(main())
