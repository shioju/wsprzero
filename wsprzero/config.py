"""Small TOML configuration with no credentials in the config file."""

from dataclasses import dataclass
from pathlib import Path
import tomllib
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Config:
    keyboard_device: str
    push_to_talk_code: int
    endpoint: str
    model: str
    api_key_file: Path
    gain: float
    max_record_seconds: float
    request_timeout_seconds: float


def load_config(path: Path) -> Config:
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    keyboard = data.get("keyboard", {})
    audio = data.get("audio", {})
    transcription = data.get("transcription", {})
    config = Config(
        keyboard_device=keyboard.get("device", "/dev/input/cardputer-zero-internal"),
        push_to_talk_code=int(keyboard.get("push_to_talk_code", 56)),
        endpoint=transcription.get("endpoint", "https://api.openai.com/v1/audio/transcriptions"),
        model=transcription.get("model", "gpt-transcribe"),
        api_key_file=Path(transcription["api_key_file"]).expanduser(),
        gain=float(audio.get("gain", 1.0)),
        max_record_seconds=float(audio.get("max_record_seconds", 60)),
        request_timeout_seconds=float(transcription.get("timeout_seconds", 45)),
    )
    url = urlsplit(config.endpoint)
    if url.scheme != "https" or not url.netloc:
        raise ValueError("transcription endpoint must be an HTTPS URL")
    if not 0 < config.push_to_talk_code <= 767:
        raise ValueError("push_to_talk_code must be a Linux key code")
    if not 0 < config.gain <= 40:
        raise ValueError("audio gain must be between 0 and 40")
    if not 0 < config.max_record_seconds <= 300:
        raise ValueError("max_record_seconds must be between 0 and 300")
    if not 0 < config.request_timeout_seconds <= 300:
        raise ValueError("timeout_seconds must be between 0 and 300")
    return config
