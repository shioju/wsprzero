"""Cardputer keyboard and microphone operations."""

import array
from collections import deque
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import tempfile
import time
import unicodedata
import wave


EVENT = struct.Struct("@llHHi")
EV_SYN = 0
EV_KEY = 1
KEY_LEFTSHIFT = 42
KEY_CODES = {
    **dict(zip("qwertyuiop", (16, 17, 18, 19, 20, 21, 22, 23, 24, 25))),
    **dict(zip("asdfghjkl", (30, 31, 32, 33, 34, 35, 36, 37, 38))),
    **dict(zip("zxcvbnm", (44, 45, 46, 47, 48, 49, 50))),
    **dict(zip("1234567890", (2, 3, 4, 5, 6, 7, 8, 9, 10, 11))),
    " ": 57,
    # Stock Cardputer keymap: /usr/share/keymaps/tca8418_keypad_m5stack_keymap.map
    **dict(zip("!@#$%^&*()", (26, 27, 39, 40, 41, 43, 51, 52, 53, 94))),
    **dict(zip("~`_-+=[]{}", (55, 69, 70, 71, 72, 73, 74, 75, 76, 77))),
    **dict(zip(";:'\"<>\\|,./?", (79, 80, 81, 82, 83, 85, 86, 89, 90, 91, 92, 93))),
}
PUNCTUATION = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "…": "...",
})


class Keyboard:
    def __init__(self, device: str) -> None:
        self.device = device
        self.fd = os.open(device, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        self.pending = b""
        self.keys: deque[tuple[int, int]] = deque()

    def close(self) -> None:
        os.close(self.fd)

    def next_key(self, timeout: float) -> tuple[int, int] | None:
        if self.keys:
            return self.keys.popleft()
        deadline = time.monotonic() + timeout
        while True:
            remaining = max(0, deadline - time.monotonic())
            if not select.select([self.fd], [], [], remaining)[0]:
                return None
            self.pending += os.read(self.fd, EVENT.size * 64)
            while len(self.pending) >= EVENT.size:
                raw, self.pending = self.pending[: EVENT.size], self.pending[EVENT.size :]
                _, _, event_type, code, value = EVENT.unpack(raw)
                if event_type == EV_KEY:
                    self.keys.append((code, value))
            if self.keys:
                return self.keys.popleft()

    def drain(self) -> None:
        while self.next_key(0) is not None:
            pass


def prepare_text(transcript: str) -> list[tuple[int, bool]]:
    """Map an entire transcript before injection; never emit a partial string."""
    printable = "".join(character if character.isprintable() else " " for character in transcript)
    normalized = " ".join(printable.translate(PUNCTUATION).split())
    ascii_text = unicodedata.normalize("NFKD", normalized)
    ascii_text = "".join(c for c in ascii_text if not unicodedata.combining(c))
    events = []
    for character in ascii_text:
        if character in KEY_CODES:
            events.append((KEY_CODES[character], False))
        elif character.lower() in KEY_CODES and character.isascii():
            events.append((KEY_CODES[character.lower()], True))
        else:
            raise ValueError("transcript contains a character this keyboard cannot inject")
    return events


def _write_event(fd: int, event_type: int, code: int, value: int) -> None:
    raw = EVENT.pack(0, 0, event_type, code, value)
    if os.write(fd, raw) != len(raw):
        raise OSError("short keyboard event write")


def _send_key(fd: int, code: int, value: int) -> None:
    _write_event(fd, EV_KEY, code, value)
    _write_event(fd, EV_SYN, 0, 0)


def inject_text(device: str, transcript: str) -> bool:
    keys = prepare_text(transcript)
    if not keys:
        return False
    fd = os.open(device, os.O_WRONLY | os.O_CLOEXEC)
    try:
        for code, shifted in keys:
            if shifted:
                _send_key(fd, KEY_LEFTSHIFT, 1)
            _send_key(fd, code, 1)
            _send_key(fd, code, 0)
            if shifted:
                _send_key(fd, KEY_LEFTSHIFT, 0)
            time.sleep(0.02)
    finally:
        os.close(fd)
    return True


class Recorder:
    def __init__(self) -> None:
        self.directory = tempfile.TemporaryDirectory(prefix="wsprzero-")
        self.path = Path(self.directory.name) / "speech.wav"
        self.process: subprocess.Popen[bytes] | None = None
        self._visualized_size = 0

    def start(self) -> None:
        self.process = subprocess.Popen(
            ["pw-cat", "--record", "--rate", "16000", "--channels", "1", "--format", "s16", str(self.path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def recent_audio(self) -> bytes | None:
        """Read a fresh 32 ms PCM window without changing the recording."""
        try:
            size = self.path.stat().st_size
        except FileNotFoundError:
            return None
        if size <= self._visualized_size or size < 44 + 1024:
            return None
        with self.path.open("rb") as source:
            source.seek(size - 1024)
            audio = source.read(1024)
        if len(audio) != 1024:
            return None
        self._visualized_size = size
        return audio

    def stop(self, gain: float) -> Path:
        if self.process is None:
            raise RuntimeError("recorder was not started")
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGINT)
        self.process.wait(timeout=5)
        with wave.open(str(self.path), "rb") as source:
            if source.getnchannels() != 1 or source.getframerate() != 16000 or source.getsampwidth() != 2:
                raise ValueError("unexpected microphone recording format")
            if source.getnframes() == 0:
                raise ValueError("empty microphone recording")
            if gain == 1:
                return self.path
            samples = array.array("h", source.readframes(source.getnframes()))
            params = source.getparams()
        for index, value in enumerate(samples):
            samples[index] = max(-32768, min(32767, round(value * gain)))
        amplified = Path(self.directory.name) / "amplified.wav"
        with wave.open(str(amplified), "wb") as target:
            target.setparams(params)
            target.writeframes(samples.tobytes())
        return amplified

    def close(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.send_signal(signal.SIGINT)
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.directory.cleanup()
