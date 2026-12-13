"""Single-use browser setup. Loopback only, with a private address per launch."""

import html, json, os, secrets, shutil, socket, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from first_run import desktop_environment
from nwp_workstation.core import load_installations
import solver_setup as solver

ROOT = Path(__file__).resolve().parent
BIN = desktop_environment() / "bin"
PREFS = Path.home() / ".config/nwp-workstation/forecast.json"


def ready():
    return (BIN / "nwp").is_file() and subprocess.run(
        [
            BIN / "python",
            "-c",
            "import fastapi,netCDF4,metpy,mcp,uvicorn,nwp_workstation",
        ],
        capture_output=True,
    ).returncode == 0


def choose_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def available():
    load_installations()
    saved = json.loads(PREFS.read_text()) if PREFS.is_file() else {}
    selected = {}
    for key, p in solver.paths().items():
        for value in [saved.get(key), os.getenv(key), str(p)]:
            if value and Path(value).is_absolute():
                try:
                    solver.validate(key, Path(value))
                except ValueError:
                    continue
                selected[key] = value
                break
    return selected


def prepare(form, notify):
    if form.get("mode") == ["install"]:
        if form.get("consent") != ["yes"]:
            raise ValueError("Review the software and download size first.")
        paths = solver.install(notify)
    elif form.get("mode") == ["existing"]:
        paths = {}
        for key in solver.PROBES:
            path = Path(form.get(key, [""])[0]).expanduser()
            if not path.is_absolute():
                raise ValueError("Enter an absolute Linux path for " + key)
            solver.validate(key, path)
            paths[key] = str(path.resolve())
        if solver.supported():
            required = ["python3-venv", "ca-certificates"]
            if not shutil.which("mpirun"):
                required.append("openmpi-bin")
            if solver.missing(required):
                if form.get("packages") != ["yes"]:
                    raise ValueError(
                        "Select Install missing Ubuntu packages to proceed."
                    )
                solver.dependencies(required, notify)
    else:
        raise ValueError("Choose an installation option")
    if not shutil.which("mpirun"):
        raise ValueError("Missing MPI runtime")
    if not ready():
        notify("Installing workstation packages in an isolated Python environment")
        subprocess.run(
            [sys.executable, "first_run.py", "agent", "--yes", "--desktop"], check=True
        )
    if form.get("save"):
        PREFS.parent.mkdir(parents=True, exist_ok=True)
        tmp = PREFS.with_suffix("." + secrets.token_hex(8) + ".tmp")
        with tmp.open("x") as f:
            json.dump(paths, f)
        tmp.replace(PREFS)
    return paths


def launch(paths):
    port = choose_port()
    session = secrets.token_urlsafe()
    child = subprocess.Popen(
        [BIN / "nwp", "start", "--port", str(port)],
        env={**os.environ, **paths, "NWP_DESKTOP_KEY": session},
    )
    for _ in range(180):
        if child.poll() is not None:
            raise ValueError("Workstation exited during startup.")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return child, f"http://127.0.0.1:{port}/#forecast={session}"
        except OSError:
            time.sleep(0.5)
    child.terminate()
    child.wait()
    raise ValueError("Workstation startup timed out. Check available memory.")


def page():
    found = available()
    fields = ""
    for key, items in solver.PROBES.items():
        fields += f'<label>{key} · directory containing {items[0]}<input type="text" required name="{key}" value="{html.escape(found.get(key, ""))}"></label>'
    auto = solver.supported()
    missing = solver.missing(solver.PACKAGES) if auto else []
    count = len(found)
    free = shutil.disk_usage(Path.home()).free // 2**30
    info = f"{count} of 3 folders detected · {free} GiB free in Linux home · Python {sys.version.split()[0]}"
    if missing:
        info += " · Missing packages: " + ", ".join(missing)
    return (
        (ROOT / "setup.html")
        .read_text(encoding="utf8")
        .replace("@INFO@", html.escape(info))
        .replace("@AUTO@", "" if auto else "hidden")
        .replace("@UNSUPPORTED@", "hidden" if auto else "")
        .replace("@SHOW@", "open" if count == 3 or not auto else "")
        .replace("@FIELDS@", fields)
        .encode()
    )


def main():
    if sys.version_info < (3, 11):
        sys.exit("Install Python 3.11 or newer.")
    os.chdir(ROOT)
    token = secrets.token_urlsafe(32)
    state = {"stage": "Ready"}
    child = None
    done = False

    def notify(message):
        state["stage"] = message

    def work(form):
        nonlocal child
        try:
            paths = prepare(form, notify)
            notify("Opening your forecast workspace")
            child, url = launch(paths)
            state["url"] = url
        except Exception as exc:
            state["error"] = (
                str(exc)
                + " · Check available space and connectivity. Build log: "
                + str(solver.BASE / "build.log")
            )

    class Setup(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def valid(self):
            return self.headers.get("Host") == origin[7:] and self.path == "/" + token

        def reply(self, content, mime="application/json"):
            self.send_response(200)
            for k, v in {
                "Cache-Control": "no-store",
                "Referrer-Policy": "same-origin",
                "X-Frame-Options": "DENY",
                "Content-Type": mime + "; charset=utf-8",
                "Content-Length": str(len(content)),
            }.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if not self.valid():
                return self.send_error(403)
            self.reply(page(), "text/html")

        def do_POST(self):
            nonlocal done
            if not self.valid() or self.headers.get("Origin") != origin:
                return self.send_error(403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size < 16384:
                    return self.send_error(400)
                form = parse_qs(self.rfile.read(size).decode())
                if "mode" in form and (not state.get("started") or "error" in state):
                    state.clear()
                    state.update(stage="Checking dependencies", started=True)
                    threading.Thread(target=work, args=(form,), daemon=True).start()
                result = state.copy()
                self.reply(json.dumps(result).encode())
                if "url" in result:
                    done = True
            except (ValueError, OSError):
                self.send_error(400)

    with HTTPServer(("127.0.0.1", 0), Setup) as server:
        origin = "http://127.0.0.1:" + str(server.server_port)
        url = origin + "/" + token
        if shutil.which("explorer.exe"):
            subprocess.Popen(["explorer.exe", url])
        elif not webbrowser.open(url):
            sys.exit("Unable to open the default browser.")
        while not done:
            server.handle_request()
    return child.wait()


if __name__ == "__main__":
    sys.exit(main())
