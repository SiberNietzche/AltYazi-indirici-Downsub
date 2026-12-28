"""Ses tanımanın ilk kullanımda indirdiği dosyaların listesini (src/altyazi/speech_files.py) üretir.

Sürümler burada sabittir. Paketlerin SHA-256 özetleri PyPI'den, modellerinki Hugging Face'ten alınır;
program yalnızca listedeki özetleri tutan dosyaları kullanır. Sürüm yükseltmek için aşağıdaki
sabitleri değiştirip betiği yeniden çalıştırın: python tools/make_speech_files.py
"""

import hashlib
import json
import pprint
import urllib.request
from pathlib import Path

PACKAGES = {
    "faster-whisper": "1.2.1", "ctranslate2": "4.9.5", "tokenizers": "0.23.3",
    "av": "18.1.1", "numpy": "2.4.6", "tqdm": "4.70.2",
}
# Sistem -> tekerlek adında aranan parçalar; sırayla ilk uyan seçilir.
TARGETS = {
    "windows-x86_64": ["win_amd64"],
    "linux-x86_64": ["_x86_64.manylinux", "manylinux_2_28_x86_64"],
    "macos-arm64": ["macosx_11_0_arm64", "macosx_14_0_arm64"],
    "macos-x86_64": ["macosx_10_9_x86_64", "macosx_10_12_x86_64", "macosx_11_0_x86_64"],
}
MODELS = {
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
    "turbo": ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"),
}
# Android'de whisper.cpp kullanılır; modelleri küçültülmüş (quantized) tek dosyadır.
ANDROID_REPO = ("ggerganov/whisper.cpp", "5359861c739e955e79d9a303bcbc70fb988958b1")
ANDROID_MODELS = {"base": "ggml-base-q5_1.bin", "small": "ggml-small-q5_1.bin"}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "AltyaziIndirici-tools"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def wheel(urls: list[dict], parts: list[str]) -> dict:
    usable = [u for u in urls if u["packagetype"] == "bdist_wheel"
              and any(tag in u["filename"] for tag in ("cp311-cp311-", "-abi3-", "-py3-none-any"))]
    for part in [*parts, "-py3-none-any"]:
        for entry in usable:
            if part in entry["filename"] and "musllinux" not in entry["filename"]:
                return {"url": entry["url"], "sha256": entry["digests"]["sha256"], "size": entry["size"]}
    raise SystemExit(f"uygun tekerlek yok: {parts}")


def main() -> None:
    packages = {target: [] for target in TARGETS}
    for name, version in PACKAGES.items():
        urls = json.loads(fetch(f"https://pypi.org/pypi/{name}/{version}/json"))["urls"]
        for target, parts in TARGETS.items():
            packages[target].append(wheel(urls, parts))
    models = {}
    for key, (repo, revision) in MODELS.items():
        info = json.loads(fetch(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true"))
        files = []
        for item in info["siblings"]:
            name = item["rfilename"]
            if name.startswith(".") or name == "README.md":
                continue
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}"
            digest = (item.get("lfs") or {}).get("sha256") or hashlib.sha256(fetch(url)).hexdigest()
            files.append({"name": name, "url": url, "sha256": digest, "size": item["size"]})
        models[key] = files
    repo, revision = ANDROID_REPO
    info = json.loads(fetch(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true"))
    blobs = {item["rfilename"]: item for item in info["siblings"]}
    android = {
        key: [{"name": name, "url": f"https://huggingface.co/{repo}/resolve/{revision}/{name}",
               "sha256": blobs[name]["lfs"]["sha256"], "size": blobs[name]["size"]}]
        for key, name in ANDROID_MODELS.items()
    }
    body = '"""tools/make_speech_files.py üretir; elle değiştirmeyin."""\n\n'
    body += "PACKAGES = " + pprint.pformat(packages, width=160, sort_dicts=False) + "\n\n"
    body += "MODELS = " + pprint.pformat(models, width=160, sort_dicts=False) + "\n\n"
    body += "ANDROID_MODELS = " + pprint.pformat(android, width=160, sort_dicts=False) + "\n"
    target = Path(__file__).resolve().parent.parent / "src" / "altyazi" / "speech_files.py"
    target.write_text(body, "utf-8", newline="\n")


if __name__ == "__main__":
    main()
