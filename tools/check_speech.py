"""Paketlenmiş motorda sesten altyazıyı baştan sona sınar (GitHub Actions ve elle deneme için).

    python tools/check_speech.py <altyazi-server> <ses dosyası> <beklenen sözcük> [...]

Ses yerel bir sunucudan verilir; bileşenler ve "Hızlı" model gerçek adreslerinden indirilir.
"""

import functools
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

LIMIT = 600


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> int:
    server, audio, expected = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3:]
    files = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(audio.parent)))
    threading.Thread(target=files.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        data = Path(folder)
        (data / "settings.json").write_text('{"auto_update": false, "update_notice": false}')
        process = subprocess.Popen(
            [str(server), "--serve", "--exit-with-stdin", "--token", "t"], text=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            env={**os.environ, "ALTYAZI_DATA_DIR": folder, "ALTYAZI_DOWNLOAD_DIR": str(data / "out")},
        )
        try:
            base = process.stdout.readline().split("/?")[0]

            def call(path, body=None):
                request = urllib.request.Request(
                    base + path, None if body is None else json.dumps(body).encode(), {"X-App-Token": "t"})
                with urllib.request.urlopen(request, timeout=60) as response:
                    return json.load(response)

            video = call("/api/info", {"url": f"http://127.0.0.1:{files.server_port}/{audio.name}"})
            call("/api/speech/start", {"id": video["id"], "model": "base"})
            started, step = time.monotonic(), None
            while time.monotonic() - started < LIMIT:
                job = call("/api/speech")["job"]
                if job["step"] != step:
                    step = job["step"]
                    print(f"{time.monotonic() - started:5.0f} s  {step}", flush=True)
                if job["state"] != "running":
                    break
                time.sleep(1)
            print(f"{time.monotonic() - started:5.0f} s  {job['state']} {job['error'] or ''}", flush=True)
            if job["state"] != "finished":
                return 1
            track = next(t for t in job["result"]["tracks"] if t["kind"] == "speech")
            saved = call("/api/download", {"id": video["id"], "track": track["key"], "format": "txt"})
            text = Path(saved["path"]).read_text("utf-8")
            print(text)
            missing = [word for word in expected if word.lower() not in text.lower()]
            if missing:
                print("eksik:", missing)
            return 1 if missing else 0
        finally:
            process.stdin.close()
            process.wait(20)


if __name__ == "__main__":
    sys.exit(main())
