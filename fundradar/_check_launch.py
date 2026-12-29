"""One-click smoke test against a temporary loopback instance. No live sources."""

import json
import re
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, Request, build_opener


def check(command=None):
    import pypdfium2

    assert pypdfium2.PdfDocument
    executable = Path(sys.executable).with_name(
        "fundradar.exe" if sys.platform == "win32" else "fundradar"
    )
    with TemporaryDirectory() as tmp:
        proc = subprocess.Popen(
            [*(command or [str(executable)]), "ui", "--port", "0", "--out", tmp],
            stdout=subprocess.PIPE,
        )
        try:
            line = proc.stdout.readline()
            match = re.search(rb"http://127\.0\.0\.1:[0-9]+", line)
            if not match:
                raise RuntimeError("FundRadar failed to start on loopback")
            url = match[0].decode()
            client = build_opener(ProxyHandler({}))
            with client.open(url, timeout=10) as response:
                markup = response.read().decode()
            token = re.search(r'name="csrf" content="([a-f0-9]+)"', markup)[1]

            def post(action):
                request = Request(
                    url + "/api/" + action,
                    data=b"{}",
                    headers={
                        "Origin": url,
                        "X-FundRadar": token,
                        "Content-Type": "application/json",
                    },
                )
                with client.open(request, timeout=15) as response:
                    return json.load(response)

            assert post("load")["first"]
            assert not post("schedule")["plan"]["enabled"]
            assert post("archive")["total"] == 0
            assert "FundRadar" in post("preview_digest")["text"]
            report = post("demo")["report"]
            assert [e["id"] for e in report["events"]] == ["a2", "b1", "a1"]
            print(
                "OK: loopback UI, history, schedule, offline report, PDFium",
                version("pypdfium2"),
            )
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    check()
