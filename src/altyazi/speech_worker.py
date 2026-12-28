"""Ses tanımayı ayrı bir süreçte yürütür (``altyazi-server --speech-worker``).

Ayrı süreç olması, işin hemen durdurulabilmesini, belleğin iş bitince geri verilmesini ve yerel
kitaplıklardaki bir çökmenin programı düşürmemesini sağlar. Ayarlar standart girdiden tek satır
JSON olarak okunur, sonuçlar standart çıktıya satır satır JSON olarak yazılır. Standart girdi
kapanınca (iptal ya da programın kapanması) süreç kendini bitirir.
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import types


def _stdlib_for_packages() -> None:
    """Hiç çağrılmaz. Sonradan indirilen paketlerin kullandığı standart kitaplık modüllerini
    PyInstaller'ın pakete katması için adlarıyla sayar."""
    import __future__  # noqa: F401
    import ast, bisect, cmath, code, contextvars, copy, csv, dataclasses, datetime, decimal  # noqa: E401, F401
    import difflib, dis, enum, fractions, functools, getpass, gettext, glob, hashlib, inspect  # noqa: E401, F401
    import importlib.metadata, importlib.resources, itertools, logging, math, multiprocessing  # noqa: E401, F401
    import numbers, operator, pathlib, pickle, pkgutil, platform, pprint, pydoc, queue, random  # noqa: E401, F401
    import secrets, shutil, signal, statistics, string, struct, subprocess, sysconfig, tempfile  # noqa: E401, F401
    import textwrap, timeit, tokenize, traceback, typing, unittest.mock, uuid, warnings, weakref  # noqa: E401, F401
    import wave, zipfile, zlib  # noqa: E401, F401


def _emit(**message) -> None:
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def _exit_when_stdin_closes() -> None:
    try:
        while sys.stdin.buffer.read(1):
            pass
    except (OSError, ValueError):
        pass
    os._exit(0)


def _load(folder: str):
    if sys.platform == "win32":
        # build.ps1'in pakete koyduğu kitaplıklar önce yüklenir: Visual C++ kitaplıkları her
        # Windows'ta kurulu değildir; python3.dll'yi ise abi3 tekerlekleri (av, tokenizers) ister.
        for name in ("VCRUNTIME140.dll", "VCRUNTIME140_1.dll", "MSVCP140.dll", "python3.dll"):
            try:
                ctypes.CDLL(os.path.join(getattr(sys, "_MEIPASS", ""), name))
            except OSError:
                pass
    sys.path.insert(0, folder)
    # faster-whisper bu paketi yalnızca model indirmek için ister; modeli program kendisi indirir.
    sys.modules.setdefault("huggingface_hub", types.ModuleType("huggingface_hub"))
    import faster_whisper

    return faster_whisper


def run() -> int:
    try:
        config = json.loads(sys.stdin.buffer.readline())
        whisper = _load(config["packages"])
        model = whisper.WhisperModel(
            config["model"], device="cpu", compute_type="int8", cpu_threads=config["threads"], local_files_only=True
        )
        audio = whisper.decode_audio(config["audio"], sampling_rate=16000)
        # Windows'ta girdiyi bekleyen bir iş parçacığı DLL yüklenmesini kilitleyebilir; bu yüzden
        # izleme ancak bütün kitaplıklar yüklendikten sonra başlar.
        threading.Thread(target=_exit_when_stdin_closes, daemon=True).start()
        segments, info = model.transcribe(
            audio,
            language=config.get("language") or None,
            beam_size=5,
            word_timestamps=True,
            condition_on_previous_text=False,  # Müzikte aynı satırın durmadan yinelenmesini önler
            hallucination_silence_threshold=2.0,
        )
        _emit(type="info", language=info.language, duration=info.duration)
        for segment in segments:
            words = [[round(w.start * 1000), round(w.end * 1000), w.word] for w in segment.words or []]
            _emit(type="segment", start=round(segment.start * 1000), end=round(segment.end * 1000),
                  text=segment.text, words=words)
        _emit(type="done")
    except BaseException as exc:
        _emit(type="error", detail=f"{type(exc).__name__}: {exc}"[:300])
        return 1
    sys.stdout.flush()
    os._exit(0)  # Yerel kitaplıkların kapanışını beklemez
