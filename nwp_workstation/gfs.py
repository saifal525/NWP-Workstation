"""Operator-requested GFS acquisition. No background network calls."""

from pathlib import Path
from datetime import datetime
import shutil, os, tempfile, urllib.request, time


def sources(r):
    cycle = datetime.strptime(r.start, "%Y-%m-%dT%HZ")
    base = f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{cycle:%Y%m%d}/{cycle:%H}/atmos/"
    return {name: base + name for name in r.plan()["files"]}


def check(path, r, lead):
    """Check first GRIB2 identification and first instantaneous PDT 4.0."""
    cycle = datetime.strptime(r.start, "%Y-%m-%dT%HZ")
    with path.open("rb") as f:
        f.seek(-4, 2)
        if f.read(4) != b"7777":
            raise ValueError("Incomplete GRIB")
        f.seek(0)
        for _ in range(64):
            identified = False
            offset = f.tell()
            header = f.read(16)
            if len(header) != 16 or header[:4] != b"GRIB" or header[7] != 2:
                raise ValueError("Expected GRIB2")
            end = offset + int.from_bytes(header[8:], "big")
            if end <= offset + 37 or end > path.stat().st_size:
                raise ValueError("Invalid GRIB length")
            while f.tell() < end - 4:
                pos = f.tell()
                s = f.read(22)
                length = int.from_bytes(s[:4], "big")
                if length < 5 or pos + length > end - 4:
                    raise ValueError("Bad section")
                if s[4] == 1 and (
                    length < 21
                    or datetime(int.from_bytes(s[12:14], "big"), *s[14:19]) != cycle
                ):
                    raise ValueError("GFS cycle mismatch")
                if s[4] == 1:
                    identified = True
                if s[4] == 4 and s[7:9] == bytes(2):
                    if (
                        not identified
                        or length < 22
                        or s[17] != 1
                        or int.from_bytes(s[18:22], "big") != lead
                    ):
                        raise ValueError("GFS lead mismatch")
                    return
                f.seek(pos + length)
            f.seek(end)
    raise ValueError("No supported instantaneous field")


def fetch(r, root, budget_mib, progress=None):
    urls = sources(r)
    cap = int(os.environ.get("NWP_DOWNLOAD_MIB", "2200"))
    if not 1 <= budget_mib <= cap:
        raise ValueError("Invalid or excessive download budget")
    remaining = budget_mib * 2**20
    folder = root / r.start.replace("-", "")
    folder.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(folder).free < remaining + 2**30:
        raise ValueError("Insufficient storage")
    for i, (name, url) in enumerate(urls.items()):
        if progress:
            progress(name, budget_mib * 2**20 - remaining)
        dest = folder / name
        if dest.exists():
            check(dest, r, i * r.interval)
            continue
        for attempt in range(3):
            with tempfile.TemporaryDirectory(dir=folder) as d:
                partial = Path(d) / "forecast"
                try:
                    with (
                        urllib.request.urlopen(url, timeout=60) as src,
                        partial.open("xb") as stream,
                    ):
                        size = int(src.headers["Content-Length"])
                        if not 0 < size <= remaining:
                            raise ValueError("Download budget exceeded")
                        while block := src.read(1024**2):
                            remaining -= len(block)
                            if remaining < 0:
                                raise ValueError("Download budget exceeded")
                            stream.write(block)
                            if progress:
                                progress(name, budget_mib * 2**20 - remaining)
                    if partial.stat().st_size != size:
                        raise ValueError("Truncated response")
                    check(partial, r, i * r.interval)
                    if os.name == "nt":
                        os.rename(partial, dest)
                    else:
                        os.link(partial, dest)
                    break
                except InterruptedError:
                    raise
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(2**attempt)
    return dict(inputs=str(folder), sources=urls)
