"""Altyazısı olmayan videolar için sesten altyazı oluşturma (isteğe bağlı).

Ses tanıma cihazın kendisinde yapılır: masaüstünde faster-whisper, Android'de uygulamaya gömülü
whisper.cpp (``SpeechEngine.java``) kullanılır. Masaüstünde gereken Python
paketleri ve model kurulum dosyasında yoktur: özellik ilk kullanıldığında PyPI'den ve Hugging
Face'ten indirilir, ``speech_files`` içindeki SHA-256 özetleriyle doğrulanır ve ayar klasöründeki
``speech`` klasöründe saklanır. Tanıma ayrı bir süreçte çalışır (bkz. ``speech_worker``).
Android'de yalnızca model indirilir. Ses hiçbir yere gönderilmez.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable
from urllib.request import Request, urlopen

from . import __version__, system
from .engine import Engine, EngineError
from .speech_files import ANDROID_MODELS, MODELS, PACKAGES
from .subtitles import Cue
from .updater import _ssl_context

PYTHON = (3, 11)  # speech_files içindeki paketlerin derlendiği Python sürümü
MAX_DURATION = 4 * 60 * 60  # saniye; ses belleğe bütünüyle açılır
MAX_CUE_CHARS = 84
MAX_CUE_MS = 6000
WORD_GAP_MS = 1200  # Sözcükler arasında bu kadar sessizlik yeni satır başlatır
SPARE_DISK = 300 * 1024 * 1024
# Whisper'ın tanıdığı diller. Kürtçe bunların arasında yoktur.
LANGUAGES = frozenset(
    "af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu ha haw he hi hr ht hu hy id "
    "is it ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn no oc pa pl ps pt ro ru sa sd "
    "si sk sl sn so sq sr su sv sw ta te tg th tk tl tr tt uk ur uz vi yi yo zh".split()
)


class Cancelled(Exception):
    pass


def root() -> Path:
    return system.data_dir() / "speech"


def _android_engine():
    """Android uygulamasındaki SpeechEngine sınıfı; başka sistemlerde ya da kitaplık yoksa None."""
    if system.PLATFORM != "android":
        return None
    try:
        from java import jclass

        engine = jclass("org.cybergah.altyazi.SpeechEngine")
        return engine if engine.available() else None
    except Exception:
        return None


def _models() -> dict:
    return ANDROID_MODELS if system.PLATFORM == "android" else MODELS


def _packages(name: str) -> list[dict]:
    return PACKAGES.get(name, [])  # Android'de kitaplıklar uygulamanın içindedir


def target() -> str | None:
    """Bu cihaza uyan paket listesinin adı; özellik burada çalışmıyorsa None."""
    if system.PLATFORM == "android":
        return "android" if _android_engine() else None
    machine = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower())
    name = f"{system.PLATFORM}-{machine}"
    if name not in PACKAGES or sys.version_info[:2] != PYTHON:
        return None
    if system.PLATFORM == "macos":
        needed = 14 if machine == "arm64" else 11  # Paketlerin istediği en düşük macOS
        if int((platform.mac_ver()[0] or "0").split(".")[0]) < needed:
            return None
    return name


def _packages_dir(name: str) -> Path:
    digest = hashlib.sha256("".join(entry["sha256"] for entry in PACKAGES[name]).encode()).hexdigest()
    return root() / f"packages-{digest[:12]}"


def _model_dir(model: str) -> Path:
    return root() / "models" / f"{model}-{_models()[model][0]['sha256'][:8]}"


def _size(entries: list[dict]) -> int:
    return sum(entry["size"] for entry in entries)


def _folder_size(folder: Path) -> int:
    total = 0
    for base, _, names in os.walk(folder):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


# İndirme --------------------------------------------------------------------
def _digest(path: Path) -> str:
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _download(entry: dict, destination: Path, advance: Callable[[int], None], cancel: threading.Event) -> None:
    """Dosyayı ``.part`` adıyla indirir, özeti tutarsa asıl adına taşır. Yarım kalan indirme sürdürülür."""
    if destination.is_file() and destination.stat().st_size == entry["size"]:
        advance(entry["size"])
        return
    partial = destination.with_name(destination.name + ".part")
    destination.parent.mkdir(parents=True, exist_ok=True)
    have = partial.stat().st_size if partial.is_file() else 0
    if have > entry["size"]:
        partial.unlink()
        have = 0
    if have < entry["size"]:
        headers = {"User-Agent": f"AltyaziIndirici/{__version__}"}
        if have:
            headers["Range"] = f"bytes={have}-"
        with urlopen(Request(entry["url"], headers=headers), timeout=60, context=_ssl_context()) as response:  # noqa: S310
            if have and response.status != 206:
                have = 0  # Sunucu kaldığı yerden sürdürmüyorsa baştan başlanır
            advance(have)
            with open(partial, "ab" if have else "wb") as handle:
                while chunk := response.read(256 * 1024):
                    if cancel.is_set():
                        raise Cancelled
                    have += len(chunk)
                    if have > entry["size"]:
                        break
                    handle.write(chunk)
                    advance(len(chunk))
    else:
        advance(have)
    if have < entry["size"]:
        raise EngineError("speech_download", detail="incomplete")  # .part kalır, sonraki deneme sürdürür
    if _digest(partial) != entry["sha256"]:
        partial.unlink(missing_ok=True)
        raise EngineError("speech_download", detail="checksum")
    partial.replace(destination)


def _unpack(wheel: Path, folder: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        for member in archive.infolist():
            path = PurePosixPath(member.filename)
            if path.is_absolute() or ".." in path.parts or "\\" in member.filename or ":" in member.filename:
                raise EngineError("speech_download", detail="bad archive")
        archive.extractall(folder)


def _need_disk(size: int) -> None:
    root().mkdir(parents=True, exist_ok=True)
    needed = size + SPARE_DISK
    if shutil.disk_usage(root()).free < needed:
        raise EngineError("speech_disk", size=round(needed / 1024**2))


def install_packages(name: str, progress: Callable[[int, int], None], cancel: threading.Event) -> Path:
    entries = _packages(name)
    if not entries:
        return root()
    final = _packages_dir(name)
    if final.is_dir():
        return final
    total = _size(entries)
    _need_disk(total * 5)  # Tekerlekler ve açılmış halleri
    downloads, temporary = root() / "downloads", root() / ".tmp-packages"
    done = 0

    def advance(count: int) -> None:
        nonlocal done
        done += count
        progress(done, total)

    wheels = []
    for entry in entries:
        wheels.append(downloads / entry["url"].rsplit("/", 1)[-1])
        _download(entry, wheels[-1], advance, cancel)
    shutil.rmtree(temporary, ignore_errors=True)
    for wheel in wheels:
        if cancel.is_set():
            raise Cancelled
        _unpack(wheel, temporary)
    for old in root().glob("packages-*"):  # Programın önceki sürümünden kalanlar
        shutil.rmtree(old, ignore_errors=True)
    temporary.rename(final)
    shutil.rmtree(downloads, ignore_errors=True)
    return final


def model_installed(model: str) -> bool:
    folder = _model_dir(model)
    return all((folder / f["name"]).is_file() and (folder / f["name"]).stat().st_size == f["size"] for f in _models()[model])


def install_model(model: str, progress: Callable[[int, int], None], cancel: threading.Event) -> Path:
    folder = _model_dir(model)
    if model_installed(model):
        return folder
    total, done = _size(_models()[model]), 0
    _need_disk(total)

    def advance(count: int) -> None:
        nonlocal done
        done += count
        progress(done, total)

    for entry in _models()[model]:
        _download(entry, folder / entry["name"], advance, cancel)
    return folder


def _default_model() -> str:
    """Belleği az telefonlarda küçük model önerilir."""
    engine = _android_engine()
    return "base" if engine and engine.memory() < 3.5e9 else "small"


# Satırlar -------------------------------------------------------------------
def build_cues(segments: list[dict]) -> list[Cue]:
    """Tanınan sözcüklerden okunabilir uzunlukta altyazı satırları oluşturur."""
    cues: list[Cue] = []

    def add(start: int, end: int, text: str) -> None:
        text = " ".join(text.split())
        if text:
            cues.append(Cue(start, max(end, start + 200), text))

    for segment in segments:
        words = segment.get("words") or []
        if not words:
            add(segment["start"], segment["end"], segment["text"])
            continue
        start, end, text = words[0][0], words[0][1], ""
        for word_start, word_end, word in words:
            full = len(text) + len(word) > MAX_CUE_CHARS or word_end - start > MAX_CUE_MS
            sentence = text.rstrip().endswith((".", "!", "?", "…", "。", "？", "！")) and len(text) > MAX_CUE_CHARS // 3
            if text and (full or sentence or word_start - end > WORD_GAP_MS):
                add(start, end, text)
                start, text = word_start, ""
            text += word
            end = word_end
        add(start, end, text)
    for current, following in zip(cues, cues[1:]):
        if following.start <= current.start:  # Süresi sıfır görünen sözcükten sonra
            following.start = current.end
            following.end = max(following.end, following.start + 200)
        elif current.end > following.start:
            current.end = following.start
    return cues


# whisper.cpp'nin konuşma dışı sesler için yazdığı satırlar: [MÜZİK ÇALIYOR], (alkış), *müzik*, ♪
_NOT_SPEECH = re.compile(r"\s*(?:\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|[♪♫\s]+)\s*")


def parse_android(data: bytes) -> tuple[str, list[dict]]:
    """speech.cpp çıktısını çözer: ilk satır dil, sonrakiler başlangıç, bitiş ve metin (sekmeyle ayrık)."""
    lines = data.decode("utf-8", "replace").split("\n")
    segments = []
    for line in lines[1:]:
        parts = line.split("\t", 2)
        if len(parts) == 3 and not _NOT_SPEECH.fullmatch(parts[2]):
            segments.append({"start": int(parts[0]), "end": int(parts[1]), "text": parts[2]})
    return lines[0].strip() or "und", segments


def _worker_command() -> tuple[list[str], dict]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--speech-worker"], dict(os.environ)
    source = str(Path(__file__).resolve().parent.parent)
    return [sys.executable, "-m", "altyazi.main", "--speech-worker"], {**os.environ, "PYTHONPATH": source}


class SpeechManager:
    """Aynı anda tek bir ses tanıma işi yürütür."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._lock = threading.Lock()
        self._job: dict | None = None
        self._cancel = threading.Event()
        self._process: subprocess.Popen | None = None

    def _running(self) -> bool:
        return self._job is not None and self._job["state"] == "running"

    def status(self) -> dict:
        name = target()
        if name is None:
            return {"supported": False}
        with self._lock:
            job = dict(self._job) if self._job else None
        return {
            "supported": True,
            "packages": 0 if not _packages(name) or _packages_dir(name).is_dir() else _size(_packages(name)),
            "models": [{"id": m, "size": _size(files), "installed": model_installed(m)} for m, files in _models().items()],
            "default": _default_model(),
            "languages": sorted(LANGUAGES),
            "job": job,
        }

    def usage(self) -> dict:
        return {"size": _folder_size(root())}

    def delete(self) -> dict:
        with self._lock:
            if self._running():
                raise EngineError("speech_busy")
            shutil.rmtree(root(), ignore_errors=True)
        return self.usage()

    def start(self, session_id: str, model: str, language: str | None) -> dict:
        name = target()
        if name is None:
            raise EngineError("speech_unsupported")
        if model not in _models() or (language and language not in LANGUAGES):
            raise EngineError("invalid_request")
        info = self._engine.speech_info(session_id)
        if info["is_playlist"]:
            raise EngineError("invalid_request")
        if info["live"]:
            raise EngineError("speech_live")
        if (info["duration"] or 0) > MAX_DURATION:
            raise EngineError("speech_too_long")
        with self._lock:
            if self._running():
                raise EngineError("speech_busy")
            self._cancel = threading.Event()
            self._job = {"id": uuid.uuid4().hex, "video": session_id, "state": "running", "step": "packages",
                         "done": 0, "total": 0, "error": None, "result": None}
            args = (self._job, self._cancel, name, model, language)
        threading.Thread(target=self._run, args=args, daemon=True).start()
        return self.status()

    def cancel(self) -> dict:
        self._cancel.set()
        engine = _android_engine()
        if engine:
            engine.cancel()
        self._stop_worker()
        return self.status()

    def _stop_worker(self) -> None:
        process = self._process
        if process is None:
            return
        try:
            process.stdin.close()  # Çalışan süreç bunu görünce kendini bitirir
        except (OSError, ValueError):
            pass
        try:
            process.wait(3)
        except subprocess.TimeoutExpired:
            process.kill()

    def _run(self, job: dict, cancel: threading.Event, name: str, model: str, language: str | None) -> None:
        def step(label: str) -> Callable[[int, int], None]:
            job.update(step=label, done=0, total=0)
            return lambda done, total: job.update(done=done, total=total)

        android = _android_engine()
        transcribe = self._transcribe_android if android else self._transcribe
        try:
            if android:
                android.prepare()
                if cancel.is_set():
                    raise Cancelled
                android.keepAlive(True)
            packages = install_packages(name, step("packages"), cancel)
            model_dir = install_model(model, step("model"), cancel)
            with tempfile.TemporaryDirectory(prefix="altyazi-ses-", ignore_cleanup_errors=True) as folder:
                audio = self._engine.download_audio(job["video"], Path(folder), step("audio"), cancel)
                if cancel.is_set():
                    raise Cancelled
                progress = step("transcribe")
                detected, segments = transcribe(packages, model_dir, audio, language, progress, cancel)
            cues = build_cues(segments)
            if not cues:
                raise EngineError("speech_empty")
            job["result"] = self._engine.add_speech(job["video"], detected, cues)
            job["state"] = "finished"
        except Exception as exc:
            if cancel.is_set() or isinstance(exc, Cancelled):
                job["state"] = "cancelled"
                return
            if isinstance(exc, EngineError):
                job["error"] = exc.payload()
            elif isinstance(exc, OSError) and job["step"] in ("packages", "model"):
                job["error"] = EngineError("speech_download", detail=str(getattr(exc, "reason", exc))[:200]).payload()
            else:
                job["error"] = EngineError("speech_failed", detail=f"{type(exc).__name__}: {exc}"[:200]).payload()
            job["state"] = "failed"
        finally:
            if android:
                android.keepAlive(False)

    def _transcribe_android(self, packages: Path, model: Path, audio: Path, language: str | None,
                            progress: Callable[[int, int], None], cancel: threading.Event) -> tuple[str, list[dict]]:
        engine = _android_engine()
        outcome: dict = {}

        def work() -> None:
            try:
                outcome["data"] = bytes(engine.transcribe(str(next(model.glob("*.bin"))), str(audio), language or ""))
            except BaseException as exc:
                outcome["error"] = exc

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        while worker.is_alive():
            worker.join(0.5)
            total = engine.totalMillis()
            progress(min(engine.doneMillis(), total), total)
        if cancel.is_set():
            raise Cancelled
        if "error" in outcome:
            raise EngineError("speech_failed", detail=str(outcome["error"])[:200])
        return parse_android(outcome["data"])

    def _transcribe(self, packages: Path, model: Path, audio: Path, language: str | None,
                    progress: Callable[[int, int], None], cancel: threading.Event) -> tuple[str, list[dict]]:
        command, env = _worker_command()
        # Çekirdeklerin yarısı: iş sürerken bilgisayar kullanılabilir kalır. Öncelik düşürülmez; başka bir
        # program işlemciyi doldurduğunda Windows düşük öncelikli sürece neredeyse hiç sıra vermiyor.
        threads = min(8, max(1, (os.cpu_count() or 2) // 2))
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NO_WINDOW
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   env=env, creationflags=flags)
        self._process = process
        config = {"packages": str(packages), "model": str(model), "audio": str(audio), "language": language, "threads": threads}
        detected, segments, finished, failure = language or "und", [], False, "worker stopped"
        try:
            process.stdin.write(json.dumps(config).encode("ascii") + b"\n")
            process.stdin.flush()
            if cancel.is_set():
                raise Cancelled
            total = 0
            for line in process.stdout:
                try:
                    message = json.loads(line)
                    kind = message["type"]
                except (ValueError, TypeError, KeyError):
                    continue  # Yerel kitaplıkların yazdığı satırlar
                if kind == "info":
                    detected, total = message["language"], round(message["duration"] * 1000)
                    progress(0, total)
                elif kind == "segment":
                    segments.append(message)
                    progress(min(message["end"], total), total)
                elif kind == "error":
                    failure = message["detail"]
                elif kind == "done":
                    finished = True
        finally:
            self._stop_worker()
            self._process = None
            process.stdout.close()
        if cancel.is_set():
            raise Cancelled
        if not finished:
            raise EngineError("speech_failed", detail=failure)
        return detected, segments
