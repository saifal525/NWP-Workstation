import json, io, pytest
from nwp_workstation import assistant, gfs
from nwp_workstation.core import Recipe
from nwp_workstation.domain import preview


def test_domains():
    for lat in (38, -38):
        fc = preview(Recipe("2025-05-01T00Z", lat, 10, [27000, 9000]))
        rings = [f["geometry"]["coordinates"][0] for f in fc["features"]]
        assert all(r[0] == r[-1] for r in rings)
        assert min(x for x, y in rings[0]) < min(x for x, y in rings[1]) < 10
        assert min(y for x, y in rings[1]) < lat < max(y for x, y in rings[1])


def test_remote(monkeypatch):
    monkeypatch.setenv("NWP_AI_BASE", "https://example.org/v1")
    with pytest.raises(ValueError):
        assistant.suggest("plan")
    monkeypatch.setenv("NWP_AI_BASE", "http://127.0.0.1:8000/v1")
    monkeypatch.setenv("NWP_AI_MODEL", "fixture")

    class Stub:
        def open(self, req, timeout):
            content = json.dumps(
                dict(lat=38, lon=-98, start="2026-12-04T12Z", spacing=[27000], hours=6)
            )
            return io.BytesIO(
                json.dumps(dict(choices=[dict(message=dict(content=content))])).encode()
            )

    monkeypatch.setattr(assistant.urllib.request, "build_opener", lambda *args: Stub())
    assert assistant.suggest("plan")["grids"][0]["dx"] == 27000


def test_download(tmp_path, monkeypatch):
    r = Recipe("2026-12-04T12Z", 38, -98)

    class Response(io.BytesIO):
        @property
        def headers(self):
            return {"Content-Length": len(self.getvalue())}

    def request(url, timeout):
        ident = bytearray(21)
        ident[:5] = bytes([0, 0, 0, 21, 1])
        ident[12:19] = bytes([7, 234, 12, 4, 12, 0, 0])
        template = bytearray(34)
        template[:5] = bytes([0, 0, 0, 34, 4])
        template[17] = 1
        template[21] = int(url[-3:])
        return Response(
            b"GRIB"
            + bytes([0, 0, 0, 2])
            + (75).to_bytes(8, "big")
            + ident
            + template
            + b"7777"
        )

    monkeypatch.setattr(gfs.urllib.request, "urlopen", request)
    with pytest.raises(ValueError):
        gfs.fetch(r, tmp_path, 30000)
    assert len(gfs.fetch(r, tmp_path, 1)["sources"]) == 2
    with pytest.raises(ValueError):
        gfs.check(next(tmp_path.rglob("*.f006")), r, 0)
